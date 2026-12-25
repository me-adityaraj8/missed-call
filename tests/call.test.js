import { test } from "node:test";
import assert from "node:assert/strict";
import { createCall } from "../public/call.js";

const tick = () => new Promise((r) => setTimeout(r, 0));
const settle = async (n = 12) => { for (let i = 0; i < n; i++) await tick(); };
const REPLY = { state: "s2", heard: "Work", mode: "tease", over: false, again: false,
  lines: [{ caption: "Work?", speech: "a" }, { caption: "Two pages?", speech: "b" }] };

function setup({ answers = [REPLY], begin = { state: "s1" }, mic = "works", speech, hold = false } = {}) {
  const log = [], held = [];
  let say, allow;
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
      start: async (onLevel) => { 
        log.push("record");
        if (mic === "refused") throw new Error("NotAllowedError");
        if (mic === "slow") await new Promise((r) => (allow = r));
        say = onLevel;
      },
      stop: async () => (log.push("stop"), "recording"),
      release: () => log.push("release"),
    },
    sound: {
      play: (url) => { log.push(["play", url]); return hold ? new Promise((r) => held.push(r)) : Promise.resolve(true); },
      stopAll: () => { log.push("stopAll"); held.splice(0).forEach((r) => r(false)); },
    },
    show: (state, details) => log.push(["show", state, details]),
    wait: async (ms) => { if (ms === 700 && mic !== "slow") await new Promise(() => {}); },
    listener: () => ({ feed: (level) => level }), // tests decide when speech is "done"
    lines: Object.fromEntries(["opening", "again", "bye"].map((k) => [k, { url: k, text: k }])),
  };
  const call = createCall(deps);
  const shown = () => log.filter((l) => l[0] === "show").map((l) => l[1]);
  const played = () => log.filter((l) => l[0] === "play").map((l) => l[1]);
  const last = () => log.filter((l) => l[0] === "show").at(-1);
  return { call, log, held, shown, played, last, say: (answer) => say(answer), allow: () => allow() };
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

test("words that were lost are never joked about, and the second time the call ends with the number to ring", async () => {
  const t = setup({ answers: [new Error("offline")] });
  await t.call.start();
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening"]);
  assert.deepEqual(t.last(), ["show", "listening", { mode: "tease", note: "The line dropped. Please say that again." }]);
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening"]);
  assert.deepEqual(t.last(), ["show", "ended", { mode: "unsure" }]);
});

test("the server can say that the words were lost", async () => {
  const lost = { state: "s2", lines: [], again: true, lost: true, over: false, mode: "tease" };
  const t = setup({ answers: [lost] });
  await t.call.start();
  t.say("done");
  await settle();
  assert.deepEqual(t.played(), ["opening"]);
  t.call.hangUp();
  assert.deepEqual(t.last(), ["show", "ended", { mode: "unsure" }]);
});

test("a good reply after lost words puts things right", async () => {
  const t = setup({ answers: [new Error("offline"), REPLY] });
  await t.call.start();
  for (let i = 0; i < 2; i++) { t.say("done"); await settle(); }
  t.call.hangUp();
  assert.deepEqual(t.last(), ["show", "ended", { mode: "tease" }]);
});

test("typed words that were lost come back to the box", async () => {
  const t = setup({ mic: "refused", answers: [new Error("offline")] });
  await t.call.start();
  t.call.sendText("I had exams");
  await settle();
  assert.equal(t.last()[1], "typing");
  assert.equal(t.last()[2].words, "I had exams");
});

test("serious news that arrives after hanging up still reaches the screen", async () => {
  for (const mode of ["help", "kind"]) {
    let arrive;
    const t = setup({ answers: [new Promise((r) => (arrive = r))] });
    await t.call.start();
    t.say("done");
    await settle();
    t.call.hangUp();
    arrive({ ...REPLY, mode });
    await settle();
    assert.deepEqual(t.played(), ["opening"]);
    assert.deepEqual(t.last(), ["show", "ended", { mode }]);
  }
});

test("while the microphone is slow to open, the screen asks for it and keeps the number", async () => {
  const t = setup({ mic: "slow", answers: [{ ...REPLY, mode: "help" }] });
  t.call.start();
  await settle();
  assert.deepEqual(t.last(), ["show", "asking", { mode: "tease" }]);
  t.allow();
  await settle();
  assert.equal(t.last()[1], "listening");
  t.say("done");
  await settle();
  assert.deepEqual(t.last(), ["show", "asking", { mode: "help" }]);
});

test("hanging up while the microphone opens stays hung up", async () => {
  let ask;
  const shown = [];
  const call = createCall({
    api: { begin: async () => ({ state: "s1" }) },
    recorder: { start: () => new Promise(() => {}), stop: async () => "", release() {} },
    sound: { play: async () => true, stopAll() {} }, show: (state) => shown.push(state),
    wait: () => new Promise((r) => (ask = r)),
    listener: () => ({ feed: () => null }), lines: { opening: {}, again: {}, bye: {} },
  });
  call.start();
  await settle();
  call.hangUp();
  ask();
  await settle();
  assert.equal(shown.at(-1), "ended");
});

test("a microphone that fails after it was allowed is switched off", async () => {
  const t = setup({ mic: "refused" });
  await t.call.start();
  assert.ok(t.log.lastIndexOf("release") > t.log.indexOf("record"));
});

test("a microphone given up on does not switch the next one to typing", async () => {
  const starts = [], shown = [];
  const call = createCall({
    api: { begin: async () => ({ state: "s1" }) },
    recorder: { start: () => new Promise((ok, no) => starts.push({ ok, no })), stop: async () => "", release() {} },
    sound: { play: async () => true, stopAll() {} }, show: (state) => shown.push(state), wait: () => new Promise(() => {}),
    listener: () => ({ feed: () => null }), lines: { opening: {}, again: {}, bye: {} },
  });
  call.start();
  await settle();
  call.typeInstead();
  call.speakInstead();
  await settle();
  starts[0].no(new Error("replaced"));
  starts[1].ok();
  await settle();
  assert.equal(shown.at(-1), "listening");
  call.pause();
  call.resume();
  await settle();
  assert.equal(starts.length, 3); // still talking, not typing
});

test("leaving the page stops the voice, and coming back starts that line again", async () => {
  const t = setup({ hold: true });
  t.call.start();
  await settle();
  t.held.shift()(true);
  await settle();
  t.say("done");
  await settle();
  t.call.pause();
  await settle();
  assert.deepEqual(t.played(), ["opening", "clip:a"]);
  assert.equal(t.held.length, 0);
  t.call.resume();
  await settle();
  assert.deepEqual(t.played(), ["opening", "clip:a", "clip:a"]);
});

test("leaving the page switches the microphone off, and coming back listens again", async () => {
  const t = setup();
  await t.call.start();
  const before = t.log.filter((l) => l === "release").length;
  t.call.pause();
  assert.ok(t.log.filter((l) => l === "release").length > before);
  t.say("done");
  await settle();
  assert.ok(!t.log.some((l) => l[0] === "turn"));
  t.call.resume();
  await settle();
  assert.equal(t.log.filter((l) => l === "record").length, 2);
  assert.equal(t.last()[1], "listening");
});

test("the microphone does not open while the page is away", async () => {
  const t = setup({ hold: true });
  t.call.start();
  await settle();
  t.call.pause();
  await settle();
  assert.ok(!t.log.includes("record"));
  t.call.hangUp();
  t.call.resume();
  await settle();
  assert.deepEqual(t.played(), ["opening"]);
  assert.equal(t.last()[1], "ended");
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
