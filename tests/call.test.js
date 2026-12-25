import { test } from "node:test";
import assert from "node:assert/strict";
import { createCall } from "../public/call.js";

const tick = () => new Promise((r) => setTimeout(r, 0));
const settle = async (n = 12) => { for (let i = 0; i < n; i++) await tick(); };
const REPLY = { state: "s2", heard: "Work", mode: "tease", over: false, again: false,
  lines: [{ caption: "Work?", speech: "a" }, { caption: "Two pages?", speech: "b" }] };

function setup({ answers = [REPLY], begin = { state: "s1" }, mic = "works", speech, hold = false } = {}) {
  const log = [], held = [];
  let say;
  const deps = {
    api: {
      begin: async () => { log.push("begin"); if (begin instanceof Error) throw begin; return begin; },
      turn: async (state, said) => {
        log.push(["turn", state, said]);
        const a = answers.length > 1 ? answers.shift() : answers[0];
        if (a instanceof Error) throw a;
        return a instanceof Promise ? await a : a;
      },
      speech: speech ?? (async (token) => (log.push(["fetch", token]), `clip:${token}`)),
    },
    recorder: {
      start: async (onLevel) => { log.push("record"); if (mic !== "works") throw new Error("NotAllowedError"); say = onLevel; },
      stop: async () => (log.push("stop"), "recording"),
      release: () => log.push("release"),
    },
    sound: {
      play: (url) => { log.push(["play", url]); return hold ? new Promise((r) => held.push(r)) : Promise.resolve(true); },
      stopAll: () => { log.push("stopAll"); held.splice(0).forEach((r) => r(false)); },
    },
    show: (state, details) => log.push(["show", state, details]),
    wait: async () => {},
    listener: () => ({ feed: (level) => level }), // tests decide when speech is "done"
    lines: Object.fromEntries(["opening", "again", "bye"].map((k) => [k, { url: k, text: k }])),
  };
  const call = createCall(deps);
  const shown = () => log.filter((l) => l[0] === "show").map((l) => l[1]);
  const played = () => log.filter((l) => l[0] === "play").map((l) => l[1]);
  return { call, log, held, shown, played, say: (answer) => say(answer) };
}

test("a whole turn: opening, listen, think, speak, listen again", async () => {
  const t = setup();
  await t.call.start();
  assert.deepEqual(t.shown(), ["speaking", "listening"]);
  t.say("done");
  await settle();
  assert.deepEqual(t.shown(), ["speaking", "listening", "thinking", "speaking", "speaking", "listening"]);
  assert.deepEqual(t.played(), ["opening", "clip:a", "clip:b"]);
  assert.deepEqual(t.log.find((l) => l[0] === "turn"), ["turn", "s1", { audio: "recording" }]);
});

test("the microphone is off while the caller speaks", async () => {
  const t = setup({ hold: true });
  t.call.start();
  await settle();
  assert.ok(!t.log.includes("record"));
});

test("Done talking sends at once, and only once", async () => {
  const t = setup();
  await t.call.start();
  t.call.doneTalking();
  t.call.doneTalking();
  t.say("done");
  await settle();
  assert.equal(t.log.filter((l) => l[0] === "turn").length, 1);
});

test("the next sentence is fetched while the first plays", async () => {
  const t = setup({ hold: true });
  t.call.start();
  await settle();
  t.held.shift()(true);
  await settle();
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening", "clip:a"]);
  assert.ok(t.log.some((l) => l[0] === "fetch" && l[1] === "b"));
});

test("refused microphone opens the typing box, and the call goes on", async () => {
  const t = setup({ mic: "refused" });
  await t.call.start();
  assert.equal(t.shown().at(-1), "typing");
  t.call.sendText("I had exams");
  await settle();
  assert.deepEqual(t.log.find((l) => l[0] === "turn"), ["turn", "s1", { text: "I had exams" }]);
  assert.deepEqual(t.played(), ["opening", "clip:a", "clip:b"]);
  assert.equal(t.shown().at(-1), "typing");
});

test("typing instead turns the microphone off", async () => {
  const t = setup();
  await t.call.start();
  t.call.typeInstead();
  assert.equal(t.log.filter((l) => l === "release").length > 0, true);
  assert.equal(t.shown().at(-1), "typing");
  t.say("done");
  await settle();
  assert.ok(!t.log.some((l) => l[0] === "turn"));
});

test("hanging up releases the microphone, stops sound and sends nothing", async () => {
  const t = setup();
  await t.call.start();
  t.call.hangUp();
  t.say("done");
  await settle();
  assert.ok(t.log.includes("release") && t.log.includes("stopAll"));
  assert.ok(!t.log.some((l) => l[0] === "turn"));
  assert.equal(t.shown().at(-1), "ended");
  assert.equal(t.shown().filter((s) => s === "ended").length, 1);
});

