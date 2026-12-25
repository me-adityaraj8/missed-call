import pytest

from app.books import BOOKS
from app.character import NoReply, instructions, leaks, parse_reply

MOODS = ("angry", "confused", "fear", "happy")


def tease(raw, last=None):
    return parse_reply(raw, "tease", last, MOODS)


def test_splits_at_each_emotion():
    r = tease("<angry>Work? I am in a castle! <fear>He is on the stairs. Two pages?")
    assert (r.mode, r.mood) == ("tease", "angry")
    assert r.lines == ["<angry>Work? I am in a castle!", "<fear>He is on the stairs. Two pages?"]


def test_never_opens_with_the_same_mood_twice():
    r = tease("<angry>[SIGH] Again?", "angry")
    assert r.lines == ["<confused>Again?"] and r.mood == "confused"


def test_same_mood_wraps_round_to_the_first():
    assert tease("<happy>Good.", "happy").lines == ["<angry>Good."]


def test_kind_replies_may_stay_sad():
    assert parse_reply("<sad>I am so sorry.", "kind", "sad", MOODS).lines == ["<sad>I am so sorry."]


def test_kind_replies_are_never_angry_or_loud():
    for mood in ("angry", "shout", "happy", "confused"):
        r = parse_reply(f"<{mood}>I am so sorry. <{mood}>Truly.", "kind", None, MOODS)
        assert r.lines == ["<sad>I am so sorry.", "<sad>Truly."]


def test_reply_without_an_emotion_gets_one():
    assert tease("Hello there.", "angry").lines == ["<confused>Hello there."]
    assert parse_reply("I am sorry.", "help", None, MOODS).lines == ["<sad>I am sorry."]


def test_cleans_up():
    r = tease('> *picks up* "<furious>Hello?" <lust>Hi. [/whisper] [whispers] (sighs)')
    assert r.lines == ["<angry>Hello? Hi."]


@pytest.mark.parametrize("bad", ["", "<sad>", "[SIGH]", "...", "*sighs*"])
def test_nothing_to_say(bad):
    with pytest.raises(NoReply):
        tease(bad)


def test_long_replies_are_spoken_a_sentence_or_two_at_a_time():
    r = tease("<angry>" + "This is a sentence. " * 40)
    assert 1 < len(r.lines) <= 4
    assert all(l.startswith("<angry>This") and l.endswith("sentence.") and len(l) <= 130 for l in r.lines)
    hindi = tease("<sad>" + "यह एक वाक्य है। " * 40)
    assert all(l.startswith("<sad>यह") and l.endswith("है।") and len(l) <= 130 for l in hindi.lines)


def test_one_endless_sentence_is_cut():
    r = tease("<angry>" + "and then " * 100)
    assert len(r.lines) == 1 and len(r.lines[0]) <= 300 and r.lines[0].endswith("then")


def test_a_pause_does_not_split_a_sentence():
    r = tease("<sad>You simply... closed the book. " + "I waited here for you all night long. " * 3)
    assert r.lines[0].startswith("<sad>You simply... closed the book.")


def test_a_long_reply_loses_its_middle():
    joke, middle, ask = "The first joke. ", "Something in the middle which goes on for a very long time indeed, on and on and on and on. " * 3, "Two pages?"
    r = tease("<angry>" + joke + middle + "<fear>" + ask)
    assert r.lines[0].startswith("<angry>The first joke.") and r.lines[-1] == "<fear>Two pages?"
    assert sum(map(len, r.lines)) <= 290


def test_at_most_four_lines():
    assert len(tease("<angry>One. <fear>Two. <happy>Three. <sad>Four. <angry>Five.").lines) == 4


def test_leaks():
    b = BOOKS["dracula"]
    assert leaks("Wait until you meet Van Helsing", b) and leaks("LUCY!", b)
    assert not leaks("The doors are locked", b)
    assert leaks("नीलगाय आ गई", BOOKS["poos-ki-raat"])


def test_repeating_a_name_the_reader_said_is_not_a_leak():
    b = BOOKS["dracula"]
    assert not leaks("Helsing? Never heard of him.", b, heard="I know Van Helsing!")
    assert leaks("Helsing? Ask Lucy.", b, heard="I know Van Helsing!")


def test_instructions():
    t = instructions(BOOKS["dracula"], "ta-IN", "angry", "tease", 3)
    assert "Tamil" in t and "I am a prisoner!" in t and "<angry>" not in t
    for book in BOOKS.values():
        assert not leaks(instructions(book, "en-IN", None, "tease", 3), book)


def test_kind_instructions_stop_asking_for_pages():
    book = BOOKS["dracula"]
    assert "two more pages" in instructions(book, "en-IN", None, "tease", 3)
    for mode in ("kind", "help", "bye"):
        assert "two more pages" not in instructions(book, "en-IN", "sad", mode, 3)


def test_gentle_replies_know_nothing_of_the_scene():
    for book in BOOKS.values():
        for mode in ("kind", "help"):
            t = instructions(book, "en-IN", "sad", mode, 3)
            assert book.persona not in t and book.so_far not in t and book.before not in t


def test_each_reply_in_a_call_has_its_own_job():
    book = BOOKS["dracula"]
    assert len({instructions(book, "en-IN", None, "tease", left) for left in range(1, 7)}) == 6


def test_only_help_mentions_the_helpline():
    book = BOOKS["dracula"]
    asked = {m: "helpline" in instructions(book, "en-IN", None, m, 3) for m in ("tease", "kind", "help", "bye")}
    assert asked == {"tease": False, "kind": False, "help": True, "bye": False}


def test_last_reply_says_goodbye():
    book = BOOKS["dracula"]
    assert "last thing" in instructions(book, "en-IN", None, "tease", 1)
    assert "last thing" not in instructions(book, "en-IN", None, "tease", 2)


def test_a_gentle_goodbye_does_not_sell_the_book():
    t = instructions(BOOKS["dracula"], "en-IN", "sad", "kind", 1)
    assert "last thing" in t and "wanting to read" not in t
