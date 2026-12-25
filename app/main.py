import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sarvamai import SarvamAI

from app.books import BOOKS, LANGUAGES
from app.call import REPLIES_PER_CALL, Call, NotJudged
from app.limits import MemoryCounter, RedisCounter
from app.sarvam import Sarvam, SarvamDown
from app.state import BadToken, seal, unseal
from app.tags import strip_tags

PUBLIC = Path(__file__).resolve().parent.parent / "public"
SHOWN = ("id", "title", "author", "caller", "place", "before", "after")
IST = timezone(timedelta(hours=5, minutes=30))
DAY, HOUR = 86_400, 3600

CALLS_PER_VISITOR = 8
TRIES_PER_CALL = 2 * REPLIES_PER_CALL  # replies plus silences and bad lines
CLIPS_PER_CALL = 4 * REPLIES_PER_CALL
CALL_LASTS, CLIP_LASTS = 1800, 300  # seconds
MAX_AUDIO, MIN_AUDIO = 2_000_000, 1000  # bytes
MAX_TEXT = 300
ENDINGS = {"audio/mp4": "mp4", "audio/ogg": "ogg", "audio/wav": "wav", "audio/mpeg": "mp3", "audio/aac": "aac"}

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@cache
def get_sarvam() -> Sarvam | None:
    key = os.environ.get("SARVAM_API_KEY")
    return Sarvam(SarvamAI(api_subscription_key=key), os.environ.get("SARVAM_TTS_MODEL")) if key else None


@cache
def get_counter():
    for prefix in ("KV_REST_API", "UPSTASH_REDIS_REST"):
        if url := os.environ.get(f"{prefix}_URL"):
            return RedisCounter(url, os.environ[f"{prefix}_TOKEN"])
    return MemoryCounter()


def get_secret() -> bytes:
    return hmac.digest(os.environ.get("SARVAM_API_KEY", "").encode(), b"missed-call", hashlib.sha256)


SarvamDep = Annotated[Sarvam | None, Depends(get_sarvam)]
CounterDep = Annotated[MemoryCounter | RedisCounter, Depends(get_counter)]
SecretDep = Annotated[bytes, Depends(get_secret)]


@app.get("/api/books")
def books() -> list[dict]:
    return [{field: getattr(book, field) for field in SHOWN} for book in BOOKS.values()]


class NewCall(BaseModel):
    book: Literal[tuple(BOOKS)]
    lang: Literal[tuple(LANGUAGES)]


@app.post("/api/calls")
def start_call(new: NewCall, request: Request, sarvam: SarvamDep, counter: CounterDep, secret: SecretDep) -> dict:
    if sarvam is None:
        return {"sample": True}
    day = datetime.now(IST).date().isoformat()
    address = request.headers.get("x-real-ip") or (request.client.host if request.client else "")
    visitor = hmac.digest(secret, f"{day}{address}".encode(), hashlib.sha256).hex()[:16]
    if counter.add(f"visitor:{day}:{visitor}", DAY) > CALLS_PER_VISITOR:
        return {"sample": True}
    if counter.add(f"calls:{day}", DAY) > int(os.environ.get("CALLS_PER_DAY", 50)):
        return {"sample": True}
    return {"state": seal(Call(new.book, new.lang).asdict(), secret + b"state")}


@app.post("/api/turns")
def take_turn(
    sarvam: SarvamDep,
    counter: CounterDep,
    secret: SecretDep,
    state: Annotated[str, Form()],
    text: Annotated[str | None, Form()] = None,
    audio: Annotated[UploadFile | None, File()] = None,
) -> dict:
    try:
        call = Call(**unseal(state, secret + b"state", CALL_LASTS))
    except BadToken:
        raise HTTPException(400) from None
    if text is None and audio is None:
        raise HTTPException(422)
    sound = audio.file.read(MAX_AUDIO + 1) if audio and text is None else b""
    if len(sound) > MAX_AUDIO:
        raise HTTPException(413)

    if counter.add(f"tries:{call.id}", HOUR) > TRIES_PER_CALL:
        return _answer(call, secret, over=True)

    if text is not None:
        heard = text.strip()[:MAX_TEXT]
    elif len(sound) < MIN_AUDIO:
        heard = ""
    else:
        kind = (audio.content_type or "").split(";")[0]
        try:
            heard = sarvam.hear(sound, f"clip.{ENDINGS.get(kind, 'webm')}")
        except SarvamDown:
            return _again(call, secret, lost=True)
    if not heard:
        return _again(call, secret)

    used = counter.add(f"replies:{call.id}", HOUR)
    if used > REPLIES_PER_CALL:
        return _answer(call, secret, over=True)
    try:
        reply = call.reply(sarvam, heard, REPLIES_PER_CALL - used + 1)
    except NotJudged:
        return _again(call, secret, lost=True)
    if reply is None:
        return _again(call, secret)
    voice = BOOKS[call.book].voice
    lines = [
        {
            "caption": strip_tags(line),
            "speech": seal({"call": call.id, "line": line, "lang": call.lang, "voice": voice}, secret + b"speech"),
        }
        for line in reply.lines
    ]
    over = used == REPLIES_PER_CALL or call.leaving
    return _answer(call, secret, over=over, heard=heard, lines=lines)


def _again(call: Call, secret: bytes, lost: bool = False) -> dict:
    """Lost: something was said and we never found out how serious it was, so the page must not joke about it."""
    call.silences += 1
    return _answer(call, secret, over=call.silences >= 2, again=True, lost=lost)


def _answer(call: Call, secret: bytes, over: bool, heard: str = "", lines: list = [], again: bool = False, lost: bool = False) -> dict:
    return {
        "state": seal(call.asdict(), secret + b"state"),
        "heard": heard,
        "mode": call.mode,
        "lines": lines,
        "again": again,
        "lost": lost,
        "over": over,
    }


class Speech(BaseModel):
    speech: str


@app.post("/api/speech")
def speak(asked: Speech, sarvam: SarvamDep, counter: CounterDep, secret: SecretDep) -> Response:
    try:
        clip = unseal(asked.speech, secret + b"speech", CLIP_LASTS)
    except BadToken:
        return Response(status_code=400)
    if counter.add(f"clips:{clip['call']}", HOUR) > CLIPS_PER_CALL:
        return Response(status_code=429)
    try:
        audio = sarvam.speak(clip["line"], clip["lang"], clip["voice"])
    except SarvamDown:
        return Response(status_code=503)
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


if PUBLIC.is_dir():  # Vercel serves these itself; this is for running locally
    app.mount("/", StaticFiles(directory=PUBLIC, html=True))
