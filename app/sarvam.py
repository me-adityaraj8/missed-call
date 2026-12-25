"""The three Sarvam calls: hear, think, speak. Failures never carry details out of here."""

import logging
import time

from app.tags import strip_tags

BACKUP_MODEL = "bulbul:v4-flash"
REST_AFTER_FAILURE = 300  # seconds before trying the beta voice again

log = logging.getLogger("missed-call")


class SarvamDown(Exception):
    """Sarvam could not answer. Deliberately empty: its errors can name the beta model."""


def _limit(seconds: int) -> dict:
    return {"timeout_in_seconds": seconds, "max_retries": 0}


class Sarvam:
    def __init__(self, client, beta_model: str | None, clock=time.monotonic):
        self.client, self.beta_model, self.clock = client, beta_model, clock
        self.beta_rests_until = 0.0

    def _try(self, what: str, call):
        try:
            return call()
        except Exception as error:
            log.warning("%s failed: %s %s", what, type(error).__name__, getattr(error, "status_code", ""))
            raise SarvamDown from None

    def hear(self, audio: bytes, filename: str) -> str:
        result = self._try("hearing", lambda: self.client.speech_to_text.transcribe(
            file=(filename, audio), model="saaras:v4", request_options=_limit(8)))
        return (result.transcript or "").strip()

    def think(self, messages: list[dict]) -> str:
        result = self._try("thinking", lambda: self.client.chat.completions_v2(
            model="sarvam-105b", reasoning_effort="none", max_tokens=300, messages=messages,
            request_options=_limit(8)))
        return (result.choices[0].message.content or "").strip() if result.choices else ""

    def speak(self, line: str, lang: str, voice: str) -> bytes:
        if self.beta_model and self.clock() >= self.beta_rests_until:
            try:
                return self._voice(self.beta_model, line, lang, voice)
            except SarvamDown:
                self.beta_rests_until = self.clock() + REST_AFTER_FAILURE
        return self._voice(BACKUP_MODEL, strip_tags(line), lang, voice)

    def _voice(self, model: str, text: str, lang: str, voice: str) -> bytes:
        audio = self._try("speaking", lambda: b"".join(self.client.text_to_speech.convert_stream(
            text=text, language_code=lang, model=model, speaker=voice, request_options=_limit(6))))
        if not audio:
            raise SarvamDown
        return audio
