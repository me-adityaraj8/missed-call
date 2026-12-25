// The call itself, without any page or browser code, so it can be tested.
// show(state, details): speaking, listening, thinking, typing, sample, ended.

const GENTLE = ["kind", "help"];
const MISSES = 2; // silences or bad lines in a row before the caller gives up

export function createCall({ api, recorder, sound, show, wait, listener, lines }) {
  let state, mode = "tease", misses = 0, typing = false, over = false, hearing = false, turn = 0;
  const gentle = () => GENTLE.includes(mode);

  function end() {
    if (over) return;
    over = true;
    recorder.release();
    sound.stopAll();
    show("ended", { mode });
  }

  async function say(line) {
    show("speaking", { mode, caption: line.text });
    await sound.play(line.url);
  }

  async function goodbye() {
    if (!gentle()) await say(lines.bye);
    end();
  }

  async function next(note) {
    if (over) return;
    turn++;
    if (typing) return show("typing", { mode, note });
    const mine = turn;
    const ear = listener();
    hearing = true;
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
      typing = true;
      if (mine === turn && !over) show("typing", { mode, noMicrophone: true });
      return;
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

  async function missed(serverIsDone = false) {
    if (over) return;
    if (serverIsDone || ++misses >= MISSES) return goodbye();
    if (!gentle()) await say(lines.again);
    await next(gentle() ? "I didn't catch that. Take your time." : undefined);
  }

  async function send(said) {
    let answer;
    try {
      answer = await api.turn(state, said);
    } catch {
      return missed();
    }
    if (over) return;
    state = answer.state;
    mode = answer.mode;
    if (answer.again) return missed(answer.over);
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
      if (!clip || !(await sound.play(clip))) if (!over) await wait(700 + pieces[i].caption.length * 55);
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
  };
}
