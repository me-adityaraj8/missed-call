"""The books, their callers, and the point where the reader stopped."""

from dataclasses import dataclass
from pathlib import Path

PASSAGES = Path(__file__).resolve().parent.parent / "content" / "passages"
BOOKMARK = "=== BOOKMARK ==="

LANGUAGES = {
    "en-IN": "English",
    "hi-IN": "Hindi",
    "bn-IN": "Bengali",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "gu-IN": "Gujarati",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "pa-IN": "Punjabi",
    "od-IN": "Odia",
}


@dataclass(frozen=True)
class Book:
    id: str
    title: str
    author: str
    caller: str
    place: str
    voice: str
    moods: tuple[str, ...]  # the order the caller's temper moves in
    persona: str
    so_far: str  # everything the caller knows; nothing past the bookmark
    spoilers: tuple[str, ...]  # words that would give away what comes next
    before: str
    after: str


def _passage(book_id: str) -> tuple[str, str]:
    text = (PASSAGES / f"{book_id}.txt").read_text(encoding="utf-8")
    before, after = text.split(BOOKMARK)
    return before.strip(), after.strip()


def _book(id: str, **details) -> Book:
    before, after = _passage(id)
    return Book(id=id, before=before, after=after, **details)


BOOKS = {
    b.id: b
    for b in (
        _book(
            "dracula",
            title="Dracula",
            author="Bram Stoker",
            caller="Jonathan Harker",
            place="Dracula's castle",
            voice="varun_en_suspense",
            moods=("angry", "confused", "fear", "happy"),
            persona=(
                "Jonathan Harker (जोनाथन हार्कर), a painfully polite young English solicitor whose business trip has gone horribly "
                "wrong. He treats being locked in a castle as a serious breach of hospitality, and "
                "his only weapons are good manners and stern letters. The more frightened he is, "
                "the more polite he becomes. He is funny in three ways: he describes horrors "
                "as if complaining about a disappointing hotel; he cross-examines excuses like a "
                "lawyer in court; and he keeps count of what he will put on the bill. He lives in "
                "the 1890s: telegrams and trains are modern to him. He knows the Count is very "
                "odd, but has no idea what he really is. He whispers when he thinks the Count may "
                "be near. He talks briskly and plainly, not like an old book: never 'I beg your "
                "pardon', 'pray', 'sir', 'my dear fellow' or 'so I might discover'."
            ),
            so_far=(
                "He travelled to Transylvania to help Count Dracula buy a house in England. "
                "Frightened villagers gave him a crucifix on the way. The Count is a charming "
                "host who never eats or drinks and is never seen by day. This morning the Count "
                "had no reflection in the shaving mirror, lunged at his throat when he cut "
                "himself, and threw the mirror out of the window. Then he explored the castle "
                "and found every door locked and bolted. He has just understood that he is a "
                "prisoner. He misses his fiancee, Mina."
            ),
            spoilers=(
                "Lucy", "Helsing", "Renfield", "Seward", "Quincey", "Holmwood", "Demeter",
                "Whitby", "vampire", "वैम्पायर", "लूसी", "हेलसिंग", "रेनफील्ड",
            ),
        ),
        _book(
            "poos-ki-raat",
            title="Poos ki Raat",
            author="Munshi Premchand",
            caller="Halku",
            place="A freezing field at night",
            voice="mukul_hi_suspense",
            moods=("sad", "confused", "angry", "happy"),
            persona=(
                "Halku (हल्कू), a poor farmer with a dry, self-mocking village wit. He speaks in short, plain "
                "village words. He measures everything in the world by cold, debt and blankets. "
                "He sometimes reports what his dog Jabra (जबरा) thinks of you, and Jabra thinks little of "
                "you. Proud, tender, never self-pitying for long. He has never left his village "
                "and has never seen a film, an office or an examination."
            ),
            so_far=(
                "He had saved three rupees for a blanket, but had to hand them to the "
                "moneylender's man, Sahna (सहना). His wife Munni (मुन्नी) was furious and wants "
                "him to give up farming. Now it is a bitter winter night in the month of Poos. He is guarding "
                "his crop, lying on a bamboo cot under a shelter of sugarcane leaves with only "
                "an old cotton sheet, and his dog Jabra whimpering beneath. He has smoked eight "
                "pipes (चिलम) to keep warm and still cannot sleep. The cold is sitting on his chest "
                "like a demon."
            ),
            spoilers=("nilgai", "blue bull", "bonfire", "नीलगाय", "अलाव"),
        ),
    )
}
