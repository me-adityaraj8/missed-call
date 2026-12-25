import pytest

from app.books import BOOKS
from app.character import NoReply, instructions, leaks, parse_reply

MOODS = ("angry", "confused", "fear", "happy")


def test_splits_at_each_emotion():
    r = parse_reply("TEASE\n<angry>Work? I am in a castle! <fear>He is on the stairs. Two pages?", None, MOODS)
    assert (r.mode, r.mood) == ("tease", "angry")
    assert r.lines == ["<angry>Work? I am in a castle!", "<fear>He is on the stairs. Two pages?"]


def test_never_opens_with_the_same_mood_twice():
    r = parse_reply("TEASE\n<angry>[SIGH] Again?", "angry", MOODS)
    assert r.lines == ["<confused>Again?"]
    assert r.mood == "confused"


def test_same_mood_wraps_round_to_the_first():
    assert parse_reply("TEASE\n<happy>Good.", "happy", MOODS).lines == ["<angry>Good."]


def test_kind_replies_may_stay_sad():
    assert parse_reply("KIND\n<sad>I am so sorry.", "sad", MOODS).lines == ["<sad>I am so sorry."]


def test_reply_without_an_emotion_gets_one():
    assert parse_reply("TEASE\nHello there.", "angry", MOODS).lines == ["<confused>Hello there."]
    assert parse_reply("KIND\nI am sorry.", None, MOODS).lines == ["<sad>I am sorry."]


def test_missing_mode_means_tease():
    r = parse_reply("<happy>You came!", None, MOODS)
    assert (r.mode, r.lines) == ("tease", ["<happy>You came!"])


def test_mode_on_the_same_line():
    r = parse_reply("BYE: <happy>Go well.", None, MOODS)
    assert (r.mode, r.lines) == ("bye", ["<happy>Go well."])


def test_cleans_up():
    r = parse_reply('TEASE\n*picks up* "<furious>Hello?" <lust>Hi.', None, MOODS)
    assert "furious" not in str(r.lines) and "lust" not in str(r.lines)
    assert "*" not in str(r.lines) and "picks up" not in str(r.lines) and '"' not in "".join(r.lines)


@pytest.mark.parametrize("bad", ["", "TEASE", "<sad>", "KIND\n[SIGH]", "TEASE\n..."])
def test_nothing_to_say(bad):
    with pytest.raises(NoReply):
        parse_reply(bad, None, MOODS)


def test_long_replies_are_cut_at_a_sentence():
    r = parse_reply("TEASE\n<angry>" + "This is a sentence. " * 40, None, MOODS)
    assert len(r.lines) == 1 and len(r.lines[0]) <= 300 and r.lines[0].endswith("sentence.")
    hindi = parse_reply("TEASE\n<sad>" + "यह एक वाक्य है। " * 40, None, MOODS)
    assert len(hindi.lines[0]) <= 300 and hindi.lines[0].endswith("है।")


def test_at_most_three_lines():
    r = parse_reply("TEASE\n<angry>One. <fear>Two. <happy>Three. <sad>Four.", None, MOODS)
    assert len(r.lines) == 3


def test_leaks():
    b = BOOKS["dracula"]
    assert leaks("Wait until you meet Van Helsing", b) and leaks("LUCY!", b)
    assert not leaks("The doors are locked", b)
    assert leaks("नीलगाय आ गई", BOOKS["poos-ki-raat"])


def test_instructions():
    t = instructions(BOOKS["dracula"], "ta-IN", "angry", "tease", 3)
    assert "Tamil" in t and "I am a prisoner!" in t and "<angry>" not in t
    for book in BOOKS.values():
        assert not leaks(instructions(book, "en-IN", None, "tease", 3), book)


def test_kind_instructions_stop_asking_for_pages():
    book = BOOKS["dracula"]
    assert "two more pages" in instructions(book, "en-IN", None, "tease", 3)
    for mode in ("kind", "help"):
        assert "two more pages" not in instructions(book, "en-IN", "sad", mode, 3)


def test_last_reply_says_goodbye():
    book = BOOKS["dracula"]
    assert "last thing" in instructions(book, "en-IN", None, "tease", 1)
    assert "last thing" not in instructions(book, "en-IN", None, "tease", 2)
