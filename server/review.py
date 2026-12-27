"""A free second look at translations, done by the local model while it is still loaded after a chat.

Every translation is noted in data/review.json (this PC only, never in git). Doubtful ones wait on the /review page.
Nothing is learned until you press Learn, so the AI can never teach itself a mistake.
"""
from __future__ import annotations

import asyncio
import json
import re
import time

from . import translate as t

FILE = t.ROOT / "data" / "review.json"
KEEP = 300            # newest translations kept
KEEP_DAYS = 14        # chat text is private: do not hold on to it
QUIET_SECONDS = 180   # wait for a pause in the chat
WARM_SECONDS = 1500   # the model stays loaded for 30 minutes; never wake it just for this
BATCH = 10

last_used = 0.0
_lock = asyncio.Lock()


def load() -> list[dict]:
    try:
        items = json.loads(FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    oldest = time.time() - KEEP_DAYS * 86400
    return [i for i in items if i.get("at", 0) >= oldest][-KEEP:]


def _save(items: list[dict]) -> None:
    FILE.parent.mkdir(exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-KEEP:], ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(FILE)


def _plain(text: str | None) -> str:
    return " ".join(re.findall(r"\w+", (text or "").lower()))


def record(kind: str, lang: str | None, source: str, result: str | None, back: str | None = None) -> None:
    """kind 'in' = their message into English, 'out' = your English into their language."""
    global last_used
    last_used = time.time()
    if not result or lang not in t.LANGUAGES or len(_plain(source).split()) < 2:
        return
    items = load()
    if any(i["kind"] == kind and i["source"] == source and i["result"] == result for i in items):
        return
    item = {"id": max((i["id"] for i in items), default=0) + 1, "at": time.time(), "kind": kind, "lang": lang,
            "source": source, "result": result, "back": back or "", "status": "new", "problem": "", "better": ""}
    if _plain(result) == _plain(source):  # the AI does not notice this one itself; one or two words may be a name
        item.update(status="flag" if len(_plain(source).split()) > 2 else "ok", problem="It was not translated")
    elif kind == "out" and _plain(back) == _plain(source):
        item["status"] = "ok"  # it came back word for word the same: no AI needed
    _save(items + [item])


async def _check(item: dict) -> dict | None:
    foreign, english = ((item["source"], item["result"]) if item["kind"] == "in" else (item["result"], item["source"]))
    target = "English translation" if item["kind"] == "in" else f"{item['lang']} translation"
    raw = await t._ask(
        f"You check chat translations between {item['lang']} and English. Compare the two texts.\n"
        f"{item['lang']}: {foreign}\nEnglish: {english}\n"
        "Say ok=false only for a real mistake: wrong meaning, wrong person, wrong time, something missing or added, "
        "or left untranslated. Different wording, slang or casual style is fine. "
        f"If there is a mistake, write a corrected {target} in 'better'.\n"
        'Answer as JSON: {"ok": true|false, "problem": "the mistake in plain English, under 15 words", "better": "..."}',
        as_json=True)
    try:
        data = json.loads(raw or "")
    except ValueError:
        return None
    return data if isinstance(data, dict) and isinstance(data.get("ok"), bool) else None


async def scan(limit: int = BATCH, stop_if_used: bool = False) -> int:
    """Check up to `limit` new translations. Returns how many were checked."""
    done = 0
    async with _lock:
        started = last_used
        for item in [i for i in load() if i["status"] == "new"][:limit]:
            if stop_if_used and last_used != started:
                break  # you are chatting again: your messages come first
            data = await _check(item)
            if data is None:
                break  # the AI is resting or confused: try again next time
            better = str(data.get("better") or "").strip()
            bad = not data["ok"] and _plain(better) not in ("", _plain(item["result"]))
            items = load()  # read again: new messages may have arrived meanwhile
            for i in items:
                if i["id"] == item["id"] and i["status"] == "new":
                    i["status"] = "flag" if bad else "ok"
                    if bad:
                        i.update(problem=str(data.get("problem") or "")[:200], better=better)
            _save(items)
            done += 1
    return done


def state() -> dict:
    items = load()
    return {"waiting": sum(i["status"] == "new" for i in items), "good": sum(i["status"] in ("ok", "fine") for i in items),
            "flagged": [i for i in reversed(items) if i["status"] == "flag"]}


def answer(id_: int, learn: bool, better: str = "") -> None:
    items = load()
    item = next((i for i in items if i["id"] == id_ and i["status"] == "flag"), None)
    if not item:
        raise ValueError("That one is already dealt with")
    if learn:
        if item["kind"] == "in":
            t.teach(better, item["source"], item["lang"])
        else:
            t.teach(item["source"], better, item["lang"])
        t._cache.clear()  # so the new way is used straight away
    item["status"] = "learned" if learn else "fine"
    _save(items)


async def loop() -> None:
    while True:
        await asyncio.sleep(60)
        try:
            # Another program may have put its own model in the graphics card meanwhile: leave that one alone.
            if last_used and QUIET_SECONDS <= time.time() - last_used < WARM_SECONDS and await t.awake():
                await scan(stop_if_used=True)
        except Exception as e:  # a failed check must never stop the translator
            print("review:", type(e).__name__, e)
