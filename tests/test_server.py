import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from server import app as appmod
from server import translate as t

client = TestClient(appmod.app)


def fake(answers):
    async def _ask(prompt, as_json=False, model=None):
        for key, val in answers:
            if key in prompt:
                return val
        return None
    return _ask


@pytest.mark.parametrize("loaded, asked", [
    ([], t.NUM_CTX),                                                        # nothing loaded: our own size
    ([{"name": t.MODEL, "context_length": t.ENOUGH}], t.ENOUGH),            # loaded and big enough: leave it
    ([{"name": t.MODEL, "context_length": t.ENOUGH - 1}], t.NUM_CTX),       # too small for a long chat
    ([{"name": "another:1b", "context_length": t.ENOUGH}], t.NUM_CTX),      # another model does not count
    (None, t.NUM_CTX),                                                      # an answer we don't understand
])
def test_uses_the_size_that_is_loaded(monkeypatch, loaded, asked):
    sizes = []

    def ollama(request):
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": loaded}) if loaded is not None else httpx.Response(200, text="?")
        sizes.append(json.loads(request.content)["options"]["num_ctx"])
        return httpx.Response(200, json={"response": "ok"})

    real = httpx.AsyncClient
    monkeypatch.setattr(t.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(ollama), **kw))
    assert asyncio.run(t._ask("hi")) == "ok"
    assert sizes == [asked]


def test_polish_comes_in_as_english(monkeypatch):
    t._cache.clear()
    monkeypatch.setattr(t, "_ask", fake([("British English", '{"language": "Polish", "english": "Hi Alex"}')]))
    r = client.post("/incoming", json={"text": "Cześć Alex"}).json()
    assert r == {"language": "Polish", "english": "Hi Alex", "skip": False}


def test_english_is_left_alone(monkeypatch):
    t._cache.clear()
    monkeypatch.setattr(t, "_ask", fake([("British English", '{"language": "English", "english": "See you soon"}')]))
    assert client.post("/incoming", json={"text": "See you soon"}).json()["skip"] is True


def test_reply_has_back_translation(monkeypatch):
    t._cache.clear()
    monkeypatch.setattr(t, "_ask", fake([("native Polish", "Dzięki!"), ("into natural", "Thanks")]))
    r = client.post("/reply", json={"text": "Thank you", "style": "family"}).json()
    assert r == {"text": "Dzięki!", "back": "Thanks"}


def test_ai_off_is_gentle(monkeypatch):
    t._cache.clear()
    monkeypatch.setattr(t, "_ask", fake([]))
    assert client.post("/reply", json={"text": "Hi"}).json()["resting"] is True


def test_teach_is_used_next_time(monkeypatch, tmp_path):
    monkeypatch.setattr(t, "PHRASES", tmp_path / "p.md")
    assert client.post("/teach", json={"en": "Can we bring anything?", "other": "Przywieźć coś?"}).json() == {"phrases": 1}
    assert "Przywieźć coś?" in t._examples()
    assert client.post("/teach", json={"en": "a => b", "other": "x"}).status_code == 400


def test_emoji_only_goes_as_it_is(monkeypatch):
    t._cache.clear()
    monkeypatch.setattr(t, "_ask", fake([("native", "Cześć! 🙂 Co u Was słychać?")]))
    assert client.post("/reply", json={"text": "🙂"}).json() == {"text": "🙂", "back": "🙂"}
    assert client.post("/reply", json={"text": "https://x.com/a 👍"}).json()["text"] == "https://x.com/a 👍"


def test_phone_page_and_files():
    assert "INFERNI TRANSLATOR" in client.get("/phone").text
    assert client.get("/phone/manifest.json").json()["share_target"]["action"] == "/phone"
    assert client.get("/phone/../server/app.py").status_code == 404
    assert client.get("/sw.js").status_code == 200


def test_short_names_are_not_invented(monkeypatch):
    t._cache.clear()
    answers = iter(["Mamy już Mak's, mama tam jest 🍕", "Mak's", "Mak's"])
    async def fake_ask(prompt, as_json=False, model=None):
        return next(answers)
    monkeypatch.setattr(t, "_ask", fake_ask)
    assert client.post("/reply", json={"text": "mak's"}).json()["text"] == "Mak's"


def test_added_emoji_removed():
    assert t._no_new_emoji("see you 🙂", "do zobaczenia 🙂 🍕") == "do zobaczenia 🙂"


def test_one_word_stays_short():
    assert t._too_long("mak's", "Mamy już mak!")
    assert not t._too_long("thanks", "Dzięki!")


def test_context_reaches_the_prompt(monkeypatch):
    t._cache.clear()
    seen = []
    async def fake_ask(prompt, as_json=False, model=None):
        seen.append(prompt)
        return "Dzięki"
    monkeypatch.setattr(t, "_ask", fake_ask)
    client.post("/reply", json={"text": "thanks", "context": [{"mine": False, "text": "Maks przyjechał"}]})
    assert "Them: Maks przyjechał" in seen[0]


