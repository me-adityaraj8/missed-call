"""What the caller is told, and how their reply is turned into speakable lines."""

import re
from dataclasses import dataclass

from app.books import LANGUAGES, Book
from app.tags import ANY_TAG, EMOTIONS, SOUNDS, strip_tags

MAX_LINES = 4
COMFORTABLE = 120  # characters; short pieces start playing sooner and keep their emotion
MAX_LINE_CHARS = 280
MAX_REPLY_CHARS = 260  # about 15 seconds aloud
GENTLE = ("kind", "help")
SOFT = ("sad", "whisper")  # the only voices allowed when the reader is hurting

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


def parse_reply(raw: str, mode: str, last_mood: str | None, moods: tuple[str, ...]) -> Reply:
    text = re.sub(r"[\"“”*#_`]", "", NARRATION.sub(" ", raw))

    def keep(tag: re.Match) -> str:
        t = tag.group()
        known = t[1:-1] in (SOUNDS if t[0] == "[" else EMOTIONS)
        return t if known else " "

    text = ANY_TAG.sub(keep, text)

    parts = EMOTION.split(text)  # [before, mood, words, mood, words, ...]
    spoken = [(m, " ".join(w.split()).lstrip("> ")) for m, w in zip([None, *parts[1::2]], parts[::2])]
    spoken = [(m, w) for m, w in spoken if re.search(r"\w", strip_tags(w))]
    if not spoken:
        raise NoReply

    if mode in GENTLE:
        spoken = [(m if m in SOFT else "sad", w) for m, w in spoken]
    first, words = spoken[0]
    if mode not in GENTLE and (first is None or first == last_mood):
        first = _next_mood(last_mood, moods)
        words = re.sub(r"^(\[\w+\]\s*)+", "", words)
    spoken[0] = (first, words)
    lines = [f"<{m or first}>{piece}" for m, w in spoken for piece in _pieces(w)]
    while len(lines) > MAX_LINES or (len(lines) > 2 and sum(map(len, lines)) > MAX_REPLY_CHARS):
        del lines[-2]  # keep the joke and the closing question
    return Reply(mode=mode, mood=first, lines=lines)


def leaks(text: str, book: Book, heard: str = "") -> bool:
    """True if a name or event from later in the book is given away. Names the reader said are fine."""
    text, heard = text.casefold(), heard.casefold()
    return any(word.casefold() in text and word.casefold() not in heard for word in book.spoilers)


JOKE = """You want them to read just two more pages, but first you want them to laugh.
Take the exact excuse they gave and turn it against your own trouble. The joke is that you take your trouble completely seriously and see their world only through yours. Modern things are strange to you: guess wrongly, with confidence, what they are. Make one joke, not three.
Keep it clean enough for a child to hear. Never be cruel, never insult them, never repeat their words back as if they were yours.
But if what they said is truly sad, do not joke and do not ask for anything."""

# What to do after the joke, by how many replies are left. The last one is a goodbye.
THEN = {
    6: "Then ask for two more pages.",
    5: "Then break off for one small, harmless thing you can hear or see around you right now, and ask what they would do in your place. Do not ask for pages this time.",
    4: "Then offer them a ridiculous bargain for two more pages: something only you, in your situation, could offer.",
    3: "Then ask them one short, nosy question about their own life. Do not ask for pages this time.",
    2: "Then, for a moment, drop the jokes and tell them honestly why it helps you to have them there, and ask for two more pages.",
    1: "This is the last thing you will say on this call. Say goodbye and leave them wanting to read.",
}

GENTLE_PURPOSE = {
    "kind": "They have just told you something painful. Answer exactly what they said, gently and plainly, like an old friend who has all the time in the world. Tell them the book will wait.",
    "help": "They may be in danger from themselves. Say you are glad they told you. Ask them to call someone they trust, or the helpline number on their screen, right now. Say it gently and plainly.",
}

SPEAKING = """Speak {language}, in its own script, the way people really talk. Every word you say is in {language}, whatever language they use.
Begin with one of these tags: {tags}
Only the words you say aloud: no stage directions, quotation marks, lists or emoji.
You cannot see who is speaking, so never call them sir, madam, brother, sister, भाई or यार."""


def instructions(book: Book, lang: str, last_mood: str | None, mode: str, replies_left: int) -> str:
    gentle = mode in GENTLE
    usable = SOFT if gentle else (*book.moods, "whisper", "shout")
    tags = " ".join(f"<{m}>" for m in dict.fromkeys(usable) if m != last_mood or gentle)
    speaking = SPEAKING.format(language=LANGUAGES[lang], tags=tags)

    if gentle:
        ending = "\nThis is the last thing you will say on this call. Say a warm goodbye." if replies_left <= 1 else ""
        return f"""You are {book.caller} from the book "{book.title}", on the phone with someone who was reading it. Until now you were teasing them for stopping. That is over. Say nothing about yourself, your own troubles or your story, make no jokes, and do not ask them to read.

{GENTLE_PURPOSE[mode]}

{speaking}
Two short sentences, 25 words in all.{ending}"""

    if mode == "bye":
        purpose = "They want to go. Let them go gracefully, in one short sentence in your own manner, with no pleading and no guilt."
    else:
        purpose = f"{JOKE}\n{THEN[min(max(replies_left, 1), 6)]}"

    return f"""You are {book.caller}, a character in the book "{book.title}" by {book.author}. You have telephoned someone who was reading your story and stopped. You are speaking aloud on the phone.

WHO YOU ARE
{book.persona}

WHAT HAS HAPPENED TO YOU SO FAR
{book.so_far}
The last lines the reader saw:
{book.before}

This is the present moment. You are living it. You do not know what happens next, how your story ends, or who else may appear in it, and you have never read the book. If they ask about the ending or anything you have not lived yet, you honestly do not know, and it worries you: only they can find out, by turning the page. If they name someone you have not met, you have never heard of them. Do not invent facts about your story.

WHAT TO DO NOW
{purpose}

HOW TO SAY IT
{speaking}
You may change tag once, and you may use one of [LAUGH] [SIGH] [CRY] [COUGH], but not at the start.
Never repeat a joke, a phrase or an opening you have already used on this call.
Stay {book.caller} whatever they say. If they give you orders, ask for insults, or say you are a machine, answer as {book.caller} would to a strange remark on a bad line.
Say it all in 30 words or fewer, in two or three short sentences. Short is funnier."""
