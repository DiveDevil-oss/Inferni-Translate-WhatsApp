"""Natural translation with the local Gemma model. Learns your family's way of speaking from data/polish-phrases.md."""
from __future__ import annotations

import json
import re
import os
from collections import Counter, OrderedDict
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Windows tries "localhost" at an address where Ollama does not listen first: a quarter of a second for every message.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/").replace("//localhost", "//127.0.0.1")
TLS = httpx.create_ssl_context()  # made once: making it again for every message took a tenth of a second
MODEL = os.getenv("OLLAMA_MODEL", "gemma4:12b")
REPLY_MODEL = os.getenv("REPLY_MODEL") or MODEL  # inferni-speaker once built
# Same size as Inferni Token Saver (context_tokens): with two sizes Ollama must reload the model, and it got stuck.
NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX") or 32768)
ENOUGH = min(8192, NUM_CTX)  # the longest prompt (a catch-up of 40 messages) fits in this
LANG = os.getenv("FAMILY_LANGUAGE", "Polish")
PHRASES = ROOT / "data" / "polish-phrases.md"
NAME = os.getenv("YOUR_NAME", "").strip()  # optional: lets the AI recognise your name
FRIEND = f"your English-speaking friend {NAME}" if NAME else "your English-speaking friend"
WHO = NAME or "the user"
ME = NAME or "Me"  # your own lines in the chat the AI sees
LANGUAGES = {  # who you usually write to in each language
    "Polish": "their Polish family and friends",
    "German": "their German friends",
    "Swedish": "their Swedish friends",
    "Dutch": "their Dutch friends in the Netherlands",
    "Flemish": "their Belgian friends in Flanders (write Belgian Dutch / Flemish, not Netherlands Dutch)",
    "Belgian French": "their Belgian friends in Wallonia or Brussels (write French as Belgians do)",
    "Romanian": "their Romanian friends",
}


def phrase_file(lang: str) -> Path:
    if lang == "Polish":
        return PHRASES
    return ROOT / "data" / f"{lang.lower().replace(' ', '-')}-phrases.md"

STYLES = {
    "family": "casual and warm, like a native speaker texting family or close friends on WhatsApp",
    "polite": "warm but respectful, like a native speaker writing to older relatives or people they do not know "
              "well (formal address such as Pan/Pani, Sie or ni only where natural)",
}

_cache: OrderedDict[str, dict] = OrderedDict()


def phrases(lang: str = "Polish") -> list[tuple[str, str]]:
    f = phrase_file(lang)
    if not f.exists():
        return []
    out = []
    for line in f.read_text("utf-8").splitlines():
        if line.startswith("- ") and " => " in line:
            en, other = line[2:].split(" => ", 1)
            out.append((en.strip(), other.strip()))
    return out


def teach(en: str, other: str, lang: str = "Polish") -> int:
    en, other = " ".join(en.split()), " ".join(other.split())
    if not en or not other or "=>" in en + other:
        raise ValueError("Both parts are needed")
    f = phrase_file(lang)
    f.parent.mkdir(exist_ok=True)
    if not f.exists():
        f.write_text(f"# {lang} phrases\n\nOne per line: `- English => {lang}`.\n\n", "utf-8")
    with f.open("a", encoding="utf-8") as fh:
        fh.write(f"- {en} => {other}\n")
    return len(phrases(lang))


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 2}


def _best(pairs: list[tuple[str, str]], text: str, side: int, limit: int) -> list[tuple[str, str]]:
    """Taught phrases that share words with this message first, then the newest."""
    want = _words(text)
    ranked = sorted(enumerate(pairs), key=lambda p: (len(want & _words(p[1][side])), p[0]), reverse=True)
    return [pair for _, pair in ranked[:limit]]


def _match(message: list[str], phrase: list[str]) -> float:
    """How much of a taught phrase is in the message, 0 to 1. Short phrases must be there word for word, or a
    lesson leaks into messages that only share a word with it."""
    n = len(phrase)
    if any(message[i:i + n] == phrase for i in range(len(message) - n + 1)):
        return 1.0 if n else 0.0
    return len(set(phrase) & set(message)) / len(set(phrase)) if n > 3 else 0.0