def test_suggestions_and_summary(monkeypatch):
    async def fake_ask(prompt, as_json=False, model=None):
        if as_json:
            return '{"replies": [{"en": "Sounds good", "text": "Brzmi super"}, {"en": "When?", "text": "Kiedy?"}]}'
        return "- They asked when you are coming"
    monkeypatch.setattr(t, "_ask", fake_ask)
    ctx = [{"mine": False, "text": "Kiedy przyjeżdżacie?"}]
    assert client.post("/suggest", json={"context": ctx}).json()["replies"][1] == {"en": "When?", "text": "Kiedy?"}
    assert "coming" in client.post("/summary", json={"context": ctx}).json()["summary"]
    assert client.post("/suggest", json={"context": []}).json() == {"replies": []}


def test_incoming_link_is_not_sent_to_the_ai(monkeypatch):
    """A message that is only a link made the AI invent a whole message."""
    asked = []

    async def fake_ask(prompt, as_json=False, model=None):
        asked.append(prompt)

    monkeypatch.setattr(t, "_ask", fake_ask)
    t._cache.clear()
    assert client.post("/incoming", json={"text": "https://example.com/abc 😂"}).json()["skip"] is True
    assert asked == []


def test_polish_no_hint_only_when_it_starts_with_no(monkeypatch):
    """'No' means yeah in Polish. Saying so every time turned 'Nie' into yeah."""
    asked = []

    async def fake_ask(prompt, as_json=False, model=None):
        asked.append(prompt)
        return '{"language": "Polish", "english": "x"}'

    monkeypatch.setattr(t, "_ask", fake_ask)
    t._cache.clear()
    for text in ("No, jutro", "Nie, jutro", "Nowy dom"):
        client.post("/incoming", json={"text": text})
    assert ["means 'Yeah'" in p for p in asked] == [True, False, False]


def test_prompts_have_the_language_hints_and_no_open_gaps(monkeypatch):
    """The hints about idioms reach the AI, and no {name} is left unfilled."""
    asked = []

    async def fake_ask(prompt, as_json=False, model=None):
        asked.append(prompt)
        return '{"language": "Swedish", "english": "x", "text": "x"}'

    monkeypatch.setattr(t, "_ask", fake_ask)
    t._cache.clear()
    client.post("/incoming", json={"text": "Allt bra, själv då?"})
    client.post("/reply", json={"text": "the kids will love it", "lang": "Swedish"})
    client.post("/incoming", json={"text": "Dobra, to jutro"})
    assert ["how about you?" in p for p in (asked[0], asked[-1])] == [True, False]
    assert not any("{tips}" in p or "{native}" in p for p in asked)


def test_another_pc_can_only_ask_the_translators_model(monkeypatch):
    seen = []

    async def fake_ask(prompt, as_json=False, model=None, temperature=0.3):
        seen.append((prompt, as_json, model, temperature))
        return None if prompt == "off" else "Hello"

    monkeypatch.setattr(t, "_ask", fake_ask)
    ask = {"model": t.MODEL, "prompt": "Ciao", "format": "json", "options": {"temperature": 0.2, "num_ctx": 4096}}
    assert client.post("/ai/api/generate", json=ask).json() == {"response": "Hello"}
    assert seen == [("Ciao", True, t.MODEL, 0.2)]
    assert client.post("/ai/api/generate", json={**ask, "model": "other"}).status_code == 403
    assert client.post("/ai/api/generate", json={**ask, "prompt": "off"}).status_code == 503
    assert client.post("/ai/api/pull", json={"model": "other"}).status_code in (404, 405)
    assert client.request("DELETE", "/ai/api/delete", json={"model": t.MODEL}).status_code in (404, 405)
    assert len(seen) == 2


@pytest.mark.parametrize("typed, read", [
    ("your so funny", "you're so funny"),
    ("Your not late thou", "You're not late though"),
    ("is that your car", "is that your car"),
    ("your so-called boss, thousands of them", "your so-called boss, thousands of them"),
])
def test_typos_that_are_real_words(typed, read):
    assert t._fix_typos(typed) == read


@pytest.mark.parametrize("loaded, woken", [([], True), ([{"name": "another:1b"}], False), ([{"name": t.MODEL}], False),
                                           (None, False)])
def test_wake_never_pushes_another_model_out(monkeypatch, loaded, woken):
    asked = []

    def ollama(request):
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": loaded}) if loaded is not None else httpx.Response(200, text="?")
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"response": ""})

    real = httpx.AsyncClient
    monkeypatch.setattr(t.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(ollama), **kw))
    assert client.post("/wake", json={}).json() == {"woken": woken}
    assert [a["options"]["num_ctx"] for a in asked] == ([t.NUM_CTX] if woken else [])


def test_localhost_is_not_looked_up():
    assert "localhost" not in t.OLLAMA_URL
