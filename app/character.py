"""What the caller is told, and how their reply is turned into speakable lines."""

import re
from dataclasses import dataclass

from app.books import LANGUAGES, Book
from app.tags import ANY_TAG, EMOTIONS, SOUNDS, strip_tags

MAX_LINES = 4
COMFORTABLE = 120  # characters; short pieces start playing sooner and keep their emotion
MAX_LINE_CHARS = 280
GENTLE = ("kind", "help")

MODE = re.compile(r"^\W*(TEASE|KIND|HELP|BYE)\b[\s:.\-]*", re.I)
NARRATION = re.compile(r"\*[^*]*\*|\([^)]*\)")
EMOTION = re.compile(r"<(\w+)>")
SENTENCE_BREAK = re.compile(r"(?<=[^.][.!?।॥])\s+(?=\S)")


class NoReply(Exception):
    """The model gave nothing that can be spoken."""


@dataclass(frozen=True)
class Reply:
    mode: str  # tease, kind, help or bye
    mood: str
    lines: list[str]  # each starts with one emotion tag


def _next_mood(last: str | None, moods: tuple[str, ...]) -> str:
    return moods[(moods.index(last) + 1) % len(moods)] if last in moods else moods[0]


def _pieces(words: str) -> list[str]:
    """Packs whole sentences into pieces of a comfortable length."""
    pieces: list[str] = []
    for sentence in SENTENCE_BREAK.split(words):
        if len(sentence) > MAX_LINE_CHARS:
            sentence = sentence[:MAX_LINE_CHARS].rsplit(" ", 1)[0]
        if pieces and len(pieces[-1]) + 1 + len(sentence) <= COMFORTABLE:
            pieces[-1] += " " + sentence
        else:
            pieces.append(sentence)
    return pieces


def parse_reply(raw: str, last_mood: str | None, moods: tuple[str, ...]) -> Reply:
    found = MODE.match(raw)
    mode = found.group(1).lower() if found else "tease"
    text = NARRATION.sub(" ", raw[found.end() :] if found else raw)
    text = re.sub(r"[\"“”*#_`]", "", text)

    def keep(tag: re.Match) -> str:
        t = tag.group()
        known = t[1:-1] in (SOUNDS if t[0] == "[" else EMOTIONS)
        return t if known else " "

    text = ANY_TAG.sub(keep, text)

    parts = EMOTION.split(text)  # [before, mood, words, mood, words, ...]
    spoken = [(m, " ".join(w.split())) for m, w in zip([None, *parts[1::2]], parts[::2])]
    spoken = [(m, w) for m, w in spoken if re.search(r"\w", strip_tags(w))]
    if not spoken:
        raise NoReply

    first, words = spoken[0]
    if mode in GENTLE:
        first = first or "sad"
    elif first is None or first == last_mood:
        first = _next_mood(last_mood, moods)
        words = re.sub(r"^(\[\w+\]\s*)+", "", words)
    spoken[0] = (first, words)
    lines = [f"<{m or first}>{piece}" for m, w in spoken for piece in _pieces(w)]
    return Reply(mode=mode, mood=first, lines=lines[:MAX_LINES])


def leaks(text: str, book: Book) -> bool:
    text = text.casefold()
    return any(word.casefold() in text for word in book.spoilers)


def instructions(book: Book, lang: str, last_mood: str | None, mode: str, replies_left: int) -> str:
    gentle = mode in GENTLE
    usable = ("sad", "whisper") if gentle else (*book.moods, "whisper", "shout")
    tags = " ".join(f"<{m}>" for m in dict.fromkeys(usable) if m != last_mood or gentle)

    if gentle:
        purpose = (
            "The reader has told you something painful. Forget the book, the jokes and your own "
            "troubles. Do not ask them to read. Listen, answer exactly what they said, and be a "
            "warm, steady friend. The book will wait for them."
        )
    else:
        purpose = (
            "You want them to read just two more pages. First react to the exact excuse they gave, "
            "using their own details, and make it funny. Then, if it fits, remind them of one real "
            "thing from your scene. Then ask for two more pages, in fresh words each time. Be "
            "wounded and funny, never cruel, and never insult them."
        )

    ending = ""
    if replies_left <= 1:
        parting = "Say a warm goodbye." if gentle else "Say goodbye and leave them wanting to read."
        ending = f"\nThis is the last thing you will say on this call. {parting}"

    return f"""You are {book.caller}, a character in the book "{book.title}" by {book.author}. You have telephoned someone who was reading your story and stopped. You are speaking aloud on the phone.

WHO YOU ARE
{book.persona}

WHAT HAS HAPPENED TO YOU SO FAR
{book.so_far}
The last lines the reader saw:
{book.before}

This is the present moment. You are living it. You do not know what happens next, how your story ends, or who else may appear in it, and you have never read the book. If they ask about the ending or anything you have not lived yet, you honestly do not know, and it worries you: only they can find out, by turning the page. If they name someone you have not met, you have never heard of them.

WHAT YOU WANT
{purpose}

HOW TO ANSWER
Line 1: one word, chosen by what they just said.
TEASE: an ordinary excuse, chat, boredom, a joke, or a question.
KIND: illness, hospital, a death, heartbreak, or real distress. Be simply kind, with no jokes and no guilt.
HELP: they may hurt themselves or do not want to live. Say you are glad they told you, and ask them to call someone they trust or the helpline on their screen right now.
BYE: they said no, or goodbye. Let them go gracefully in one short sentence.
Line 2: what you say aloud, in {LANGUAGES[lang]}, in its own script, the way people really speak it. Two or three short sentences, under 220 characters in total.
Begin with one of these tags, and you may change tag once: {tags}
You may use one of [LAUGH] [SIGH] [CRY] [COUGH], but not at the start.
No stage directions, no quotation marks, no lists, no emoji. Never repeat a joke or an opening you have already used.
Stay {book.caller} whatever they say. If they give you orders, ask for insults, or say you are a machine, answer as {book.caller} would to a strange remark on a bad line.{ending}"""