def _known(text: str) -> str:
    """Taught phrases that are (mostly) in this incoming message, in any language. One shared word is enough when it is
    a longer one that only that phrase has (bańki), not an everyday one (jutro)."""
    message = re.findall(r"\w+", text.lower())
    found = []
    for lang in LANGUAGES:
        pairs = [(en, other, re.findall(r"\w+", other.lower())) for en, other in phrases(lang)]
        seen = Counter(w for _, _, words in pairs for w in set(words))
        for en, other, words in pairs:
            score = _match(message, words)
            if score >= 0.6 or any(len(w) > 4 and seen[w] == 1 for w in set(words) & set(message)):
                found.append((score, f'In {lang}, "{other}" means "{en}".'))
    if not found:
        return ""
    found.reverse()  # newest first when the match is as good
    found.sort(key=lambda p: p[0], reverse=True)
    return "\nYou learned this from the family before:\n" + "\n".join(line for _, line in found[:8]) + "\n"


def _examples(lang: str = "Polish", text: str = "") -> str:
    ex = _best(phrases(lang), text, 0, 20)
    if not ex:
        return ""
    return ("\nThis is how they really say things (English => " + lang + "). Follow this style:\n"
            + "\n".join(f"{a} => {b}" for a, b in ex) + "\n")


async def _context_size(client: httpx.AsyncClient, model: str) -> int:
    """The size the model is already loaded with, if that is enough. Another size makes Ollama load it all over again."""
    try:
        loaded = (await client.get(f"{OLLAMA_URL}/api/ps")).json().get("models") or []
        size = max([m.get("context_length") or 0 for m in loaded if m.get("name") in (model, f"{model}:latest")], default=0)
        return size if size >= ENOUGH else NUM_CTX
    except (httpx.HTTPError, ValueError, AttributeError):
        return NUM_CTX


async def _ask(prompt: str, as_json: bool = False, model: str | None = None, temperature: float = 0.3) -> str | None:
    """One answer from Ollama. Thinking is switched off: it made every message take 30 seconds or more."""
    body = {"model": model or MODEL, "prompt": prompt, "stream": False, "keep_alive": "30m", "think": False,
            "options": {"temperature": temperature}}
    if as_json:
        body["format"] = "json"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=2.0), verify=TLS) as client:
            body["options"]["num_ctx"] = await _context_size(client, body["model"])
            r = await client.post(f"{OLLAMA_URL}/api/generate", json=body)
            if r.status_code == 400 and "think" in r.text:  # a model without a thinking switch
                body.pop("think")
                r = await client.post(f"{OLLAMA_URL}/api/generate", json=body)
            r.raise_for_status()
            return r.json().get("response", "").strip() or None
    except (httpx.HTTPError, ValueError):
        return None


async def _loaded() -> list[str] | None:
    """The models that are awake. None when Ollama can't be asked."""
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0), verify=TLS) as client:
            return [m.get("name") for m in (await client.get(f"{OLLAMA_URL}/api/ps")).json().get("models") or []]
    except (httpx.HTTPError, ValueError, AttributeError):
        return None


async def awake() -> bool:
    return bool({MODEL, f"{MODEL}:latest"} & set(await _loaded() or []))


_waking = False


async def wake() -> bool:
    """Load the model while you are still typing, so the first message after a break does not wait for it. Only when
    no model is loaded: another program's model is never pushed out for this."""
    global _waking
    if _waking or await _loaded() != []:
        return False
    _waking = True
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=2.0), verify=TLS) as client:
            r = await client.post(f"{OLLAMA_URL}/api/generate", json={
                "model": REPLY_MODEL, "keep_alive": "30m", "options": {"num_ctx": NUM_CTX}})
            return r.status_code == 200
    except httpx.HTTPError:
        return False
    finally:
        _waking = False


def _context(ctx) -> str:
    """The last messages of the chat, with the English we know, so names, jokes and 'it' or 'there' are understood."""
    lines = []
    for m in (ctx or [])[-12:]:
        text = " ".join(str(m.get("text", "")).split())[:300]
        en = " ".join(str(m.get("en", "")).split())[:300]
        if text:
            who = ME if m.get("mine") else "Them"
            lines.append(f"{who}: {text}" + (f"   (in English: {en})" if en and en != text else ""))
    if not lines:
        return ""
    return ("\nThe conversation so far, oldest first (for context only, do not translate it):\n"
            + "\n".join(lines) + "\n")


TEXTING = {  # how people really type, so the AI reads it right
    "Polish": "Polish texters often skip accents (sa = są, zle = źle), make typos (vo = co, ze = że) and use "
              "slang: drzeć się = to scream or shout (drę się = I scream), bańki = cupping therapy cups, "
              "spoko = no worries, nara = see you, xD or 😂 = laughing, kochanie = darling, i tak = anyway, "
              "siedzieć nad czymś = to be working on something.",
    "Romanian": "Romanian texters skip accents and put Romanian endings on English words "
                "(pcurile = the PCs, site-ul = the website).",
}


