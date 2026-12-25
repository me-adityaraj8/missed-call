"""The three Sarvam calls: hear, think, speak. Failures never carry details out of here."""

import logging
import time

from app.seriousness import BACKUP_ASK, QUESTIONS, decide, parse_backup
from app.tags import strip_tags

BACKUP_MODEL = "bulbul:v4-flash"
CHAT_MODEL = "sarvam-105b-conversations"  # made for live voice calls; never reasons
REST_AFTER_FAILURE = 300  # seconds before trying the beta voice again
REST_WHEN_BUSY = 8  # too many voices at once: this clears in about five seconds

log = logging.getLogger("missed-call")


class SarvamDown(Exception):
    """Sarvam could not answer. Carries no message: its errors can name the beta model."""

    busy = False  # over the requests-per-minute limit, which refills every second


def _limit(seconds: int) -> dict:
    return {"timeout_in_seconds": seconds, "max_retries": 0}


class Sarvam:
    def __init__(self, client, beta_model: str | None, clock=time.monotonic, wait=time.sleep):
        self.client, self.beta_model, self.clock, self.wait = client, beta_model, clock, wait
        self.beta_rests_until = 0.0

    def _try(self, what: str, call):
        try:
            return call()
        except Exception as error:
            log.warning("%s failed: %s %s", what, type(error).__name__, getattr(error, "status_code", ""))
            down = SarvamDown()
            down.busy = getattr(error, "status_code", None) == 429
            raise down from None

    def hear(self, audio: bytes, filename: str) -> str:
        result = self._try("hearing", lambda: self.client.speech_to_text.transcribe(
            file=(filename, audio), model="saaras:v4", request_options=_limit(6)))
        return (result.transcript or "").strip()

    def sort(self, heard: str) -> str:
        """How serious the reader is: tease, kind, help or bye."""
        for _ in range(2):  # quick, and the helpline depends on it
            try:
                return self._try("sorting", lambda: self._decide(heard))
            except SarvamDown:
                pass
        mode = parse_backup(self.think([{"role": "system", "content": BACKUP_ASK}, {"role": "user", "content": heard}]))
        if mode is None:
            raise SarvamDown
        return mode

    def _decide(self, heard: str) -> str:
        answers = self.client.decisions.create(
            model="sarvam-prism", state=heard, questions=QUESTIONS, request_options=_limit(3)).answers
        return decide({mode: answers[mode].noul for mode in QUESTIONS})

    def think(self, messages: list[dict]) -> str:
        try:
            return self._think(messages)
        except SarvamDown as down:
            if not down.busy:
                raise
        self.wait(1.5)
        return self._think(messages)

    def _think(self, messages: list[dict]) -> str:
        result = self._try("thinking", lambda: self.client.chat.completions_v2(
            model=CHAT_MODEL, max_tokens=300, temperature=0.8, messages=messages, request_options=_limit(5)))
        return (result.choices[0].message.content or "").strip() if result.choices else ""

    def speak(self, line: str, lang: str, voice: str) -> bytes:
        if self.beta_model and self.clock() >= self.beta_rests_until:
            try:
                return self._voice(self.beta_model, line, lang, voice)
            except SarvamDown as down:
                self.beta_rests_until = self.clock() + (REST_WHEN_BUSY if down.busy else REST_AFTER_FAILURE)
        return self._voice(BACKUP_MODEL, strip_tags(line), lang, voice)

    def _voice(self, model: str, text: str, lang: str, voice: str) -> bytes:
        audio = self._try("speaking", lambda: b"".join(self.client.text_to_speech.convert_stream(
            text=text, language_code=lang, model=model, speaker=voice, request_options=_limit(6))))
        if not audio:
            raise SarvamDown
        return audio
