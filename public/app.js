import { createCall } from "./call.js";
import { HELP, NUMBER } from "./help.js";
import { daysSince, load, ringing, skipNineDays, today } from "./place.js";
import * as recorder from "./recorder.js";
import { createListener } from "./silence.js";
import * as sound from "./sound.js";

const $ = (id) => document.getElementById(id);
const STORE = "missed-call.places";
const LANG = "missed-call.lang";
const NAMES = {
  "en-IN": "English", "hi-IN": "हिन्दी", "bn-IN": "বাংলা", "ta-IN": "தமிழ்", "te-IN": "తెలుగు", "gu-IN": "ગુજરાતી",
  "kn-IN": "ಕನ್ನಡ", "ml-IN": "മലയാളം", "mr-IN": "मराठी", "pa-IN": "ਪੰਜਾਬੀ", "od-IN": "ଓଡ଼ିଆ",
};
const COVERS = {
  dracula: { title: "Dracula", author: "Bram Stoker", stopped: "You left Jonathan Harker in the castle, with every door locked." },
  "poos-ki-raat": { title: "पूस की रात", author: "प्रेमचंद", stopped: "You left Halku in his field at night, too cold to sleep." },
};
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

const get = async (url) => {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(answer.status);
  return answer.json();
};
const [books, captions] = await Promise.all(["/api/books", "/lines/captions.json"].map(get)).catch((error) => {
  $("trouble").innerHTML = `<p>The books did not load. Check your connection.</p><button class="big" type="button">Try again</button>`;
  $("trouble").querySelector("button").onclick = () => location.reload();
  throw error;
});
const byId = Object.fromEntries(books.map((b) => [b.id, b]));

const remember = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
const recall = (key) => { try { return localStorage.getItem(key); } catch { return null; } };

let places = load(recall(STORE), books.map((b) => b.id), today());
const savePlaces = (next) => remember(STORE, JSON.stringify((places = next)));
savePlaces(places);

const languages = Object.keys(NAMES).filter((l) => books.every((b) => captions[b.id]?.[l]));
$("lang").append(...languages.map((l) => new Option(NAMES[l], l)));
$("lang").value = languages.includes(recall(LANG)) ? recall(LANG) : "en-IN";
$("lang").onchange = () => remember(LANG, $("lang").value);

const line = (book, kind) => ({
  url: `/lines/${book.id}/${$("lang").value}/${kind}.mp3`,
  text: captions[book.id][$("lang").value][kind],
});

function showView(id) {
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== id;
  $("shelf").classList.remove("loading");
  scrollTo(0, 0);
}

const ago = (days) => (days === 0 ? "Last read today" : days === 1 ? "Last read yesterday" : `Last read ${days} days ago`);

function showShelf() {
  sound.stopAll();
  current = null;
  $("covers").replaceChildren(...books.map((book) => {
    const { title, author, stopped } = COVERS[book.id];
    const li = document.createElement("li");
    li.dataset.book = book.id;
    li.innerHTML = `
      <div class="cover"><svg aria-hidden="true"><use href="#scene-${book.id}"></use></svg>
        <div class="label"><b></b><span></span></div></div>
      <p class="about"><b></b><span></span></p>
      <button type="button">Skip nine days</button>`;
    li.querySelector(".label b").textContent = title;
    li.querySelector(".label span").textContent = author;
    li.querySelector(".about b").textContent = ago(daysSince(places[book.id], today()));
    li.querySelector(".about span").textContent = stopped;
    li.querySelector("button").setAttribute("aria-label", `Skip nine days without reading ${book.title}`);
    li.querySelector("button").onclick = () => skip(book, li);
    return li;
  }));
  showView("shelf");
}

async function skip(book, li) {
  sound.unlock();
  for (const b of $("covers").querySelectorAll("button")) b.disabled = true;
  if (!calm.matches) {
    for (let day = 1; day <= 9; day++) {
      li.querySelector(".about b").textContent = ago(day);
      await wait(130);
    }
    li.querySelector(".cover").classList.add("ringing");
    sound.ring();
    await wait(900);
  }
  savePlaces(skipNineDays(places, book.id, today()));
  showRinging(book);
}

