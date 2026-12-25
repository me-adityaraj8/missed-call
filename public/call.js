// The call itself, without any page or browser code, so it can be tested.
// show(state, details): speaking, asking (for the microphone), listening, thinking, typing, sample, ended.
// mode, as shown: tease, kind, help, bye, or unsure when the last words were lost and may have been serious.

const GENTLE = ["kind", "help"];
const MICROPHONE_IS_SLOW = 700; // ms, after which the browser is probably asking for permission
const MISSES = 2; // silences or bad lines in a row before the caller gives up

export function createCall({ api, recorder, sound, show, wait, listener, lines }) {
  let state, mode = "tease", misses = 0, typing = false, over = false, hearing = false, turn = 0;
  let lost = false; // he said something and we never found out how serious it was
  let away, breaks = 0; // the reader has left the page
  const gentle = () => GENTLE.includes(mode);

  function end() {
    if (over) return;
    over = true;
    recorder.release();
    sound.stopAll();
    away?.back();
    show("ended", { mode: lost && !gentle() ? "unsure" : mode });
  }

  function pause() {
    if (over || away) return;
    away = {};
    away.until = new Promise((r) => (away.back = r));
    breaks++;
    away.wasHearing = hearing;
    stopHearing();
    recorder.release();
    sound.stopAll();
  }

  function resume() {
    if (over || !away) return;
    const { back, wasHearing } = away;
    away = undefined;
    back();
    if (wasHearing) next();
  }

  // A line cut off because the reader left the page starts again when they are back.
  async function play(url) {
    for (;;) {
      if (away) await away.until;
      if (over) return false;
      const before = breaks;
      if (await sound.play(url)) return true;
      if (over || breaks === before) return false;
    }
  }

  async function say(line) {
    show("speaking", { mode, caption: line.text });
    await play(line.url);
  }

  async function goodbye() {
    if (!gentle()) await say(lines.bye);
    end();
  }

  async function next(note, words) {
    if (away) await away.until;
    if (over) return;
    turn++;
    if (typing) return show("typing", { mode, note, words });
    const mine = turn;
    const ear = listener();
    hearing = true;
    let opening = true;
    wait(MICROPHONE_IS_SLOW).then(() => opening && mine === turn && !over && show("asking", { mode }));
    try {
      await recorder.start((level, ms) => {
        const answer = mine === turn && !over && ear.feed(level, ms);
        if (answer === "done") finishTalking();
        if (answer === "nothing") {
          stopHearing();
          recorder.release();
          missed();
        }
      });
    } catch {
      if (mine !== turn || over) return;
      recorder.release();
      hearing = false;
      typing = true;
      return show("typing", { mode, noMicrophone: true });
    } finally {
      opening = false;
    }
    if (over || mine !== turn) return recorder.release();
    show("listening", { mode, note });
  }

  function stopHearing() {
    hearing = false;
    turn++; // whatever the microphone still says is ignored
  }

  async function finishTalking() {
    if (over || !hearing) return;
    stopHearing();
    show("thinking", { mode });
    const audio = await recorder.stop();
    if (!over) await send({ audio });
  }

  async function missed({ serverIsDone = false, words } = {}) {
    if (over) return;
    if (serverIsDone || ++misses >= MISSES) return lost ? end() : goodbye();
    if (gentle()) return next("I didn't catch that. Take your time.", words);
    if (lost) return next(words ? "The line dropped. Please send that again." : "The line dropped. Please say that again.", words);
    await say(lines.again);
    await next();
  }

  async function send(said) {
    let answer;
    try {
      answer = await api.turn(state, said);
    } catch {
      lost = true;
      return missed({ words: said.text });
    }
    if (over) {
      // they hung up before he could answer, but the number must still reach them
      if (GENTLE.includes(answer.mode)) show("ended", { mode: answer.mode });
      return;
    }
    state = answer.state;
    mode = answer.mode;
    lost = Boolean(answer.lost);
    if (answer.again) return missed({ serverIsDone: answer.over, words: said.text });
    if (!answer.lines.length) return goodbye();
    misses = 0;
    await reply(answer.lines, answer.heard);
    if (answer.over) end();
    else await next();
  }

  async function reply(pieces, heard) {
    const fetchClip = (piece) => api.speech(piece.speech).catch(() => null);
    let caption = "", coming = fetchClip(pieces[0]);
    for (let i = 0; i < pieces.length; i++) {
      const clip = await coming;
      if (over) return;
      coming = pieces[i + 1] && fetchClip(pieces[i + 1]);
      caption = `${caption} ${pieces[i].caption}`.trim();
      show("speaking", { mode, caption, heard });
      // no sound? leave the words up long enough to read
      if (!clip || !(await play(clip))) if (!over) await wait(700 + pieces[i].caption.length * 55);
      if (over) return;
    }
  }

  return {
    async start() {
      const beginning = api.begin().catch(() => null);
      await say(lines.opening);
      const answer = await beginning;
      if (over) return;
      if (!answer) return goodbye();
      if (answer.sample) return show("sample", {});
      state = answer.state;
      await next();
    },
    doneTalking: finishTalking,
    typeInstead() {
      typing = true;
      stopHearing();
      recorder.release();
      next();
    },
    speakInstead() {
      typing = false;
      next();
    },
    sendText(text) {
      if (over) return;
      stopHearing();
      show("thinking", { mode, heard: text });
      return send({ text });
    },
    hangUp: end,
    pause,
    resume,
  };
}
