"""Transcribe every recorded line and flag the ones that do not match their text.

uv run --env-file .env scripts/check_lines.py [--lang ta-IN ...]
"""

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from sarvamai import SarvamAI

ROOT = Path(__file__).resolve().parent.parent / "public" / "lines"
TAG_WORDS = re.compile(r"\b(angry|confused|whisper|shout|sigh|laugh|happy|fear)\b", re.I)


def plain(text: str) -> str:
    return re.sub(r"[^\w]|_", "", text.replace("़", "").casefold())


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--lang", nargs="*")
    wanted = args.parse_args().lang
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)
    captions = json.loads((ROOT / "captions.json").read_text(encoding="utf-8"))
    jobs = [(b, l, k, t) for b, ls in captions.items() for l, ks in ls.items() for k, t in ks.items()
            if not wanted or l in wanted]

    def check(job):
        book, lang, kind, text = job
        with open(ROOT / book / lang / f"{kind}.mp3", "rb") as f:
            heard = client.speech_to_text.transcribe(file=f, model="saaras:v4", language_code=lang).transcript or ""
        score = SequenceMatcher(None, plain(text), plain(heard), autojunk=False).ratio()
        spoken_tag = bool(TAG_WORDS.search(heard)) and not TAG_WORDS.search(text)
        return score, spoken_tag, book, lang, kind, text, heard

    with ThreadPoolExecutor(6) as pool:
        results = sorted(pool.map(check, jobs))
    weak = [r for r in results if r[0] < 0.8 or r[1]]
    for score, spoken_tag, book, lang, kind, text, heard in weak:
        print(f"{score:.2f} {'TAG SPOKEN ' if spoken_tag else ''}{book}/{lang}/{kind}\n   text:  {text}\n   heard: {heard}")
    print(f"{len(results) - len(weak)} of {len(results)} match; lowest score {results[0][0]:.2f}")
    sys.exit(bool(weak))


if __name__ == "__main__":
    main()
