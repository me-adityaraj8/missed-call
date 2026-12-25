"""One turn of a call: what the reader said goes in, what the caller says comes out."""

import json
import secrets
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.books import BOOKS
from app.character import GENTLE, NoReply, Reply, instructions, leaks, parse_reply
from app.sarvam import Sarvam, SarvamDown
from app.tags import strip_tags

REPLIES_PER_CALL = 6
LINES = json.loads((Path(__file__).resolve().parent.parent / "content" / "lines.json").read_text(encoding="utf-8"))


class NotJudged(Exception):
    """Nobody could say how serious the reader is, so nothing may be joked about."""


@dataclass
class Call:
    book: str
    lang: str
    id: str = field(default_factory=lambda: secrets.token_urlsafe(9))
    mode: str = "tease"
    mood: str | None = None
    leaving: bool = False
    silences: int = 0
    said: list[list[str]] = field(default_factory=list)  # [reader, caller] pairs

    def messages(self, heard: str, replies_left: int) -> list[dict]:
        opening = strip_tags(" ".join(LINES[self.book][self.lang]["opening"]))
        talk = [("user", "Hello?"), ("assistant", opening)]
        for reader, caller in self.said:
            talk += [("user", reader), ("assistant", caller)]
        talk.append(("user", heard))
        system = instructions(BOOKS[self.book], self.lang, self.mood, self.mode, replies_left)
        return [{"role": role, "content": text} for role, text in [("system", system), *talk]]

    def reply(self, sarvam: Sarvam, heard: str, replies_left: int) -> Reply | None:
        """None means nothing good came back, and the caller should blame the line."""
        try:
            said = sarvam.sort(heard)
        except SarvamDown:
            if self.mode not in GENTLE:
                raise NotJudged from None
            said = self.mode
        self.leaving = said == "bye"
        # once things are serious they stay serious
        if said == "help" or self.mode not in GENTLE:
            self.mode = said
        reply = self._attempt(sarvam, heard, replies_left) or self._attempt(sarvam, heard, replies_left)
        if reply:
            self.mood, self.silences = reply.mood, 0
            self.said.append([heard, strip_tags(" ".join(reply.lines))])
        return reply

    def _attempt(self, sarvam: Sarvam, heard: str, replies_left: int) -> Reply | None:
        book = BOOKS[self.book]
        try:
            reply = parse_reply(sarvam.think(self.messages(heard, replies_left)), self.mode, self.mood, book.moods)
        except (NoReply, SarvamDown):
            return None
        return None if leaks(" ".join(reply.lines), book, heard) else reply

    def asdict(self) -> dict:
        return asdict(self)
