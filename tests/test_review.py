import asyncio
import json

from fastapi.testclient import TestClient

from server import app as appmod
from server import review
from server import translate as t

client = TestClient(appmod.app, base_url="http://localhost")


def answers(monkeypatch, *replies):
    it = iter(replies)
    async def _ask(prompt, as_json=False, model=None):
        return next(it, None)
    monkeypatch.setattr(t, "_ask", _ask)


def test_bad_translation_is_flagged_then_learned(monkeypatch, tmp_path):
    t._cache.clear()
    monkeypatch.setattr(t, "PHRASES", tmp_path / "p.md")
    answers(monkeypatch, '{"language": "Polish", "english": "They put on cans"}',
            '{"ok": false, "problem": "banki are cupping cups", "better": "They did cupping on me"}')
    client.post("/incoming", json={"text": "Postawili mi bańki"})
    assert client.post("/review/scan").json() == {"checked": 1}
    item = client.get("/review/state").json()["flagged"][0]
    assert item["better"] == "They did cupping on me" and t.phrases() == []  # nothing learned by itself
    assert client.post("/review/answer", json={"id": item["id"], "learn": True, "better": item["better"]}).status_code == 200
    assert t.phrases() == [("They did cupping on me", "Postawili mi bańki")]
    assert "They did cupping on me" in t._known("znowu bańki?") and t._known("dzień dobry") == ""
    assert client.get("/review/state").json()["flagged"] == []


def test_same_meaning_back_needs_no_ai(monkeypatch):
    review.record("out", "Polish", "See you tomorrow!", "Do jutra!", "see you tomorrow")
    assert review.state()["waiting"] == 0
    review.record("out", "Dutch", "We are late, sorry", "We are late, sorry", "We are late, sorry")
    assert review.state()["flagged"][0]["problem"] == "It was not translated"


def test_resting_ai_leaves_it_for_later(monkeypatch):
    review.record("in", "German", "Was machst du?", "What was that?")
    answers(monkeypatch)
    assert asyncio.run(review.scan()) == 0 and review.state()["waiting"] == 1


def test_new_message_during_a_check_is_kept(monkeypatch):
    review.record("in", "German", "Was machst du?", "What are you doing?")
    async def _ask(prompt, as_json=False, model=None):
        review.record("in", "Dutch", "We komen morgen", "We are coming tomorrow")
        return '{"ok": true}'
    monkeypatch.setattr(t, "_ask", _ask)
    assert asyncio.run(review.scan(stop_if_used=True)) == 1
    assert [i["status"] for i in json.loads(review.FILE.read_text("utf-8"))] == ["ok", "new"]


def test_review_is_for_this_pc_only():
    away = TestClient(appmod.app, base_url="https://pc.tailnet.ts.net:8443")
    assert away.get("/review/state").status_code == 403 and away.get("/health").status_code == 200
    assert client.get("/review").status_code == 200


def test_same_words_in_a_new_chat_are_asked_again(monkeypatch):
    t._cache.clear()
    answers(monkeypatch, '{"language": "Polish", "english": "He is there"}', '{"language": "Polish", "english": "It is there"}')
    a = client.post("/incoming", json={"text": "Jest tam", "context": [{"text": "Gdzie Maks?"}]}).json()
    b = client.post("/incoming", json={"text": "Jest tam", "context": [{"text": "Gdzie klucz?"}]}).json()
    assert (a["english"], b["english"]) == ("He is there", "It is there")


def test_old_phrases_are_still_found(monkeypatch, tmp_path):
    monkeypatch.setattr(t, "PHRASES", tmp_path / "p.md")
    t.teach("The kettle is on", "Woda się gotuje")
    for n in range(60):
        t.teach(f"filler number {n}", f"numer {n}")
    assert "Woda się gotuje" in t._examples("Polish", "is the kettle ready?")


def test_a_lesson_stays_out_of_messages_that_only_share_everyday_words(monkeypatch, tmp_path):
    monkeypatch.setattr(t, "PHRASES", tmp_path / "p.md")
    t.teach("Yeah, we'll be at home tomorrow", "No, jutro będziemy w domu")
    t.teach("No, we won't be here tomorrow", "Nie, jutro nas nie ma")
    assert t._known("No nie wiem, zobaczymy jutro") == ""
    assert "Yeah, we'll be at home" in t._known("No, jutro będziemy w domu!")
