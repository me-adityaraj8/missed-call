// Decides when someone has finished talking, from how loud the microphone is.
// feed(level, ms) returns null while listening, "done" after speech, or "nothing".

const QUIETEST_SPEECH = 0.015;
const LOUDEST_ROOM = 0.03;
const REAL_SPEECH_MS = 200; // shorter sounds are clicks and coughs

export function createListener({ quietMs = 1200, maxMs = 25_000, noSpeechMs = 8000 } = {}) {
  let room = LOUDEST_ROOM, last = 0, spoken = 0, lastSpeech = 0;
  return {
    feed(level, ms) {
      const step = ms - last;
      last = ms;
      // the room's own noise: drops at once, creeps up slowly
      room = level < room ? level : Math.min(LOUDEST_ROOM, room + (level - room) * 0.003);
      if (level > Math.max(QUIETEST_SPEECH, room * 2.5)) {
        spoken += step;
        lastSpeech = ms;
      }
      const heard = spoken >= REAL_SPEECH_MS;
      if (heard && (ms - lastSpeech >= quietMs || ms >= maxMs)) return "done";
      if (!heard && ms >= noSpeechMs) return "nothing";
      return null;
    },
  };
}