// Changed only when it comes or goes, so a screen reader says it once.
function showHelp(needed) {
  const box = $("help"), lang = needed ? $("lang").value : "";
  if ((box.dataset.lang ?? "") === lang) return;
  box.dataset.lang = lang;
  if (!needed) return box.replaceChildren();
  const text = document.createElement("p"), link = document.createElement("a");
  text.lang = lang.slice(0, 2).replace("od", "or");
  link.href = `tel:${NUMBER}`;
  link.textContent = NUMBER;
  const [before, after] = HELP[lang].split("{number}");
  text.append(before, link, after);
  box.replaceChildren(text);
}

// Hang up appears where Answer was, so a double tap must not reach it.
const TOO_SOON = 500;
let buttonsSince = 0;
function showButtons(buttons) {
  const box = $("buttons");
  if ([...box.children].map((b) => b.textContent).join() !== buttons.map(([label]) => label).join()) {
    buttonsSince = performance.now();
    box.replaceChildren(...buttons.map(([label, , look]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.className = look ?? "";
      return b;
    }));
  }
  buttons.forEach(([, action], i) => {
    box.children[i].onclick = (tap) => tap.timeStamp - buttonsSince >= TOO_SOON && action(); // when it was made, not when a busy phone got to it
  });
}

// Draws the phone. Everything not mentioned is cleared or hidden.
function showPhone(book, state, { status, caption = "", heard = "", mode, typing, buttons = [], change }) {
  const phone = $("phone");
  const isNew = phone.hidden;
  phone.dataset.book = book.id;
  phone.dataset.state = state;
  // once someone types, the picture stays small so the box and its buttons fit above the fold
  if (typing) phone.classList.add("writing");
  else if (["ringing", "asking", "listening"].includes(state)) phone.classList.remove("writing");
  phone.style.setProperty("--level", 0);
  $("scene-use").setAttribute("href", `#scene-${book.id}`);
  $("status").textContent = status;
  $("caller").textContent = book.caller;
  $("place").textContent = state === "ringing" ? book.place : "";
  $("heard").textContent = heard && `You: ${heard}`;
  if ($("caption").textContent !== caption) $("caption").textContent = caption;
  showHelp(mode === "help" || mode === "unsure");
  $("typing").hidden = !typing;
  $("typing").onsubmit = (e) => { e.preventDefault(); typing?.(); };
  $("switch").hidden = !change;
  if (change) [$("switch").textContent, $("switch").onclick] = change;
  showButtons(buttons);
  if (isNew) showView("phone");
}

function showRinging(book) {
  sound.ring();
  showPhone(book, "ringing", {
    status: "Incoming call",
    buttons: [["Decline", () => voicemail(book), "no"], ["Answer", () => answer(book), "yes"]],
  });
}

const post = async (url, body, how = {}) => {
  const answer = await fetch(url, { method: "POST", body, signal: AbortSignal.timeout(20_000), ...how });
  if (!answer.ok) throw new Error(answer.status);
  return answer;
};
const asJson = (data) => [JSON.stringify(data), { headers: { "Content-Type": "application/json" } }];

const api = (book) => ({
  begin: () => post("/api/calls", ...asJson({ book: book.id, lang: $("lang").value })).then((r) => r.json()),
  turn(state, { audio, text }) {
    const form = new FormData();
    form.append("state", state);
    if (audio) form.append("audio", audio, "clip");
    else form.append("text", text);
    return post("/api/turns", form).then((r) => r.json());
  },
  speech: (speech) => post("/api/speech", ...asJson({ speech })).then((r) => r.blob()).then((b) => URL.createObjectURL(b)),
});

let current; // the call in progress

function answer(book) {
  sound.unlock();
  const name = book.caller.split(" ")[0];
  let last = "";
  const hangUp = ["Hang up", () => call.hangUp(), "no"];
  const screens = {
    speaking: ({ caption, heard }) => ({ status: "On the call", caption: (last = caption), heard, buttons: [hangUp] }),
    asking: () => ({
      status: "Allow the microphone to answer.", caption: last,
      buttons: [hangUp], change: ["Type instead", () => call.typeInstead()],
    }),
    listening: ({ note }) => ({
      status: note ?? "Your turn. Speak now.", caption: last,
      buttons: [hangUp, ["Done talking", () => call.doneTalking(), "yes"]],
      change: ["Type instead", () => call.typeInstead()],
    }),
    thinking: ({ heard }) => ({ status: `${name} is thinking…`, caption: "", heard, buttons: [hangUp] }),
    typing: ({ note, noMicrophone, words }) => {
      if (words) $("words").value = words;
      const send = () => {
        const words = $("words").value.trim();
        if (!words) return $("words").focus();
        $("words").value = "";
        call.sendText(words);
      };
      return {
        status: note ?? (noMicrophone ? "The microphone is off. Type your answer." : "Your turn."), caption: last,
        typing: send, buttons: [hangUp, ["Send", send, "yes"]],
        change: ["Use the microphone", () => call.speakInstead()],
      };
    },
  };
  const show = (state, details) => {
    if (current && current !== call) return; // a late word from a call that is over
    if (state === "sample") return playSample(book);
    if (state === "ended") return afterCall(book, details.mode);
    showPhone(book, state, { mode: details.mode, ...screens[state](details) });
    if (state === "typing") $("words").focus();
  };
  const call = createCall({
    api: api(book),
    recorder: {
      ...recorder,
      async start(onLevel) {
        await recorder.start((level, ms) => {
          $("phone").style.setProperty("--level", Math.min(1, level * 6));
          onLevel(level, ms);
        });
      },
    },
    sound, show, wait,
    listener: () => createListener(),
    lines: Object.fromEntries(["opening", "again", "bye"].map((kind) => [kind, line(book, kind)])),
  });
  current = call;
  call.start();
}

