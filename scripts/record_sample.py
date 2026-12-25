"""Record the sample call in content/sample.json, played when the day's live calls run out.

uv run --env-file .env scripts/record_sample.py
"""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

from record_lines import ROOT, join
from sarvamai import SarvamAI

from app.books import BOOKS
from app.tags import strip_tags

OUT = ROOT / "public" / "sample"


def main() -> None:
    sample = json.loads((ROOT / "content" / "sample.json").read_text(encoding="utf-8"))
    client = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60)

    def record(job) -> None:
        book, call, i, (who, text) = job
        voice = BOOKS[book].voice if who == "caller" else call["reader_voice"]
        pieces = re.split(r"(?=<\w+>)", text) if who == "caller" else [text]
        join([
            b"".join(client.text_to_speech.convert_stream(
                text=piece, language_code=call["lang"], model=os.environ["SARVAM_TTS_MODEL"], speaker=voice))
            for piece in pieces if piece
        ], OUT / book / f"{i}.mp3")

    jobs = [(book, call, i, line) for book, call in sample.items() for i, line in enumerate(call["talk"])]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, jobs))
    shown = {
        book: [{"who": who, "text": strip_tags(text), "url": f"/sample/{book}/{i}.mp3"}
               for i, (who, text) in enumerate(call["talk"])]
        for book, call in sample.items()
    }
    (OUT / "sample.json").write_text(json.dumps(shown, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
