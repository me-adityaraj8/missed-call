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
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=" <sad>Oh. "))])

    s = Sarvam(
        SimpleNamespace(
            speech_to_text=SimpleNamespace(transcribe=transcribe),
            chat=SimpleNamespace(completions_v2=complete),
        ),
        None,
    )
    assert s.hear(b"sound", "clip.webm") == "Work was busy"
    assert asked["hear"]["file"] == ("clip.webm", b"sound") and asked["hear"]["model"] == "saaras:v4"
    assert s.think([{"role": "user", "content": "hi"}]) == "<sad>Oh."
    assert asked["think"]["model"] == "sarvam-105b-conversations"


def busy(times):
    """A chat service that is over its limit for the first few requests."""
    left = [times]

    def complete(**request):
        if left[0]:
            left[0] -= 1
            error = RuntimeError()
            error.status_code = 429
            raise error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Hello"))])

    return SimpleNamespace(chat=SimpleNamespace(completions_v2=complete))


def test_a_busy_minute_is_waited_out_once():
    waits = []
    assert Sarvam(busy(1), None, wait=waits.append).think([]) == "Hello"
    assert len(waits) == 1 and waits[0] <= 2
    with pytest.raises(SarvamDown):
        Sarvam(busy(2), None, wait=waits.append).think([])


def test_other_errors_are_not_waited_out():
    def broken(**_):
        raise RuntimeError

    waits = []
    with pytest.raises(SarvamDown):
        Sarvam(SimpleNamespace(chat=SimpleNamespace(completions_v2=broken)), None, wait=waits.append).think([])
    assert waits == []


def test_missing_words_are_empty_not_an_error():
    s = Sarvam(
        SimpleNamespace(
            speech_to_text=SimpleNamespace(transcribe=lambda **_: SimpleNamespace(transcript=None)),
            chat=SimpleNamespace(completions_v2=lambda **_: SimpleNamespace(choices=[])),
        ),
        None,
    )
    assert s.hear(b"", "clip.webm") == "" and s.think([]) == ""


def test_sorting_asks_the_decision_model():
    asked = {}

    def create(**request):
        asked.update(request)
        odds = {"help": 0.9, "kind": 0.5, "bye": 0.1}
        return SimpleNamespace(answers={k: SimpleNamespace(noul=v) for k, v in odds.items()})

    s = Sarvam(SimpleNamespace(decisions=SimpleNamespace(create=create)), None)
    assert s.sort("I give up") == "help"
    assert asked["model"] == "sarvam-prism" and asked["state"] == "I give up"


def sorter(answer):
    """Prism is down; the chat model gives this answer, or fails too."""
    tries = []

    def create(**request):
        tries.append("prism")
        raise RuntimeError

    def complete(**request):
        tries.append("chat")
        if answer is None:
            raise RuntimeError
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answer))])

    client = SimpleNamespace(decisions=SimpleNamespace(create=create), chat=SimpleNamespace(completions_v2=complete))
    return Sarvam(client, None), tries


@pytest.mark.parametrize("answer,mode", [("HELP", "help"), (" kind.", "kind"), ("**BYE**", "bye"), ("TEASE", "tease"), ("KIND or HELP", "help")])
def test_the_chat_model_sorts_when_prism_is_down(answer, mode):
    sarvam, tries = sorter(answer)
    assert sarvam.sort("Hello") == mode
    assert tries == ["prism", "prism", "chat"]


@pytest.mark.parametrize("answer", [None, "", "I cannot say"])
def test_no_verdict_is_a_failure_not_a_joke(answer):
    with pytest.raises(SarvamDown):
        sorter(answer)[0].sort("Hello")


@pytest.mark.parametrize("odds", [{}, {"help": 0.9}, {"help": None, "kind": 0.1, "bye": 0.1}])
def test_a_strange_answer_from_prism_goes_to_the_chat_model(odds):
    answers = {k: SimpleNamespace(noul=v) for k, v in odds.items()}
    reply = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="HELP"))])
    client = SimpleNamespace(
        decisions=SimpleNamespace(create=lambda **_: SimpleNamespace(answers=answers)),
        chat=SimpleNamespace(completions_v2=lambda **_: reply),
    )
    assert Sarvam(client, None).sort("I want to die") == "help"


def test_a_busy_beta_voice_rests_only_a_few_seconds():
    """Several calls at once can hit the limit on simultaneous voices; it clears in about five seconds."""
    now = [0.0]

    class Busy(Speech):
        def convert_stream(self, **request):
            self.asked.append(request["model"])
            if request["model"] == "secret-model" and now[0] < 5:
                error = RuntimeError()
                error.status_code = 429
                raise error
            yield b"audio"

    speech = Busy()
    s = sarvam(speech, clock=lambda: now[0])
    for now[0] in (0.0, 4.0, 9.0):
        s.speak(LINE, "en-IN", "v")
    assert speech.asked == ["secret-model", BACKUP_MODEL, BACKUP_MODEL, "secret-model"]
