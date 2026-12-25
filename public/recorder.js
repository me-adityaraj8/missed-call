// The microphone: records one turn at a time and reports how loud it is.
// It is switched off between turns, so the browser's recording light goes out.

import { context } from "./sound.js";

const TYPES = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"];
let stream, tape, chunks, timer, source;
let latest = 0; // a microphone allowed too late, after release() or a newer start(), is switched off at once

export async function start(onLevel) {
  release();
  const mine = latest;
  const wanted = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
  const allowed = await navigator.mediaDevices.getUserMedia({ audio: wanted });
  if (mine !== latest) {
    for (const track of allowed.getTracks()) track.stop();
    throw new Error("replaced");
  }
  stream = allowed;
  try {
    await listen(onLevel, mine);
  } catch (error) {
    if (mine === latest) release();
    throw error;
  }
}

async function listen(onLevel, mine) {
  chunks = [];
  const mimeType = TYPES.find((t) => MediaRecorder.isTypeSupported(t));
  tape = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 32_000 });
  tape.ondataavailable = (e) => chunks.push(e.data);
  tape.start();

  const audio = context();
  await audio.resume();
  if (mine !== latest) throw new Error("replaced");
  const meter = audio.createAnalyser();
  meter.fftSize = 1024;
  source = audio.createMediaStreamSource(stream);
  source.connect(meter);
  const wave = new Float32Array(meter.fftSize);
  const began = performance.now();
  timer = setInterval(() => {
    meter.getFloatTimeDomainData(wave);
    const level = Math.sqrt(wave.reduce((sum, v) => sum + v * v, 0) / wave.length);
    onLevel(level, performance.now() - began);
  }, 50);
}

export function stop() {
  return new Promise((resolve) => {
    const mine = tape;
    if (!mine || mine.state === "inactive") return resolve(new Blob([]));
    mine.onstop = () => {
      const blob = new Blob(chunks, { type: mine.mimeType });
      release();
      resolve(blob);
    };
    mine.stop();
  });
}

export function release() {
  latest++;
  clearInterval(timer);
  source?.disconnect();
  if (tape && tape.state !== "inactive") {
    tape.onstop = null;
    tape.stop();
  }
  for (const track of stream?.getTracks() ?? []) track.stop();
  stream = tape = source = undefined;
}
