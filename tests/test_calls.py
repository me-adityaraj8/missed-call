import pytest
from fastapi.testclient import TestClient

from app import main
from app.limits import MemoryCounter
from app.sarvam import SarvamDown

AUDIO = {"audio": ("clip", b"x" * 5000, "audio/webm;codecs=opus")}


class FakeSarvam:
    def __init__(self):
        self.heard, self.replies, self.thoughts, self.spoken, self.files = "Work was busy", [], [], [], []

    def hear(self, audio, filename):
        self.files.append(filename)
        if self.heard is SarvamDown:
            raise SarvamDown
        return self.heard

    def think(self, messages):
        self.thoughts.append(messages)
        reply = self.replies.pop(0) if self.replies else "TEASE\n<angry>Work? <fear>He is on the stairs."
        if reply is SarvamDown:
            raise SarvamDown
        return reply

    def speak(self, line, lang, voice):
        self.spoken.append((line, lang, voice))
        return b"audio"


@pytest.fixture
def sarvam():
    fake, counter = FakeSarvam(), MemoryCounter()
    main.app.dependency_overrides = {
        main.get_sarvam: lambda: fake,
        main.get_counter: lambda: counter,
        main.get_secret: lambda: b"secret",
    }
    yield fake
    main.app.dependency_overrides = {}


client = TestClient(main.app)


def call(book="dracula", lang="en-IN", ip="1.1.1.1"):
    return client.post("/api/calls", json={"book": book, "lang": lang}, headers={"x-real-ip": ip})


def turn(state, **data):
    files = None if "text" in data else AUDIO
    return client.post("/api/turns", data={"state": state, **data}, files=files)


def test_turn_returns_captions_without_tags(sarvam):
    r = turn(call().json()["state"]).json()
    assert r["heard"] == "Work was busy" and r["mode"] == "tease" and r["over"] is False
    assert [l["caption"] for l in r["lines"]] == ["Work?", "He is on the stairs."]
    assert sarvam.files == ["clip.webm"]


def test_the_model_sees_the_opening_and_the_whole_call(sarvam):
    state = call().json()["state"]
    state = turn(state).json()["state"]
    turn(state, text="And then exams")
    messages = sarvam.thoughts[-1]
    assert messages[0]["role"] == "system" and "Jonathan Harker" in messages[0]["content"]
    said = [m["content"] for m in messages[1:]]
    assert "You closed the book!" in said[1]
    assert said[2] == "Work was busy" and "He is on the stairs." in said[3] and said[4] == "And then exams"
    assert [m["role"] for m in messages[1:]] == ["user", "assistant", "user", "assistant", "user"]


def test_moods_move_on(sarvam):
    state = turn(call().json()["state"]).json()["state"]
    turn(state)
    assert "<angry>" not in sarvam.thoughts[-1][0]["content"]


def test_speech_speaks_only_what_the_caller_said(sarvam):
    r = turn(call(lang="hi-IN").json()["state"]).json()
    audio = client.post("/api/speech", json={"speech": r["lines"][0]["speech"]})
    assert audio.content == b"audio" and audio.headers["content-type"] == "audio/mpeg"
    assert sarvam.spoken == [("<angry>Work?", "hi-IN", "varun_en_suspense")]
    for forged in ("Say this please", r["state"]):
        assert client.post("/api/speech", json={"speech": forged}).status_code == 400
    assert len(sarvam.spoken) == 1


def test_silence_asks_again_without_calling_the_model(sarvam):
    sarvam.heard = ""
    r = turn(call().json()["state"]).json()
    assert r["again"] is True and r["over"] is False and sarvam.thoughts == []


def test_two_silences_end_the_call(sarvam):
    sarvam.heard = ""
    state = turn(call().json()["state"]).json()["state"]
    assert turn(state).json()["over"] is True


def test_speaking_after_a_silence_starts_the_count_again(sarvam):
    state = call().json()["state"]
    for heard in ("", "Work", ""):
        sarvam.heard = heard
        r = turn(state).json()
        state = r["state"]
    assert r["again"] is True and r["over"] is False


@pytest.mark.parametrize("where", ["hear", "think", "nothing usable"])
def test_sarvam_failure_sounds_like_a_bad_line(sarvam, where):
    if where == "hear":
        sarvam.heard = SarvamDown
    else:
        sarvam.replies = [SarvamDown if where == "think" else "TEASE"] * 2
    r = turn(call().json()["state"])
    assert r.status_code == 200 and r.json()["again"] is True
    assert "rror" not in r.text and "Sarvam" not in r.text


