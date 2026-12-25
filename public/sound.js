// All sound goes through here: one audio element for voices, an oscillator bell for the ring.
// One reused element, started on a tap, is what lets iPhones play later clips.

const SILENCE = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=";
const voice = typeof Audio === "undefined" ? null : new Audio();
let bell, bellTimer, settle;

export function context() {
  return (bell ??= new (window.AudioContext || window.webkitAudioContext)());
}

export function unlock() {
  context().resume();
  if (voice.paused) {
    voice.src = SILENCE;
    voice.play().catch(() => {});
  }
}

function strike(start, seconds) {
  // an old two-gong phone: both gongs hammered about twenty times a second
  for (const pitch of [1050, 1320]) {
    const tone = bell.createOscillator(), hammer = bell.createOscillator(), depth = bell.createGain(), out = bell.createGain();
    tone.type = "triangle";
    tone.frequency.value = pitch;
    hammer.type = "square";
    hammer.frequency.value = 20;
    depth.gain.value = 0.05;
    out.gain.setValueAtTime(0.06, start);
    out.gain.setValueAtTime(0.06, start + seconds);
    out.gain.exponentialRampToValueAtTime(0.0001, start + seconds + 0.25);
    hammer.connect(depth).connect(out.gain);
    tone.connect(out).connect(bell.destination);
    for (const o of [tone, hammer]) {
      o.start(start);
      o.stop(start + seconds + 0.25);
    }
  }
}

export function ring() {
  // India's ringing pattern: 0.4 s on, 0.2 off, 0.4 on, 2 off
  stopRing();
  const once = () => {
    if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.([400, 200, 400]);
    if (bell?.state !== "running") return;
    strike(bell.currentTime, 0.4);
    strike(bell.currentTime + 0.6, 0.4);
  };
  once();
  bellTimer = setInterval(once, 3000);
}

function stopRing() {
  clearInterval(bellTimer);
  bellTimer = null;
}

// Resolves true when the clip played to its end, false if it was stopped or could not play.
export function play(url) {
  stopAll();
  return new Promise((resolve) => {
    settle = resolve;
    const done = (ok) => () => settle === resolve && ((settle = null), resolve(ok));
    voice.onended = done(true);
    voice.onerror = done(false);
    voice.src = url;
    voice.play().catch(done(false));
  });
}

export function stopAll() {
  stopRing();
  if (!voice) return;
  voice.onended = voice.onerror = null;
  voice.pause();
  const wasPlaying = settle;
  settle = null;
  wasPlaying?.(false);
}