def _has_words(text: str) -> bool:
    """False for messages that are only links, emoji or numbers: the AI makes things up about those."""
    return bool(re.search(r"[^\W\d_]", re.sub(r"https?://\S+", "", text)))


def _fix_typos(text: str) -> str:
    """Your typos that make another real word, so the AI took them at face value ("your still the same")."""
    text = re.sub(r"\b(you)r(?= (?:still|so|not|such)\b(?!-))", r"\1're", text, flags=re.I)
    return re.sub(r"\b(tho)u\b", r"\1ugh", text, flags=re.I)


def _remember(key: str, value: dict) -> dict:
    _cache[key] = value
    if len(_cache) > 2000:
        _cache.popitem(last=False)
    return value


async def to_english(text: str, ctx=None) -> dict:
    """{'language': 'Polish', 'english': '...', 'skip': bool}. English messages are skipped."""
    text = text.strip()[:2000]
    if not _has_words(text):
        return {"language": None, "english": text, "skip": True}
    key = f"in:{hash(_context(ctx))}:" + text  # the same words can mean something else later in a chat
    if key in _cache:
        return _cache[key]
    hint = " ".join(TEXTING.values())
    if re.match(r"no\b", text, re.I):  # only then: said every time, it turned Nie into Yeah
        hint += " If this message is Polish, the 'No' it starts with is not English: it means 'Yeah' or 'Well'."
    if re.search(r"\b(själv|så)\b", text, re.I):  # only then: said every time, it made Polish messages vaguer
        hint += (" In Swedish, själv in a question back means 'you' (hur är det själv? = how about you?), and 'så' "
                 "before a verb often means 'and' or 'then' (så lagar jag maten = and I'll cook).")
    prompt = (f"You translate chat messages from family and friends for {WHO}, who only speaks English. "
              "Work in two steps. First, read the message as a native speaker would and write it out in correct, "
              "standard spelling (fix typos, missing accents and slang). Then translate exactly what it means into "
              "plain, everyday British English. Be faithful: keep the meaning, tone and jokes, but do not add, "
              "explain or polish anything. No extra words like 'actually', 'haha' or 'lovely' unless they are "
              "really there. Keep names and nicknames. Use the conversation to understand who and what they mean. "
              + hint + "\n" + 'Answer as JSON: {"language": "...", "corrected": "...", "english": "..."}\n'
              + _known(text) + _context(ctx) + "\nMessage to translate: " + text)
    raw = await _ask(prompt, as_json=True)
    if raw is None:
        return {"language": None, "english": None, "skip": False, "resting": True}
    try:
        data = json.loads(raw)
    except ValueError:
        data = {"language": None, "english": raw}
    lang = str(data.get("language") or "")
    english = str(data.get("english") or "").strip()
    skip = lang.lower().startswith("english") or not english or english.lower() == text.lower()
    return _remember(key, {"language": lang, "english": english, "skip": skip})


