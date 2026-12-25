// Drives the real page in Chrome at phone size, with Sarvam's answers faked, so it costs nothing.
//
//   node scripts/check_page.mjs [http://localhost:8420/]
//
// Needs Google Chrome. Set CHROME if it is not in the usual place on a Mac.

import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const url = process.argv[2] ?? "http://localhost:8420/";
const CHROME = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const profile = mkdtempSync(join(tmpdir(), "missed-call-"));
const chrome = spawn(CHROME, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--no-first-run", "--mute-audio",
  // the checks run side by side, and Chrome slows the clocks of pages it thinks nobody is looking at
  "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows", "about:blank"], { stdio: "ignore" });
process.on("exit", () => chrome.kill());
for (const signal of ["SIGINT", "SIGTERM", "SIGHUP", "SIGALRM"]) process.on(signal, () => process.exit(1)); // so Chrome never outlives this
setTimeout(() => { console.log("gave up after 90 seconds"); process.exit(1); }, 90_000).unref();
const portFile = join(profile, "DevToolsActivePort");
while (!existsSync(portFile)) await sleep(50);
const port = readFileSync(portFile, "utf8").split("\n")[0];

// In the page: no real microphone, voice or server for calls. window.fake holds what each check changes.
const FAKES = `
  window.fake = Object.assign({ mic: "refused", micMs: 0, clipMs: 30, turnMs: 0, turn: {}, call: { state: "s" }, booksFail: false }, JSON.parse(sessionStorage.fake ?? "{}"));
  window.turns = []; window.tracks = []; window.played = [];
  const realFetch = window.fetch, later = (ms) => new Promise((r) => setTimeout(r, ms));
  window.fetch = async (to, how) => {
    if (to === "/api/books" && fake.booksFail) return new Response("no", { status: 500 });
    if (to === "/api/calls") return Response.json(fake.call);
    if (to === "/api/speech") return new Response(new Blob(["x"]));
    if (to === "/api/turns") {
      turns.push(how.body.get("text"));
      await later(fake.turnMs);
      return Response.json({ state: "s", heard: "words", mode: "tease", again: false, lost: false, over: false, lines: [{ caption: "A reply.", speech: "x" }], ...fake.turn });
    }
    return realFetch(to, how);
  };
  HTMLMediaElement.prototype.play = async function () {
    if (this.src.startsWith("data:")) return;
    played.push(this.src);
    this.timer = setTimeout(() => this.onended?.(), fake.clipMs);
  };
  HTMLMediaElement.prototype.pause = function () { clearTimeout(this.timer); };
  navigator.mediaDevices.getUserMedia = async () => {
    await later(fake.micMs);
    if (fake.mic === "refused") throw new DOMException("no", "NotAllowedError");
    const stream = new AudioContext().createMediaStreamDestination().stream;
    tracks.push(...stream.getTracks());
    return stream;
  };
`;

