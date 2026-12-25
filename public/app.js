import { daysSince, load, ringing, skipNineDays, today } from "./place.js";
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

const [books, captions] = await Promise.all(
  ["/api/books", "/lines/captions.json"].map((u) => fetch(u).then((r) => r.json())),
);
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
  scrollTo(0, 0);
}

const ago = (days) => (days === 0 ? "Last read today" : days === 1 ? "Last read yesterday" : `Last read ${days} days ago`);

function showShelf() {
  sound.stopAll();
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

function showPhone(book, state, { status, caption = "", buttons = [] }) {
  const phone = $("phone");
  phone.dataset.book = book.id;
  phone.dataset.state = state;
  $("scene-use").setAttribute("href", `#scene-${book.id}`);
  $("status").textContent = status;
  $("caller").textContent = book.caller;
  $("place").textContent = state === "ringing" ? book.place : "";
  $("caption").textContent = caption;
  $("buttons").replaceChildren(...buttons.map(([label, action, look]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    b.className = look ?? "";
    b.onclick = action;
    return b;
  }));
  showView("phone");
}

function showRinging(book) {
  sound.ring();
  showPhone(book, "ringing", {
    status: "Incoming call",
    buttons: [["Decline", () => voicemail(book), "no"], ["Answer", () => answer(book), "yes"]],
  });
}

async function answer(book) {
  sound.unlock();
  const opening = line(book, "opening");
  showPhone(book, "speaking", {
    status: "On the call",
    caption: opening.text,
    buttons: [["Hang up", () => sound.stopAll(), "no"]],
  });
  await sound.play(opening.url);
  showPages(book);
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