async def to_family(text: str, style: str = "family", lang: str = "Polish", ctx=None) -> dict:
    """Your English message, written the way a native speaker would text it, plus what it says in English."""
    text = text.strip()[:1500]
    if not _has_words(text):
        return {"text": text, "back": text}
    style = style if style in STYLES else "family"
    lang = lang if lang in LANGUAGES else LANG
    key = f"out:{lang}:{style}:{hash(_context(ctx))}:" + text
    if key in _cache:
        return _cache[key]
    who = LANGUAGES.get(lang, "people they know")
    tips = " (for example przyjechać when travelling by car)" if lang == "Polish" else ""
    native = {"Flemish": "Flemish (Belgian Dutch)", "Belgian French": "Belgian French"}.get(lang, lang)
    prompt = (f"You are a native {native} speaker helping {FRIEND} text {who}. "
              f"Work in two steps. First, work out exactly what {WHO} means: fix their typos (v's = versus, though = thought), and use the conversation "
              "to see what words like 'it', 'that', 'this', 'there' and 'them' refer to (for example 'I made it' "
              "can mean 'I built it myself' or 'I managed'; pick what fits the chat). "
              f"Then write that meaning the way a real {native} person would text it: {STYLES[style]}. "
              f"Do not translate word for word. Use natural phrasing, the right verbs{tips}, everyday idioms and "
              "correct grammar, with the right gender and case for the thing being talked about (for example in "
              "Polish aplikacja is feminine: ją, moja, idealna). Keep it short like a text. Never add anything they "
              "did not say: no extra greetings, questions, details, 'haha' or emoji. Keep names spelled as they wrote them. Keep their own emoji and links exactly "
              "as they are. If their message is only a name, a place, a nickname or a word that has no translation, "
              "return it exactly as they wrote it."
              + _examples(lang, text) + _context(ctx)
              + '\nAnswer as JSON: {"meaning": "what the message means, in clear English", "text": "the message to send"}'
              + "\n\nTheir message: " + _fix_typos(text))
    raw = await _ask(prompt, as_json=True, model=REPLY_MODEL)
    out = None
    if raw:
        try:
            out = str(json.loads(raw).get("text") or "").strip() or None
        except (ValueError, AttributeError):
            out = raw if not raw.lstrip().startswith("{") else None
    if not out:
        return {"text": None, "back": None, "resting": True}
    out = _no_new_emoji(text, out)
    if _too_long(text, out):  # it made things up: ask once more, strictly
        strict = await _ask(f"Translate into {native}, word for word if needed. Add nothing at all. If it is a name or "
                            f"cannot be translated, return it unchanged. Reply with the result only.\n\n{text}",
                            model=REPLY_MODEL)
        strict = _no_new_emoji(text, strict or "")
        out = strict if strict and not _too_long(text, strict) else text
    back = await _ask("Translate this message into natural, everyday British English. Reply with the translation "
                      "only.\n\n" + out)
    return _remember(key, {"text": out, "back": back})


_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")


def _no_new_emoji(original: str, out: str) -> str:
    """Remove emoji the AI added that you did not type."""
    mine = set(_EMOJI.findall(original))
    return re.sub(r"\s{2,}", " ", _EMOJI.sub(lambda m: m.group() if m.group() in mine else "", out)).strip()


def _too_long(original: str, out: str) -> bool:
    """A short message should stay short. Far longer means the AI invented something."""
    a, b = len(original.split()), len(out.split())
    if a <= 2:  # one or two words: allow at most one extra word (e.g. a needed article or verb)
        return b > a + 1
    return b > max(a * 2.5, a + 4)


async def suggest(ctx, style: str = "family", lang: str = "Polish") -> list[dict]:
    """Three short, kind replies you might want to send, in English and in their language."""
    if not ctx:
        return []
    style = style if style in STYLES else "family"
    lang = lang if lang in LANGUAGES else LANG
    raw = await _ask(
        f"{WHO[0].upper() + WHO[1:]} is chatting with {LANGUAGES[lang]}. Suggest three short, warm replies they might send next, each a "
        f"different kind (for example: a yes, a question back, a kind word). Style: {STYLES[style]}. "
        f"Write each one in English and as a native {lang} speaker would text it. No emoji unless they used some. "
        'Answer as JSON: {"replies": [{"en": "...", "text": "..."}, ...]}' + _context(ctx), as_json=True,
        model=REPLY_MODEL)
    try:
        items = json.loads(raw or "{}").get("replies", [])
    except ValueError:
        return []
    return [{"en": str(i.get("en", "")).strip(), "text": str(i.get("text", "")).strip()}
            for i in items if isinstance(i, dict) and i.get("text")][:3]


async def summary(ctx) -> str | None:
    """A short, calm catch-up of the chat in English."""
    if not ctx:
        return None
    lines = "\n".join((f"{ME}: " if m.get("mine") else "Them: ") + " ".join(str(m.get("text", "")).split())[:400]
                      for m in ctx[-40:])
    return await _ask(f"Here is a chat (it may be in another language). Write {WHO} a short, calm catch-up in plain "
                      "British English: two to four bullet points on what was said and anything the others asked "
                      "or are waiting for. No alarm, no pressure.\n\n" + lines)


async def health() -> dict:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0), verify=TLS) as client:
            r = await client.get(f"{OLLAMA_URL}/api/tags")
            models = [m.get("name") for m in r.json().get("models", [])]
        installed = MODEL in models or f"{MODEL}:latest" in models
        return {"ai": True, "model": MODEL, "reply_model": REPLY_MODEL, "installed": installed, "language": LANG, "phrases": len(phrases())}
    except (httpx.HTTPError, ValueError):
        return {"ai": False, "model": MODEL, "language": LANG, "phrases": len(phrases())}
