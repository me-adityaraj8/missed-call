// Remembers when each book was last read, and decides who should phone.
// Days are "YYYY-MM-DD" strings; places is { bookId: day }.

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const MS = 86_400_000;
const at = (day) => Date.parse(`${day}T00:00:00Z`);
const isDay = (v) => typeof v === "string" && DAY.test(v) && !Number.isNaN(at(v));

export const RINGS_AFTER = 3;

export function today(now = new Date()) {
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}

export function daysSince(day, today) {
  return Math.max(0, Math.round((at(today) - at(day)) / MS));
}

export function load(raw, ids, today) {
  let saved = {};
  try {
    saved = JSON.parse(raw) ?? {};
  } catch {}
  return Object.fromEntries(ids.map((id) => [id, isDay(saved[id]) ? saved[id] : today]));
}

export function ringing(places, today) {
  const [id, day] = Object.entries(places).sort((a, b) => at(a[1]) - at(b[1]))[0] ?? [];
  return id && daysSince(day, today) >= RINGS_AFTER ? id : null;
}

export function skipNineDays(places, id, today) {
  return { ...places, [id]: new Date(at(today) - 9 * MS).toISOString().slice(0, 10) };
}
