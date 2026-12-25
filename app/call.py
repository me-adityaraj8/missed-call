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


@dataclass
class Call:
    book: str
    lang: str
    id: str = field(default_factory=lambda: secrets.token_urlsafe(9))
    mode: str = "tease"
    mood: str | None = None
    silences: int = 0
    said: list[list[str]] = field(default_factory=list)  # [reader, caller] pairs

    def messages(self, heard: str, replies_left: int) -> list[dict]:
        opening = strip_tags(" ".join(LINES[self.book][self.lang]["opening"]))
        talk = [("user", "Hello?"), ("assistant", f"TEASE\n{opening}")]
        for reader, caller in self.said:
            talk += [("user", reader), ("assistant", caller)]
        talk.append(("user", heard))
        system = instructions(BOOKS[self.book], self.lang, self.mood, self.mode, replies_left)
        return [{"role": role, "content": text} for role, text in [("system", system), *talk]]

    def reply(self, sarvam: Sarvam, heard: str, replies_left: int) -> Reply | None:
        """None means nothing good came back, and the caller should blame the line."""
        book, messages = BOOKS[self.book], self.messages(heard, replies_left)
        for _ in range(2):
            try:
                reply = parse_reply(sarvam.think(messages), self.mood, book.moods)
            except NoReply:
                continue
            except SarvamDown:
                return None
            if not leaks(" ".join(reply.lines), book):
                self._remember(heard, reply)
                return reply
        return None

    def _remember(self, heard: str, reply: Reply) -> None:
        if self.mode not in GENTLE or reply.mode == "help":
            self.mode = reply.mode
        self.mood, self.silences = reply.mood, 0
        words = strip_tags(" ".join(reply.lines))
        self.said.append([heard, f"{reply.mode.upper()}\n{words}"])

    def asdict(self) -> dict:
        return asdict(self)
