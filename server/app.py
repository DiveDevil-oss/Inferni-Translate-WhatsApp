"""Inferni Translator: a tiny local server the Chrome extension talks to. Only listens on this PC."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request

from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from . import review
from . import translate as t


@asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(review.loop())
    yield
    task.cancel()


app = FastAPI(title="Inferni Translator", lifespan=lifespan)


class Msg(BaseModel):
    mine: bool = False
    text: str = Field(default="", max_length=2000)
    en: str = Field(default="", max_length=2000)


class In(BaseModel):
    text: str = Field(max_length=4000)
    context: list[Msg] = Field(default_factory=list, max_length=60)


class Out(BaseModel):
    text: str = Field(max_length=2000)
    style: str = "family"
    lang: str = "Polish"
    context: list[Msg] = Field(default_factory=list, max_length=60)


class Chat(BaseModel):
    context: list[Msg] = Field(default_factory=list, max_length=60)
    style: str = "family"
    lang: str = "Polish"


class Teach(BaseModel):
    en: str = Field(max_length=500)
    other: str = Field(max_length=500)
    lang: str = "Polish"


@app.get("/health")
async def health():
    return await t.health()


@app.post("/wake")
async def wake():
    return {"woken": await t.wake()}


@app.post("/incoming")
async def incoming(body: In):
    r = await t.to_english(body.text, [m.model_dump() for m in body.context])
    if not r["skip"]:
        review.record("in", r["language"], body.text.strip(), r["english"])
    return r


@app.post("/reply")
async def reply(body: Out):
    r = await t.to_family(body.text, body.style, body.lang, [m.model_dump() for m in body.context])
    review.record("out", body.lang, body.text.strip(), r["text"], r["back"])
    return r


@app.post("/suggest")
async def suggest(body: Chat):
    return {"replies": await t.suggest([m.model_dump() for m in body.context], body.style, body.lang)}


@app.post("/summary")
async def summary(body: Chat):
    return {"summary": await t.summary([m.model_dump() for m in body.context])}


@app.post("/teach")
async def teach(body: Teach):
    try:
        if body.lang not in t.LANGUAGES:
            raise ValueError("Unknown language")
        return {"phrases": t.teach(body.en, body.other, body.lang)}
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---- the AI for Inferni Discord Translator on another PC -------------------------
# Set OLLAMA_URL there to this server's address with /ai behind it. It can only ask the translator's own models a
# question: the rest of Ollama (adding or deleting models) stays closed. Nothing is logged.
class Ask(BaseModel):
    model: str = Field(max_length=100)
    prompt: str = Field(max_length=30000)
    format: str = ""
    options: dict = Field(default_factory=dict)


@app.get("/ai/api/tags")
async def ai_models():
    h = await t.health()
    return {"models": [{"name": h["model"]}] if h.get("installed") else []}


@app.post("/ai/api/generate")
async def ai_generate(body: Ask):
    if body.model not in (t.MODEL, t.REPLY_MODEL):
        raise HTTPException(403, "This model is not shared")
    warmth = body.options.get("temperature")
    warmth = min(max(float(warmth), 0.0), 1.0) if isinstance(warmth, (int, float)) else 0.3
    answer = await t._ask(body.prompt, body.format == "json", body.model, temperature=warmth)
    if answer is None:
        raise HTTPException(503, "The AI did not answer")
    return {"response": answer}


# ---- checking translations ---------------------------------------------------
def this_pc_only(request: Request) -> None:
    """The review page shows chat text, so it is not shared over Tailscale (Phone access.bat)."""
    if request.url.hostname not in {"localhost", "127.0.0.1"}:
        raise HTTPException(403, "Open this on the PC itself")


class Answer(BaseModel):
    id: int
    learn: bool
    better: str = Field(default="", max_length=500)


@app.get("/review", dependencies=[Depends(this_pc_only)])
async def review_page():
    return FileResponse(Path(__file__).with_name("review.html"))


@app.get("/review/state", dependencies=[Depends(this_pc_only)])
async def review_state():
    return review.state()


@app.post("/review/scan", dependencies=[Depends(this_pc_only)])
async def review_scan():
    return {"checked": await review.scan()}


@app.post("/review/answer", dependencies=[Depends(this_pc_only)])
async def review_answer(body: Answer):
    try:
        review.answer(body.id, body.learn, body.better)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
async def home():
    rows = "".join(f"<h3>{lang} phrases learned</h3><ul>" + ("".join(
        f"<li>{_esc(a)} &rarr; <b>{_esc(b)}</b></li>" for a, b in t.phrases(lang)) or "<li>None yet</li>") + "</ul>"
        for lang in t.LANGUAGES)
    return f"""<!doctype html><meta charset=utf-8><title>Inferni Translator</title>
<body style="background:#0b0b0b;color:#eee;font:15px system-ui;max-width:640px;margin:40px auto">
<h2 style="color:#e8631c">Inferni Translator is running</h2>
<p>Open <a style="color:#e8631c" href="https://web.whatsapp.com">WhatsApp Web</a>. Messages in other languages show in English
in the Inferni panel, and your replies go out in natural Polish, German or Swedish.</p>
<p><a style="color:#e8631c" href="/review">Check translations</a> that may have gone wrong.</p>
{rows}</body>"""


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


PHONE = Path(__file__).resolve().parent.parent / "phone"


@app.get("/phone")
async def phone():
    return FileResponse(PHONE / "index.html")


@app.get("/sw.js")
async def service_worker():
    return FileResponse(PHONE / "sw.js", media_type="text/javascript", headers={"Service-Worker-Allowed": "/"})


@app.get("/phone/{name}")
async def phone_file(name: str):
    if name not in {"manifest.json", "icon-192.png", "icon-512.png"}:
        raise HTTPException(404)
    return FileResponse(PHONE / name, media_type="application/manifest+json" if name.endswith(".json") else None)