// A line to Chrome: send(method, params) gives its answer.
async function connect(address) {
  const ws = new WebSocket(address);
  await new Promise((r) => (ws.onopen = r));
  let id = 0;
  const waiting = new Map();
  ws.onmessage = ({ data }) => {
    const { id, result, error } = JSON.parse(data);
    waiting.get(id)?.(error ? { error } : result);
  };
  return (method, params = {}) => new Promise((r) => { waiting.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
}
const browser = await connect((await (await fetch(`http://127.0.0.1:${port}/json/version`)).json()).webSocketDebuggerUrl);

async function openPage({ fake = {}, lang = "en-IN", ringing = "dracula" } = {}) {
  // each check gets a browser profile of its own, so they can run side by side
  const { browserContextId } = await browser("Target.createBrowserContext");
  const { targetId } = await browser("Target.createTarget", { url: "about:blank", browserContextId });
  const send = await connect(`ws://127.0.0.1:${port}/devtools/page/${targetId}`);
  const run = async (expression) => {
    const { result, exceptionDetails } = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true, userGesture: true });
    if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
    return result.value;
  };
  const until = async (expression, what = expression) => {
    for (let i = 0; i < 100; i++) {
      if (await run(expression).catch(() => false)) return;
      await sleep(50);
    }
    throw new Error(`never happened: ${what}`);
  };
  const button = (label) => `[...document.querySelectorAll("button")].find((b) => b.textContent === ${JSON.stringify(label)} && b.offsetParent)`;
  const today = new Date().toLocaleDateString("en-CA");
  const places = { dracula: today, "poos-ki-raat": today, ...(ringing && { [ringing]: "2026-12-01" }) };
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 664, deviceScaleFactor: 1, mobile: true });
  await send("Page.enable");
  await send("Page.addScriptToEvaluateOnNewDocument", { source: `
    if (!sessionStorage.set) {
      sessionStorage.set = 1; sessionStorage.fake = ${JSON.stringify(JSON.stringify(fake))};
      localStorage["missed-call.lang"] = "${lang}"; localStorage["missed-call.places"] = ${JSON.stringify(JSON.stringify(places))};
    }` + FAKES });
  await send("Page.navigate", { url });
  await until("document.readyState === 'complete'");
  return {
    send, run, until,
    press: async (label) => { await until(`Boolean(${button(label)})`, `a button called ${label}`); await sleep(600); await run(`${button(label)}.click()`); },
    view: () => run("[...document.querySelectorAll('.view')].find((v) => !v.hidden)?.id"),
    state: () => run("document.querySelector('#phone').dataset.state"),
    help: () => run("document.querySelector('#help').offsetHeight > 20 ? document.querySelector('#help').innerText : ''"),
    close: () => browser("Target.disposeBrowserContext", { browserContextId }),
  };
}

const same = (got, wanted, what) => { if (got !== wanted) throw new Error(`${what}: got ${JSON.stringify(got)}, wanted ${JSON.stringify(wanted)}`); };
const yes = (got, what) => { if (!got) throw new Error(what); };

