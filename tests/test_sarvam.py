import logging
from types import SimpleNamespace

import pytest

from app.sarvam import BACKUP_MODEL, Sarvam, SarvamDown

LINE = "<angry>Work? [SIGH] I am in a castle!"


class Speech:
    """Stands in for client.text_to_speech; `broken` lists the models that fail."""

    def __init__(self, *broken):
        self.broken, self.asked = broken, []

    def convert_stream(self, **request):
        self.asked.append(request)
        if request["model"] in self.broken:
            raise RuntimeError(f"{request['model']} is not available")
        yield b"au"
        yield b"dio"


def sarvam(speech, beta="secret-model", clock=lambda: 0.0):
    return Sarvam(SimpleNamespace(text_to_speech=speech), beta, clock)


def test_speaks_with_beta_voice():
    speech = Speech()
    assert sarvam(speech).speak(LINE, "en-IN", "varun_en_suspense") == b"audio"
    [asked] = speech.asked
    assert (asked["model"], asked["text"], asked["speaker"]) == ("secret-model", LINE, "varun_en_suspense")


def test_backup_voice_when_beta_fails():
    speech = Speech("secret-model")
    assert sarvam(speech).speak(LINE, "en-IN", "varun_en_suspense") == b"audio"
    backup = speech.asked[1]
    assert backup["model"] == BACKUP_MODEL == "bulbul:v4-flash"
    assert backup["speaker"] == "varun_en_suspense"
    assert backup["text"] == "Work? I am in a castle!"


def test_backup_voice_when_no_beta_name():
    speech = Speech()
    sarvam(speech, beta=None).speak(LINE, "en-IN", "v")
    assert [a["model"] for a in speech.asked] == [BACKUP_MODEL]


def test_beta_is_left_alone_for_five_minutes_after_failing():
    speech, now = Speech("secret-model"), [0.0]
    s = sarvam(speech, clock=lambda: now[0])
    s.speak(LINE, "en-IN", "v")
    now[0] = 299
    s.speak(LINE, "en-IN", "v")
    now[0] = 301
    s.speak(LINE, "en-IN", "v")
    models = [a["model"] for a in speech.asked]
    assert models == ["secret-model", BACKUP_MODEL, BACKUP_MODEL, "secret-model", BACKUP_MODEL]


def test_failure_says_nothing(caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(SarvamDown) as failure:
        sarvam(Speech("secret-model", BACKUP_MODEL)).speak(LINE, "en-IN", "v")
    assert str(failure.value) == ""
    assert failure.value.__suppress_context__
    assert caplog.text and "secret-model" not in caplog.text


def test_empty_audio_is_a_failure():
    class Silent(Speech):
        def convert_stream(self, **request):
            self.asked.append(request)
            return iter(())

    with pytest.raises(SarvamDown):
        sarvam(Silent()).speak(LINE, "en-IN", "v")


def test_hearing_and_thinking():
    asked = {}

    def transcribe(**request):
        asked["hear"] = request
        return SimpleNamespace(transcript="  Work was busy ")

    def complete(**request):
        asked["think"] = request
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=" TEASE\n<sad>Oh. "))])

    s = Sarvam(
        SimpleNamespace(
            speech_to_text=SimpleNamespace(transcribe=transcribe),
            chat=SimpleNamespace(completions_v2=complete),
        ),
        None,
    )
    assert s.hear(b"sound", "clip.webm") == "Work was busy"
    assert asked["hear"]["file"] == ("clip.webm", b"sound") and asked["hear"]["model"] == "saaras:v4"
    assert s.think([{"role": "user", "content": "hi"}]) == "TEASE\n<sad>Oh."
    assert asked["think"]["model"] == "sarvam-105b" and asked["think"]["reasoning_effort"] == "none"


def test_missing_words_are_empty_not_an_error():
    s = Sarvam(
        SimpleNamespace(
            speech_to_text=SimpleNamespace(transcribe=lambda **_: SimpleNamespace(transcript=None)),
            chat=SimpleNamespace(completions_v2=lambda **_: SimpleNamespace(choices=[])),
        ),
        None,
    )
    assert s.hear(b"", "clip.webm") == "" and s.think([]) == ""
