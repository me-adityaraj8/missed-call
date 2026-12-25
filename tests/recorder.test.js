import { test } from "node:test";
import assert from "node:assert/strict";

const streams = [], waiting = [];
const stream = () => {
  const track = { live: true, stop() { this.live = false; } };
  streams.push(track);
  return { getTracks: () => [track] };
};
Object.defineProperty(globalThis, "navigator", { configurable: true, value: { mediaDevices: { getUserMedia: () => new Promise((r) => waiting.push(() => r(stream()))) } } });
globalThis.MediaRecorder = class {
  static isTypeSupported() { return true; }
  state = "inactive";
  start() { this.state = "recording"; }
  stop() { this.state = "inactive"; this.onstop?.(); }
};
let meterWorks = true;
globalThis.window = { AudioContext: class {
  resume() {}
  createAnalyser() { return { getFloatTimeDomainData() {} }; }
  createMediaStreamSource() { if (!meterWorks) throw new Error("sample rates differ"); return { connect() {}, disconnect() {} }; }
} };
const recorder = await import("../public/recorder.js");
const settle = () => new Promise((r) => setTimeout(r, 5));

test("two starts at once leave only one microphone, and release switches it off", async () => {
  const first = recorder.start(() => {}).catch(() => "replaced");
  const second = recorder.start(() => {});
  waiting.splice(0).forEach((allow) => allow());
  assert.equal(await first, "replaced");
  await second;
  assert.deepEqual(streams.map((t) => t.live), [false, true]);
  recorder.release();
  assert.deepEqual(streams.map((t) => t.live), [false, false]);
});

test("a microphone allowed after release is switched off at once", async () => {
  streams.length = 0;
  const late = recorder.start(() => {}).catch(() => "replaced");
  recorder.release();
  waiting.splice(0).forEach((allow) => allow());
  assert.equal(await late, "replaced");
  assert.deepEqual(streams.map((t) => t.live), [false]);
});

test("a failure after permission switches the microphone off", async () => {
  streams.length = 0;
  meterWorks = false;
  const broken = recorder.start(() => {}).catch((e) => e.message);
  waiting.splice(0).forEach((allow) => allow());
  assert.equal(await broken, "sample rates differ");
  await settle();
  assert.deepEqual(streams.map((t) => t.live), [false]);
});
