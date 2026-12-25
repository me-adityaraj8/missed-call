import { test } from "node:test";
import assert from "node:assert/strict";
import { createListener } from "../public/silence.js";

// Feeds [level, seconds] stretches every 50 ms; returns the first answer and when it came.
function hear(...stretches) {
  const listener = createListener({ quietMs: 1200, maxMs: 25_000, noSpeechMs: 8000 });
  let ms = 0;
  for (const [level, seconds] of stretches)
    for (const end = ms + seconds * 1000; ms < end; ms += 50) {
      const answer = listener.feed(level, ms);
      if (answer) return [answer, ms];
    }
  return [null, ms];
}

test("speech then 1.2 s of quiet is done", () => {
  const [answer, at] = hear([0.002, 0.5], [0.1, 2], [0.002, 3]);
  assert.equal(answer, "done");
  assert.ok(at >= 3650 && at <= 3800, `stopped at ${at}`);
});
test("a short pause is not the end", () => {
  assert.equal(hear([0.1, 1], [0.002, 0.6], [0.1, 1], [0.002, 0.6])[0], null);
});
test("25 s of speech is cut off", () => {
  assert.deepEqual(hear([0.1, 40]), ["done", 25_000]);
});
test("8 s without speech is nothing", () => {
  assert.deepEqual(hear([0.002, 20]), ["nothing", 8000]);
});
test("a click or a cough is not speech", () => {
  assert.equal(hear([0.002, 1], [0.3, 0.1], [0.002, 20])[0], "nothing");
});
test("a steady fan is not speech, but talking over it is", () => {
  assert.equal(hear([0.025, 20])[0], "nothing");
  assert.equal(hear([0.025, 1], [0.15, 2], [0.025, 3])[0], "done");
});
test("someone who talks at once is heard", () => {
  assert.equal(hear([0.12, 1], [0.01, 0.2], [0.12, 1], [0.004, 2])[0], "done");
});