const CHECKS = {
  async "a double tap on Answer does not hang up"() {
    const p = await openPage({ fake: { clipMs: 5000 } });
    await p.until("Boolean(document.querySelector('#buttons .yes'))");
    await sleep(600);
    // Hang up is tapped the moment it appears, and once more by a tap made then that a busy phone only gets to later
    await p.run(`new MutationObserver((_, watch) => {
      const hangUp = [...document.querySelectorAll("#buttons button")].find((b) => b.textContent === "Hang up");
      if (!hangUp) return;
      watch.disconnect();
      const late = new MouseEvent("click", { bubbles: true });
      hangUp.click();
      setTimeout(() => { hangUp.dispatchEvent(late); window.tapped = true; }, 800);
    }).observe(document.querySelector("#buttons"), { childList: true })`);
    await p.run("[...document.querySelectorAll('#buttons button')].find((b) => b.textContent === 'Answer').click()");
    await p.until("window.tapped");
    same(await p.view(), "phone", "after a double tap");
    await p.press("Hang up");
    same(await p.view(), "pages", "after hanging up on purpose");
    return p;
  },
  async "if the books do not load, the page says so and offers another try"() {
    const p = await openPage({ fake: { booksFail: true }, ringing: null });
    await p.until("Boolean(document.querySelector('#shelf').offsetParent) && document.querySelector('#shelf').innerText.includes('Try again')", "a Try again button");
    yes((await p.run("document.querySelector('#shelf').innerText")).includes("Missed Call"), "the name of the app is missing");
    return p;
  },
  async "Enter sends what was typed, Shift and Enter does not"() {
    const p = await openPage();
    await p.press("Answer");
    await p.until("!document.querySelector('#typing').hidden", "the typing box");
    await p.run("document.querySelector('#words').value = 'I had exams'; document.querySelector('#words').focus()");
    const enter = { key: "Enter", code: "Enter", windowsVirtualKeyCode: 13 };
    await p.send("Input.dispatchKeyEvent", { type: "keyDown", text: "\r", modifiers: 8, ...enter });
    await p.send("Input.dispatchKeyEvent", { type: "keyUp", ...enter });
    same(await p.run("turns.length"), 0, "sent by Shift and Enter");
    await p.run("document.querySelector('#words').value = 'I had exams'");
    await p.send("Input.dispatchKeyEvent", { type: "keyDown", text: "\r", ...enter });
    await p.until("turns.length === 1", "Enter to send");
    same(await p.run("turns[0]"), "I had exams", "sent");
    return p;
  },
  async "the help number is announced, in the reader's language, and stays while the microphone opens"() {
    const p = await openPage({ lang: "ta-IN", fake: { turn: { mode: "help" } } });
    same(await p.run("document.querySelector('#help').getAttribute('role')"), "alert", "role");
    same(await p.help(), "", "before anything serious");
    await p.press("Answer");
    await p.until("!document.querySelector('#typing').hidden");
    await p.run("document.querySelector('#words').value = 'x'");
    await p.press("Send");
    await p.until("document.querySelector('#help').innerText.includes('14416')", "the number");
    yes(/[\u0b80-\u0bff]/.test(await p.help()), "not in Tamil");
    same(await p.run("document.querySelector('#help [lang]')?.lang"), "ta", "language mark");
    same(await p.run("document.querySelector('#help a').getAttribute('href')"), "tel:14416", "link");
    await p.until("!document.querySelector('#typing').hidden");
    await p.run("fake.mic = 'works'; fake.micMs = 1500");
    await p.press("Use the microphone");
    await p.until("document.querySelector('#phone').dataset.state === 'asking'");
    yes((await p.help()).includes("14416"), "the number went away while the microphone opened");
    return p;
  },
  async "hanging up while the microphone opens leaves the pages open"() {
    const p = await openPage({ fake: { mic: "works", micMs: 1500 } });
    await p.press("Answer");
    await sleep(100);
    await p.press("Hang up");
    await sleep(1400);
    same(await p.view(), "pages", "after hanging up");
    return p;
  },
  async "serious words sent just before hanging up still bring the number"() {
    const p = await openPage({ fake: { turn: { mode: "help" }, turnMs: 1800 } });
    await p.press("Answer");
    await p.until("!document.querySelector('#typing').hidden");
    await p.run("document.querySelector('#words').value = 'x'");
    await p.press("Send");
    await p.press("Hang up");
    await p.until("document.querySelector('#help').innerText.includes('14416') && !document.querySelector('#phone').hidden", "the number after hanging up");
    return p;
  },
  async "when his words are lost twice, no joke, and the number is there"() {
    const p = await openPage({ fake: { turn: { again: true, lost: true, lines: [], mode: "tease" } } });
    await p.press("Answer");
    for (let i = 0; i < 2; i++) {
      await p.until("!document.querySelector('#typing').hidden && document.querySelector('#phone').dataset.state === 'typing'");
      if (i) same(await p.run("document.querySelector('#words').value"), "I had exams", "the lost words");
      await p.run("document.querySelector('#words').value = 'I had exams'");
      await p.press("Send");
    }
    await p.until("document.querySelector('#help').innerText.includes('14416')", "the number");
    same(await p.run("played.filter((u) => !u.includes('opening')).length"), 0, "recorded jokes played");
    return p;
  },
  async "leaving the page switches the microphone off, and coming back listens again"() {
    const p = await openPage({ fake: { mic: "works" } });
    await p.press("Answer");
    await p.until("document.querySelector('#phone').dataset.state === 'listening'");
    const look = (hidden) => p.run(`Object.defineProperty(document, "hidden", { configurable: true, get: () => ${hidden} }); document.dispatchEvent(new Event("visibilitychange"))`);
    await look(true);
    same(await p.run("tracks.map((t) => t.readyState).join()"), "ended", "microphone");
    await look(false);
    await p.until("tracks.length === 2 && tracks[1].readyState === 'live'", "the microphone to come back");
    return p;
  },
  async "the sample call says which language it is in"() {
    const p = await openPage({ lang: "ta-IN", ringing: "poos-ki-raat", fake: { call: { sample: true }, clipMs: 400 } });
    await p.press("Answer");
    await p.until("document.querySelector('#phone').dataset.state === 'sample'");
    yes(/sample call, in (English|Hindi)/.test(await p.run("document.querySelector('#status').textContent")), "no language named");
    return p;
  },
};

let failed = 0;
await Promise.all(Object.entries(CHECKS).map(async ([name, check]) => {
  try {
    await (await check()).close();
    console.log(`ok    ${name}`);
  } catch (error) {
    failed++;
    console.log(`FAIL  ${name}\n      ${error.message.split("\n")[0]}`);
  }
}));
process.exit(failed ? 1 : 0);