addEventListener("pagehide", () => current?.hangUp());
// another app, another tab or a locked screen: nothing is recorded or spoken until they are back
document.addEventListener("visibilitychange", () => (document.hidden ? current?.pause() : current?.resume()));
$("words").onkeydown = (e) => {
  if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.keyCode === 229) return;
  e.preventDefault();
  $("typing").requestSubmit();
};

function afterCall(book, mode) {
  current = null;
  if (!["kind", "help", "unsure"].includes(mode)) return showPages(book);
  showPhone(book, "quiet", {
    status: "Call ended", caption: mode === "unsure" ? "The line dropped. The book will wait." : "The book will wait.", mode,
    buttons: [["Back to the shelf", showShelf, "yes"], ["Open the pages", () => showPages(book)]],
  });
}

// Shown when there are no live calls to be had: real replies to a scripted reader.
async function playSample(book) {
  let stopped = false;
  const finish = () => { stopped = true; showPages(book); };
  const buttons = [["Skip to the pages", finish, "yes"]];
  const samples = (await get("/sample/sample.json").catch(() => ({})))[book.id];
  if (!samples)
    return showPhone(book, "quiet", { status: "No live calls right now.", caption: "You can still read the pages.", buttons });
  const lang = samples[$("lang").value] ? $("lang").value : Object.keys(samples)[0];
  const status = `No live calls right now. This is a sample call, in ${lang === "hi-IN" ? "Hindi" : "English"}.`;
  let heard = "";
  for (const { who, text, url } of samples[lang]) {
    if (stopped) return;
    if (who === "reader") heard = text;
    showPhone(book, "sample", { status, heard, caption: who === "reader" ? "" : text, buttons });
    if (!(await sound.play(url)) && !stopped) await wait(700 + text.length * 55);
  }
  if (!stopped) finish();
}

async function voicemail(book) {
  sound.unlock();
  const message = line(book, "voicemail");
  const buttons = [
    ["Call back", () => answer(book), "yes"],
    ["Back to the shelf", showShelf],
  ];
  showPhone(book, "speaking", { status: "Left you a voicemail", caption: message.text, buttons });
  await sound.play(message.url);
  if ($("status").textContent === "Left you a voicemail") $("phone").dataset.state = "quiet";
}

function paragraphs(text) {
  return text.split("\n\n").map((p) => {
    const el = document.createElement("p");
    el.textContent = p;
    if (/^\(.{1,5}\)$/.test(p)) el.className = "mark";
    return el;
  });
}

function showPages(book) {
  sound.stopAll();
  const pages = $("pages");
  pages.dataset.book = book.id;
  $("pages-title").textContent = COVERS[book.id].title;
  for (const part of ["before", "after"]) {
    $(part).lang = book.id === "dracula" ? "en" : "hi";
    $(part).replaceChildren(...paragraphs(book[part]));
  }
  $("finished").onclick = () => thanks(book);
  showView("pages");
}
$("to-shelf").onclick = showShelf;

async function thanks(book) {
  sound.unlock();
  savePlaces({ ...places, [book.id]: today() });
  const message = line(book, "thanks");
  showPhone(book, "thanks", {
    status: "A message for you",
    caption: message.text,
    buttons: [["Back to the shelf", showShelf, "yes"]],
  });
  await sound.play(message.url);
}

const caller = ringing(places, today());
caller ? showRinging(byId[caller]) : showShelf();
