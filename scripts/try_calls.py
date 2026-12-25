"""Hold whole calls with a scripted reader, to hear how a conversation flows.

uv run --env-file .env scripts/try_calls.py [--lang en-IN hi-IN] [--times 1]
"""

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sarvamai import SarvamAI

from app.books import BOOKS
from app.call import REPLIES_PER_CALL, Call
from app.sarvam import Sarvam

READER = {
    "en-IN": [
        ["Sorry, work has been crazy. I just did not get time.", "Honestly, I opened Instagram and two hours disappeared.", "I don't know. Hide under the bed?", "What do I get if I read?", "I'm an engineer. I make apps.", "Fine. Two pages. Only two."],
        ["Who is this?", "Oh! I had exams. Thermodynamics.", "I would call the police, I think.", "Your book is a bit slow, to be honest.", "I live with my parents.", "Okay, okay. I will read tonight."],
    ],
    "hi-IN": [
        ["सॉरी, ऑफ़िस में बहुत काम था।", "सच बताऊँ? इंस्टाग्राम खोला और दो घंटे निकल गए।", "पता नहीं, मैं तो सो जाता।", "पढ़ने से मुझे क्या मिलेगा?", "मैं इंजीनियर हूँ, ऐप बनाता हूँ।", "ठीक है, दो पन्ने। बस दो।"],
        ["कौन बोल रहा है?", "अच्छा! मेरे एग्ज़ाम चल रहे थे।", "मैं तो पुलिस को फ़ोन करता।", "तुम्हारी किताब थोड़ी स्लो है यार।", "मम्मी पापा के साथ रहता हूँ।", "ठीक है, आज रात पढ़ूँगा।"],
    ],
}


def hold(sarvam: Sarvam, book: str, lang: str, says: list[str]) -> list[tuple[str, str]]:
    call, talk = Call(book, lang), []
    for i, said in enumerate(says):
        reply = call.reply(sarvam, said, REPLIES_PER_CALL - i)
        talk.append((said, f"[{call.mode}] {' '.join(reply.lines)}" if reply else "NO REPLY"))
    return talk


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--lang", nargs="*", default=list(READER))
    args.add_argument("--book", nargs="*", default=list(BOOKS))
    args = args.parse_args()
    sarvam = Sarvam(SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"], timeout=60), None)
    jobs = [(b, l, says) for b in args.book for l in args.lang for says in READER[l]]
    with ThreadPoolExecutor(4) as pool:
        for (book, lang, _), talk in zip(jobs, pool.map(lambda j: hold(sarvam, *j), jobs)):
            print(f"\n=== {book} {lang}")
            for said, reply in talk:
                print(f"  you: {said}\n  {reply}")


if __name__ == "__main__":
    main()
