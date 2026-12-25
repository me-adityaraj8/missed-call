import json
import re
from pathlib import Path

from app.books import LANGUAGES
from app.tags import problems, strip_tags

LINES = json.loads(Path("content/lines.json").read_text(encoding="utf-8")) if Path("content/lines.json").exists() else {}
KINDS = {"opening", "voicemail", "again", "bye", "thanks"}


def test_strip_tags():
    assert strip_tags("<angry>Nine days!</angry> [SIGH] <whisper>Please.") == "Nine days! Please."


def test_problems():
    assert problems("<happy>Hello [LAUGH]") == []
    assert problems("<lust>Hello") and problems("<furious>Hello") and problems("a" * 481)
    assert problems("<happy>") and problems("Hello [BOOM]")


def test_every_line_is_speakable():
    assert set(LINES) == {"dracula", "poos-ki-raat"}
    for langs in LINES.values():
        assert set(langs) == set(LANGUAGES)
        for kinds in langs.values():
            assert set(kinds) == KINDS
            assert all(problems(p) == [] for pieces in kinds.values() for p in pieces)
            assert len(strip_tags(" ".join(kinds["opening"]))) <= 180


def test_each_kind_starts_with_its_own_emotion():
    for langs in LINES.values():
        for kinds in langs.values():
            first = [re.match(r"<(\w+)>", pieces[0]).group(1) for pieces in kinds.values()]
            assert len(set(first)) == len(KINDS)
