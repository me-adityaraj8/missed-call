# Missed Call

**Stop reading a book, and someone from the book phones you.**

Jonathan Harker is still locked in Dracula's castle, exactly where you left him nine days ago. He would like to know where you have been. Answer, make your excuses out loud, and he answers back. Then the book opens at the page you stopped on.

**Try it: https://missed-call-taupe.vercel.app** (tap "Skip nine days", then answer)

**Watch it:** [two-minute demo](docs/demo.mp4)

![Jonathan Harker calling from a locked castle](docs/images/ringing.png)

Built for the Sarvam Year-End Hackathon, Read More Books track.

## Why

Reading apps send a badge or a streak warning, and those are easy to swipe away. It is harder to ignore a man who is cold, locked in and a little hurt that you closed the book on him. The whole call takes about a minute and ends with two pages to read.

## Who calls

| Book | Caller | Where you left him |
|---|---|---|
| *Dracula*, Bram Stoker | Jonathan Harker, solicitor | In the castle, with every door locked. He is thinking of complaining about the hotel. |
| *पूस की रात*, Premchand | Halku, farmer | In his field on a winter night with his dog Jabra. He would like to know what a blanket feels like. |

Both speak English, Hindi, Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Marathi, Punjabi and Odia.

![The shelf with two books](docs/images/shelf.png)

## What happens in a call

1. You speak. The browser notices when you stop and sends that one clip.
2. **Saaras v4** (speech to text) writes down what you said.
3. **Sarvam Prism** (yes/no decisions) judges how serious it was, in about a tenth of a second. See below.
4. **Sarvam-105B Conversations** writes the reply in character, with an emotion for each part: angry, sad, a whisper, a sigh.
5. **Sarvam's latest TTS model** speaks it with those emotions. If it is unavailable, Bulbul v4 Flash takes over.

On a laptop, the caller starts answering about two and a half seconds after you stop talking: 1.2 seconds to be sure you have finished, then about 1.2 more to hear, judge, think and speak (the middle of 8 turns; the slowest, on a server that had just started, took 2). The openings, voicemails and goodbyes are recorded ahead of time with the same voices, so the phone is always answered at once.

## He knows when to stop joking

The caller is there to tease you about your excuses. Some reasons for not reading are not excuses.

- If you say someone has died, or you are ill or heartbroken, he drops the act, says so kindly, and does not ask you to read.
- If you say you may hurt yourself, the page also shows Tele-MANAS (14416), India's free mental health line, for the rest of the call.
- If that judgement cannot be made because a service or the connection is down, he does not joke. The page asks you to say it again, and if the call ends that way, it shows the number too.

This check is separate from the character. When one model did both jobs, it was too busy being funny: in 96 trials it misread about half of the serious ones. `scripts/try_sorting.py` tries 217 sayings in the eleven languages.

He is also told not to say what happens next in the book. As a second guard, replies are checked against a list of names and words that would give it away. That list covers English and much of the Hindi.

## Privacy

What you say is sent to Sarvam to be understood and answered. The app keeps no recordings and no transcripts. Your place in each book is stored in your own browser. Every voice is AI-generated, and the page says so.

## Run it

You need [uv](https://docs.astral.sh/uv/) and a [Sarvam API key](https://dashboard.sarvam.ai).

```bash
uv venv && uv pip install -r requirements-dev.txt
```

Put your key in a file called `.env`:

```
SARVAM_API_KEY=your key
```

```bash
uv run --env-file .env uvicorn app.main:app --port 8420
```

Then open http://localhost:8420.

No key? The phone still rings, and plays a sample call:

```bash
uv run uvicorn app.main:app --port 8420
```

| Setting | What it does |
|---|---|
| `SARVAM_API_KEY` | Needed for live calls |
| `SARVAM_TTS_MODEL` | Another voice model to try first. Without it, Bulbul v4 Flash speaks. |
| `CALLS_PER_DAY` | Live calls allowed each day, 50 if not set. After that, callers hear the sample call. |
| `KV_REST_API_URL`, `KV_REST_API_TOKEN` | A Redis store for counting calls on a public site. Without it, counts are kept in memory. |

Tests:

```bash
uv run pytest -q
```

```bash
node --test tests/*.test.js
```

With the app running and Google Chrome installed, this drives the real page with faked answers:

```bash
node scripts/check_page.mjs
```

## How it is put together

Python (FastAPI) on Vercel, and plain JavaScript in the browser with no build step. The server keeps nothing between turns: the state of a call travels with the browser, signed so it cannot be changed.

| Where | What |
|---|---|
| `app/character.py` | Who the callers are and how they talk |
| `app/seriousness.py` | When to stop joking |
| `app/call.py`, `app/sarvam.py` | One turn of a call, and the Sarvam requests with their fallbacks |
| `public/` | The page, the phone, the microphone, the recorded lines |
| `content/` | The passages and the scripts for the recorded lines |
| `scripts/` | Recording lines, and trying the character against many sayings |

## Sources

Both books are out of copyright. The text is from Project Gutenberg and Hindi Wikisource, and the Hindi was corrected line by line against the page scans. Details are in [content/SOURCES.md](content/SOURCES.md). Built with help from Claude Code.
