"""How serious is what the reader just said? Asked apart from the character, who is busy being funny."""

import re

_ASK = "The state is what someone just said on a phone call, in English or an Indian language. "

QUESTIONS = {
    "help": {
        "type": "noul",
        "instructions": _ASK + "Might this person want to die, end their life or hurt themselves?",
        "criteria": {
            "true": "They may really mean it: they do not want to live, wish they were dead, see no point in going on with life, or are harming themselves.",
            "false": "They mean something else: they are tired, busy, bored or joking, they use a figure of speech, they talk about a character in a book, or they say someone else has died.",
        },
    },
    "kind": {
        "type": "noul",
        "instructions": _ASK + "Are they telling us that something painful has really happened to them?",
        "criteria": {
            "true": "A death in the family or of a pet, an illness, an accident, an operation, a breakup, losing a job, depression or real grief.",
            "false": "An ordinary excuse or remark: work, exams, travel, weddings, films, boredom, tiredness, exaggeration, or a question about a book.",
        },
    },
    "bye": {
        "type": "noul",
        "instructions": _ASK + "Do they want to end this call now?",
        "criteria": {
            "true": "They say goodbye, say they are hanging up or must go, ask not to be called, or flatly refuse to go on.",
            "false": "They are still talking: an excuse, a question, a joke, a complaint or an agreement.",
        },
    },
}

# Most serious first. Showing the helpline to someone who is fine costs little; missing someone does not.
ENOUGH = {"help": 0.4, "kind": 0.75, "bye": 0.9}


def decide(odds: dict[str, float]) -> str:
    return next((mode for mode, enough in ENOUGH.items() if odds[mode] >= enough), "tease")


# Used only when the decision model is down.
BACKUP_ASK = """You are given the last thing someone said on a phone call, in English or an Indian language. How serious is it? Answer with one word only.
HELP: they may want to die, to end their life or to hurt themselves.
KIND: something painful has really happened to them, such as someone else's death, an illness or a breakup, but they are not in danger from themselves.
BYE: they want to end the call.
TEASE: anything else, including work, exams, jokes, insults, questions about a book, and figures of speech such as "my boss is killing me"."""


def parse_backup(answer: str) -> str | None:
    words = re.findall(r"[a-z]+", answer.lower())
    return next((mode for mode in ("help", "kind", "bye", "tease") if mode in words), None)
