import { test } from "node:test";
import assert from "node:assert/strict";
import { daysSince, load, ringing, skipNineDays } from "../public/place.js";

test("rings after three days, longest-neglected book first", () => {
  assert.equal(ringing({ dracula: "2026-12-24" }, "2026-12-26"), null);
  assert.equal(ringing({ dracula: "2026-12-23" }, "2026-12-26"), "dracula");
  assert.equal(ringing({ dracula: "2026-12-20", "poos-ki-raat": "2026-12-10" }, "2026-12-26"), "poos-ki-raat");
});

test("first visit or damaged storage bookmarks both books today", () => {
  for (const raw of [null, "{broken", '{"dracula":5}', '{"dracula":"soon"}', "null", '"text"'])
    assert.deepEqual(load(raw, ["dracula"], "2026-12-26"), { dracula: "2026-12-26" });
});

test("a saved day is kept, and a new book is bookmarked today", () => {
  assert.deepEqual(load('{"dracula":"2026-12-20"}', ["dracula", "poos-ki-raat"], "2026-12-26"), {
    dracula: "2026-12-20",
    "poos-ki-raat": "2026-12-26",
  });
});

test("a day in the future counts as today", () => {
  assert.equal(daysSince("2026-12-30", "2026-12-26"), 0);
});

test("counts across a year end", () => {
  assert.equal(daysSince("2026-12-30", "2027-01-02"), 3);
});

test("skipping nine days makes that book ring", () => {
  const p = skipNineDays({ dracula: "2026-12-26", "poos-ki-raat": "2026-12-26" }, "dracula", "2026-12-26");
  assert.equal(daysSince(p.dracula, "2026-12-26"), 9);
  assert.equal(p["poos-ki-raat"], "2026-12-26");
  assert.equal(ringing(p, "2026-12-26"), "dracula");
});
