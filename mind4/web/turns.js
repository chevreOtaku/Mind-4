// The games where everybody chooses at once: a turn is shown to its end before the next state, and « Qui joue ? » seats one or two.
import { INK, disc, fit, token } from "./art.js";
import { $, GONE, connect, countDown, emblems, seatFields, sender, showHelp, soundButton, stream } from "./page.js";
import * as sky from "./sky.js";

const NOBODY = ["", "Personne", ""];
const sameTurn = (a, b) => a.game === b.game && a.turn === b.turn;

/** root: "/api/mines/". kinds: the seats. reveal(state) starts showing the turn just played and returns how long it takes, ms;
    words(state, still) shows everything else. Returns what the game sends with, and the newest state known. */
export function turnGame({ root, storage, kinds, reveal, words, ready }) {
  const api = connect(root), send = sender(api, render);
  let state = null, latest = null, waiting = [], showing = 0;

  function render(next) {
    if (latest && next.revision < latest.revision) return;
    latest = next;
    next.at = performance.now();
    if (waiting.length && sameTurn(waiting.at(-1), next)) waiting.pop();
    waiting.push(next);
    if (!showing) paint();
  }

  /** Shows the oldest state not shown yet. A turn just played is first shown on the board alone: the words come after. */
  function paint() {
    const next = waiting.shift(), still = state === null;
    const played = !still && next.game === state.game && next.turn > state.turn;
    state = next;
    if (!played) return words(state, still);
    countDown(0, null);
    showing = setTimeout(() => {
      showing = 0;
      if (waiting.length && sameTurn(waiting[0], state)) state = waiting.shift();
      words(state, false);
      if (waiting.length) paint();
    }, reveal(state));
  }

  /** The server was started again: nothing shown so far counts. */
  function restart() {
    clearTimeout(showing);
    state = latest = null;
    waiting = [];
    showing = 0;
  }

  async function follow() {
    let first = true;
    for (;;) {
      try {
        const next = await api(latest ? `state?since=${latest.revision}` : "state");
        if (latest && next.revision < latest.revision) restart();
        render(next);
        if (first && !next.seats.length && !stream) openNew();
        first = false;
      } catch (error) {
        $("#status").textContent = GONE;
        await new Promise((done) => setTimeout(done, 2000));
      }
    }
  }

  const seats = [...document.querySelectorAll("#new fieldset")].map((fieldset, i) =>
    seatFields(fieldset, `${storage}-${i}`, i ? [NOBODY, ...kinds] : kinds, i ? "" : "human", () => {
      fieldset.lastElementChild.classList.toggle("off", !fieldset.querySelector("select").value);   // nobody has no name
      showHelp();
    }));
  function openNew() {
    if (!$("#new").open) $("#new").showModal();
  }
  $("#open-new").addEventListener("click", openNew);
  $("#new").addEventListener("close", () => {
    if ($("#secret")) $("#secret").value = $("#secret-reply").textContent = "";
    $("#board").focus();
  });
  /** The window stays open while the word chosen is not one the game knows. */
  $("#new form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const secret = $("#secret")?.value.trim();
    try {
      const next = await api("new", { seats: seats.map((read) => read()).filter((seat) => seat.kind), ...(secret && { secret }) });
      $("#new").close();
      render(next);
    } catch (error) {
      const reason = error instanceof TypeError ? GONE : /short/.test(error.message) ? "Ce mot est trop court" : "Je ne connais pas ce mot : un seul mot français, nom, verbe ou adjectif";
      if ($("#secret")) $("#secret-reply").textContent = reason;
      else $("#status").textContent = GONE;
    }
  });
  $("#rematch").addEventListener("click", () => send("rematch", {}));
  $("#retry").addEventListener("click", () => send("retry", {}));

  soundButton();
  addEventListener("resize", () => { sky.paint(); emblems(); if (state && !showing) words(state, true); });
  document.body.classList.toggle("stream", stream);
  sky.twinkle();
  sky.paint();
  emblems();
  connect("/api/")("sky").then(({ sky: shapes }) => sky.setPast(shapes)).catch(() => {});
  document.fonts.load("20px Federo").then(ready);
  follow();
  return { api, send, render, latest: () => latest };
}

/** One player's side: name, what they do, what they say. */
export function sidePanel(panel, seat, active, doing) {
  panel.style.visibility = seat ? "" : "hidden";
  if (!seat) return;
  panel.classList.toggle("active", active);
  panel.querySelector("h2").textContent = seat.name;
  panel.querySelector(".doing").textContent = doing;
  const say = panel.querySelector(".say");
  say.textContent = seat.say;
  say.hidden = !seat.say;
}

/** The chat's clock kept running while a turn was shown. */
export function chatClock(state, playing) {
  const chat = state.seats.findIndex((s) => s.kind === "chat"), left = state.chat?.left ?? null;
  countDown(chat, left !== null && playing(state.seats[chat]) ? left - (performance.now() - state.at) / 1000 : null);
}

export function showLives(canvas, left, max, seat) {
  canvas.style.aspectRatio = `${max} / 1`;
  canvas.setAttribute("aria-label", `Vies : ${left} sur ${max}`);
  const { ctx, h } = fit(canvas);
  for (let i = 0; i < max; i++) {
    const x = (i + 0.5) * h;
    if (i < left) token(ctx, seat, x, h / 2, h * 0.4);
    else {
      disc(ctx, x, h / 2, h * 0.4, INK.plateLight);
      disc(ctx, x, h / 2, h * 0.33, INK.plateDark);
    }
  }
}
