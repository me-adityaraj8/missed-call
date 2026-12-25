# Missed Call (working title)

*The characters you left behind are phoning.*

## What and why

You stop reading a book. A few days later, a character from the scene you abandoned calls you. They hear your excuse, remind you what was happening, and get you to read two more pages.

It has to feel unique: other apps let you start a chat with a character, but here the character calls you. Track: Read More Books.

**It succeeds if** a stranger opens the link, laughs within 30 seconds, and ends up reading a page.

## What the user sees

1. **Shelf.** Two books, each showing "last read 9 days ago", a language picker, and a "Skip nine days" button.
2. **Incoming call.** Ringing, the character's name, Answer / Decline. Declining leaves a voicemail.
3. **The call.** The character speaks first. You talk, they answer. Live captions, a "Done talking" button, Hang up.
4. **Two more pages.** The call ends on the exact passage you stopped at, ready to read.
5. **Thank-you.** Finish the pages and the character leaves a short, happy message.

```
+---------------------------+
|       INCOMING CALL       |
|      Jonathan Harker      |
| Dracula's castle          |
|                           |
|   [ Decline ] [ Answer ]  |
|     AI-generated voice    |
+---------------------------+
```

**When it rings.** The browser remembers your place and the day you last read. If it has been three days or more, the phone rings when you next open the site. "Skip nine days" does this on demand. Ringing while the site is closed is the second extra below.

## The callers

| Book | Caller | Where you left them |
|---|---|---|
| Dracula (English) | Jonathan Harker | Every castle door is locked |
| Poos ki Raat, Premchand (Hindi) | Halku, a farmer | Freezing in his field at night with his dog, Jabra |

Each book starts with this one stopping point. More are the first extra below.

Calls work in English plus Hindi, Bengali, Tamil, Telugu, Gujarati, Kannada, Malayalam, Marathi, Punjabi and Odia. Book pages stay in their original language. Hindi and English get the most polish.

## How the character behaves

- Reacts to the *specific* excuse first, then the recap, then the ask. Two or three short sentences.
- Funny and wounded, never cruel. Moods change during the call; no two replies open the same way.
- If the reason is serious (illness, grief, distress), drops the guilt at once and is simply kind.
- If you say no or goodbye, lets you go gracefully.
- Never reveals anything past your page. The language model may already know these books, so giving it only the earlier text is not enough: it is also told what it cannot know, and tested with questions like "how does it end?"

## How it works

- One small Python web server (FastAPI) and one plain web page. No accounts, no database.
- Each turn: recorded speech -> Saaras (speech to text) -> Sarvam 105B (writes the reply) -> Sarvam's latest TTS model, streamed back. Measured wait: about 1 second, plus pause detection.
- The page stops recording after about a second of silence, or on "Done talking". Clips stay under 25 seconds (the API limit is 30).
- Opening lines, voicemails and thank-yous are recorded in advance, so the first words are instant and hand-picked.

## Constraints

- **Deadline:** 12 AM IST, 30 December. The 29th is the last full day.
- **Beta voice access ends with the hackathon, but judging comes after.** If the beta voice fails, the server switches to Sarvam's public voice model with the same voice and the emotion tags removed.
- **Credits:** 1,000 in total. A call costs roughly 4 credits (assumes 1 credit = Rs 1, and that the beta voice costs the same as Bulbul v3). Limits: 6 replies per call and 50 calls a day, both adjustable. Keep 300 credits for judging. Over the limit, the page plays a recorded sample call.
- **Secrets:** the API key and the beta model's name live only in environment settings, never in code, docs or posts. No endpoint may speak text sent by a visitor.
- **Privacy:** the app does not save recordings. The page says that speech is sent to Sarvam and that the voices are AI-generated.

## Not building

Real phone calls, sign-ups, uploading your own books, interrupting the character mid-sentence.

**It fails, even if it works, if** it feels like a chatbot in costume, repeats the same sad sigh, or spoils the book.

## Approaches considered

| | Trade-off |
|---|---|
| **Two-way browser call (chosen)** | Emotional voice and an easy link for judges, but no real phone rings |
| Real phone call | Best surprise, but costs per minute, needs judges' numbers, may not support the beta voice |
| Voice message only | Safest, but loses the reaction to your excuse |

The voice message is built first as a working base, then grows into the two-way call.

## Plan by day

| Day | Done when |
|---|---|
| 25 Dec | Design approved, first commit |
| 26 Dec | Shelf, ringing and the opening line work on a public link |
| 27 Dec | Two-way conversation works |
| 28 Dec | Writing polished, all languages, pages and thank-you |
| 29 Dec | README, demo video, final test, submit by evening |

**Extras, if there is time, in this order:** more stopping points per book; ring through a browser notification when the site is closed; set your place by photographing the page; a third book.

## Left to the builder

Visual style, Halku's voice, the host (it must run Python over HTTPS), exact wording, tests.
