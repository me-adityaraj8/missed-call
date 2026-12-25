"""Emotion and sound tags the voice understands."""

import re

EMOTIONS = {"happy", "sad", "angry", "fear", "confused", "whisper", "shout"}
SOUNDS = {"LAUGH", "CRY", "SIGH", "COUGH"}
MAX_CHARS = 480

ANY_TAG = re.compile(r"</?\w+>|\[/?\w+\]")


def strip_tags(text: str) -> str:
    return " ".join(ANY_TAG.sub(" ", text).split())


def problems(piece: str) -> list[str]:
    found = []
    if len(piece) > MAX_CHARS:
        found.append(f"longer than {MAX_CHARS} characters")
    if not strip_tags(piece):
        found.append("no words")
    for tag in ANY_TAG.findall(piece):
        name = tag.strip("<>/[]")
        if name not in (SOUNDS if tag.startswith("[") else EMOTIONS):
            found.append(f"unknown tag {tag}")
    return found
