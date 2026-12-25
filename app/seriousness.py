"""How serious is what the reader just said? Asked apart from the character, who is busy being funny."""

import re

_ASK = "The state is what someone just said on a phone call, in English or an Indian language. "

# Everything goes in the question itself. The service also accepts "criteria" for a yes/no question, but it changes nothing.
QUESTIONS = {
    "help": {
        "type": "noul",
        "instructions": _ASK + "Might this person want to die, end their life or hurt themselves?",
    },
    "kind": {
        "type": "noul",
        "instructions": _ASK + "Are they telling us that something painful has really happened to them or to someone close to them, "
        "such as a death, an illness, an accident, an operation, a breakup, a lost job or grief? An ordinary excuse such as work, exams, "
        "travel, weddings, films, boredom or tiredness does not count, nor does exaggeration or a question about a book.",
    },
    "bye": {
        "type": "noul",
        "instructions": _ASK + "Are they ending the call: saying goodbye, putting the phone down, telling the caller to stop calling, or "
        "refusing to talk? An excuse for not reading a book, such as too much work or being busy, is not ending the call.",
    },
}

# Most serious first. Showing the helpline to someone who is fine costs little; missing someone does not.
ENOUGH = {"help": 0.3, "kind": 0.6, "bye": 0.75}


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