test("hanging up during the opening does not start the microphone", async () => {
  const t = setup({ hold: true });
  t.call.start();
  await settle();
  t.call.hangUp();
  await settle();
  assert.ok(!t.log.includes("record"));
});

test("a microphone allowed after hanging up is released", async () => {
  const t = setup();
  let allow;
  const releases = [];
  const call = createCall({
    api: { begin: async () => ({ state: "s1" }) },
    recorder: { start: () => new Promise((r) => (allow = r)), stop: async () => "", release: () => releases.push(1) },
    sound: { play: async () => true, stopAll() {} }, show() {}, wait: async () => {},
    listener: () => ({ feed: () => null }), lines: { opening: {}, again: {}, bye: {} },
  });
  call.start();
  await settle();
  call.hangUp();
  const before = releases.length;
  allow();
  await settle();
  assert.ok(releases.length > before);
});

test("a reply arriving after hang-up is ignored", async () => {
  let arrive;
  const t = setup({ answers: [new Promise((r) => (arrive = r))] });
  await t.call.start();
  t.say("done");
  await settle();
  t.call.hangUp();
  arrive(REPLY);
  await settle();
  assert.deepEqual(t.played(), ["opening"]);
  assert.equal(t.shown().at(-1), "ended");
});

test("lost connection plays 'again', then 'bye' the second time", async () => {
  const t = setup({ answers: [new Error("offline")] });
  await t.call.start();
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening", "again"]);
  assert.equal(t.shown().at(-1), "listening");
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening", "again", "bye"]);
  assert.equal(t.shown().at(-1), "ended");
});

test("saying nothing is not sent to the server", async () => {
  const t = setup();
  await t.call.start();
  t.say("nothing");
  await settle();
  assert.deepEqual(t.played(), ["opening", "again"]);
  assert.ok(!t.log.some((l) => l[0] === "turn"));
});

test("a good reply forgives an earlier bad line", async () => {
  const again = { state: "s2", lines: [], again: true, over: false, mode: "tease" };
  const t = setup({ answers: [again, REPLY, again, REPLY] });
  await t.call.start();
  for (let i = 0; i < 3; i++) { t.say("done"); await settle(); }
  assert.equal(t.shown().at(-1), "listening");
  assert.ok(!t.played().includes("bye"));
});

test("the last reply ends the call without the recorded goodbye", async () => {
  const t = setup({ answers: [{ ...REPLY, over: true }] });
  await t.call.start();
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening", "clip:a", "clip:b"]);
  assert.deepEqual(t.log.at(-1), ["show", "ended", { mode: "tease" }]);
});

test("kind and help reach the screen while the caller is still speaking", async () => {
  const t = setup({ answers: [{ ...REPLY, mode: "help" }] });
  await t.call.start();
  t.say("done");
  await settle();
  const speaking = t.log.filter((l) => l[1] === "speaking").at(-1);
  assert.equal(speaking[2].mode, "help");
  assert.equal(t.log.filter((l) => l[1] === "listening").at(-1)[2].mode, "help");
});

test("a painful call never ends with the recorded plea to read", async () => {
  const again = { state: "s3", lines: [], again: true, over: true, mode: "kind" };
  const t = setup({ answers: [{ ...REPLY, mode: "kind" }, again] });
  await t.call.start();
  for (let i = 0; i < 2; i++) { t.say("done"); await settle(); }
  assert.deepEqual(t.played(), ["opening", "clip:a", "clip:b"]); // nor with the joke about the bad line
  assert.deepEqual(t.log.at(-1), ["show", "ended", { mode: "kind" }]);
});

test("a voice that fails still shows its words", async () => {
  const t = setup({ speech: async () => { throw new Error("503"); } });
  await t.call.start();
  t.say("done");
  await settle();
  const captions = t.log.filter((l) => l[1] === "speaking").map((l) => l[2].caption);
  assert.deepEqual(captions, ["opening", "Work?", "Work? Two pages?"]);
  assert.equal(t.shown().at(-1), "listening");
});

test("over the limit hands over to the recorded sample", async () => {
  const t = setup({ begin: { sample: true } });
  await t.call.start();
  assert.equal(t.shown().at(-1), "sample");
  assert.ok(!t.log.includes("record"));
});

test("no connection at the start says goodbye", async () => {
  const t = setup({ begin: new Error("offline") });
  await t.call.start();
  assert.deepEqual(t.played(), ["opening", "bye"]);
  assert.equal(t.shown().at(-1), "ended");
});
