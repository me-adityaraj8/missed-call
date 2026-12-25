"""Record the callers' fixed lines.

uv run --env-file .env scripts/record_lines.py --lang en-IN --lang hi-IN [--only dracula/opening] [--voice ID] [--out DIR]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sarvamai import SarvamAI

from app.books import BOOKS
from app.tags import problems, strip_tags

ROOT = Path(__file__).resolve().parent.parent
GAP_SECONDS = 0.25


def join(pieces: list[bytes], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        inputs, chain = [], ""
        for i, audio in enumerate(pieces):
            part = Path(tmp) / f"{i}.mp3"
            part.write_bytes(audio)
            inputs += ["-i", str(part)]
            chain += f"[{i}:a]apad=pad_dur={GAP_SECONDS}[p{i}];"
        chain += "".join(f"[p{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=0:a=1[out]"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", chain,
             "-map", "[out]", "-ac", "1", "-b:a", "64k", "-map_metadata", "-1", str(out)],
            check=True,
        )


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--lang", action="append", required=True)
    args.add_argument("--only")
    args.add_argument("--voice")
    args.add_argument("--out", type=Path, default=ROOT / "public" / "lines")
    args = args.parse_args()

    lines = json.loads((ROOT / "content" / "lines.json").read_text(encoding="utf-8"))
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=90)
    jobs = [
        (book, lang, kind, pieces)
        for book, langs in lines.items()
        for lang in args.lang
        for kind, pieces in langs[lang].items()
        if args.only in (None, f"{book}/{kind}")
    ]
    bad = [(b, l, k, p, problems(p)) for b, l, k, ps in jobs for p in ps if problems(p)]
    if bad:
        sys.exit(f"Fix these first: {bad}")

    def record(job) -> None:
        book, lang, kind, pieces = job
        audio = [
            b"".join(client.text_to_speech.convert_stream(
                text=piece, language_code=lang, model=os.environ["SARVAM_TTS_MODEL"],
                speaker=args.voice or BOOKS[book].voice))
            for piece in pieces
        ]
        join(audio, args.out / book / lang / f"{kind}.mp3")
        print("recorded", book, lang, kind, flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, jobs))

    captions = {
        book: {lang: {kind: strip_tags(" ".join(p)) for kind, p in kinds.items()} for lang, kinds in langs.items()}
        for book, langs in lines.items()
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "captions.json").write_text(json.dumps(captions, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