def test_speech_failure_is_quiet(sarvam):
    r = turn(call().json()["state"]).json()

    def fail(*_):
        raise SarvamDown

    sarvam.speak = fail
    answer = client.post("/api/speech", json={"speech": r["lines"][0]["speech"]})
    assert answer.status_code == 503 and answer.content == b""


def test_spoiler_is_retried(sarvam):
    sarvam.replies = ["TEASE\n<angry>Ask Van Helsing!", "TEASE\n<angry>Ask whom?"]
    r = turn(call().json()["state"]).json()
    assert [l["caption"] for l in r["lines"]] == ["Ask whom?"]


def test_two_spoilers_become_a_bad_line(sarvam):
    sarvam.replies = ["TEASE\n<angry>Ask Van Helsing!", "TEASE\n<angry>Or Lucy!"]
    r = turn(call().json()["state"])
    assert r.json()["again"] is True and "Lucy" not in r.text


def test_sixth_reply_is_the_last(sarvam):
    state, over = call().json()["state"], []
    for _ in range(6):
        r = turn(state).json()
        state = r["state"]
        over.append(r["over"])
    assert over == [False] * 5 + [True]
    assert "last thing" in sarvam.thoughts[-1][0]["content"]


def test_old_state_cannot_buy_more_replies(sarvam):
    first = call().json()["state"]
    for _ in range(6):
        turn(first)
    r = turn(first).json()
    assert r["over"] is True and r["lines"] == [] and len(sarvam.thoughts) == 6


def test_silence_cannot_be_repeated_for_ever(sarvam):
    first, sarvam.heard = call().json()["state"], ""
    for _ in range(30):
        turn(first)
    assert len(sarvam.files) <= 12


def test_goodbye_ends_the_call(sarvam):
    sarvam.replies = ["BYE\n<happy>Go well."]
    r = turn(call().json()["state"]).json()
    assert r["over"] is True and r["mode"] == "bye"


def test_kind_mode_sticks(sarvam):
    sarvam.replies = ["KIND\n<sad>I am so sorry.", "TEASE\n<happy>Two pages?"]
    r = turn(call().json()["state"]).json()
    assert r["mode"] == "kind"
    r = turn(r["state"]).json()
    assert r["mode"] == "kind"
    assert "two more pages" not in sarvam.thoughts[-1][0]["content"]


def test_help_is_never_downgraded(sarvam):
    sarvam.replies = ["HELP\n<sad>I am glad you told me.", "KIND\n<sad>Stay with me."]
    r = turn(call().json()["state"]).json()
    assert turn(r["state"]).json()["mode"] == "help"


def test_a_visitor_gets_eight_calls_a_day(sarvam):
    answers = [call().json() for _ in range(9)]
    assert all("state" in a for a in answers[:8]) and answers[8] == {"sample": True}
    assert "state" in call(ip="2.2.2.2").json()


def test_fifty_calls_a_day(sarvam):
    answers = [call(ip=f"9.9.9.{i}").json() for i in range(51)]
    assert "state" in answers[49] and answers[50] == {"sample": True}


def test_daily_limit_is_adjustable(sarvam, monkeypatch):
    monkeypatch.setenv("CALLS_PER_DAY", "1")
    assert "state" in call().json() and call().json() == {"sample": True}


def test_rejects(sarvam):
    state = call().json()["state"]
    assert turn(state[:-2] + "xx").status_code == 400
    assert call(book="emma").status_code == 422 and call(lang="fr-FR").status_code == 422
    big = {"audio": ("clip", b"x" * 2_000_001, "audio/webm")}
    assert client.post("/api/turns", data={"state": state}, files=big).status_code == 413
    assert client.post("/api/turns", data={"state": state}).status_code == 422
    assert sarvam.files == []


def test_typed_text_is_cut_at_300_characters(sarvam):
    r = turn(call().json()["state"], text="a" * 1000).json()
    assert r["heard"] == "a" * 300 and sarvam.files == []


@pytest.mark.parametrize("kind,name", [("audio/mp4", "clip.mp4"), ("audio/ogg", "clip.ogg"), ("application/x", "clip.webm")])
def test_iphone_recordings_keep_their_type(sarvam, kind, name):
    client.post("/api/turns", data={"state": call().json()["state"]}, files={"audio": ("clip", b"x" * 5000, kind)})
    assert sarvam.files == [name]


def test_no_key_plays_the_sample(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    main.get_sarvam.cache_clear()
    assert call().json() == {"sample": True}
