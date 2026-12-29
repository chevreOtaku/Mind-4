// The minesweeper's page: reads the table, shows it, sends what the human does. It decides nothing about the rules.
import { INK, disc, fit, token } from "./art.js";
import { Field } from "./field.js";
import { $, GONE, connect, countDown, emblems, seatFields, sender, showHelp, soundButton, stream } from "./page.js";
import * as sky from "./sky.js";

const KINDS = [["human", "Humain", "Joueur"], ["claude", "Claude automatique", "Claude auto"], ["guest", "Place à prendre", "Invité"],
  ["chat", "Le chat", "Le chat"], ["careful", "Ordinateur prudent", "Observatoire"], ["random", "Ordinateur au hasard", "Apprenti"]];
const NOBODY = ["", "Personne", ""];
const api = connect("/api/mines/"), send = sender(api, (next) => render(next));
let state = null, latest = null, waiting = [], showing = 0;   // a turn is shown to its end before the next state
let kept = null;                          // kept: this page's own choice, {game, turn, cell}, until it opens

const field = new Field($("#board"), (cell) => {
  if (state.seats.filter((s) => s.kind === "human").length === 1) kept = { game: state.game, turn: state.turn, cell };
  send("play", { cell, turn: state.turn });
});

const missing = () => state.seats.some((s) => !s.ready);
const toChoose = (seat) => !missing() && !state.over && !seat.chose && seat.lives > 0;

function doing(seat) {
  if (!seat.ready) return "Siège libre";
  if (!seat.lives) return "Plus de vie";
  if (state.over) return "";
  if (seat.kind === "chat") return "Le chat vote : écrivez une case";
  if (seat.chose) return "A choisi";
  return missing() ? "" : seat.kind === "human" ? "À toi de choisir" : "Réfléchit…";
}

/** What this player opened last turn, in words. */
function did(index) {
  const cell = state.last[index], value = state.open[cell];
  if (!cell) return "";
  if (value === -1) return `${cell} : trou noir !`;
  return `${cell} : ${value ? `${value} étoile${value > 1 ? "s" : ""}` : "zone libre"}`;
}

function sentence() {
  if (!state.seats.length) return "";
  if (state.error) return `Partie arrêtée. ${state.error}`;
  if (missing()) return "Une place est à prendre";
  if (state.over === "won") return "Le ciel est dégagé : gagné !";
  const swallowed = state.last.map((cell, i) => (cell && state.open[cell] === -1 ? `${state.seats[i].name} en ${cell}` : null)).filter(Boolean);
  if (state.over === "lost") return `Perdu. Trou noir : ${swallowed.join(", ")}`;
  if (swallowed.length) return `Trou noir ! ${swallowed.join(", ")}`;
  return state.hidden > 1 ? `${state.hidden} trous noirs cachés` : `${state.hidden || "Aucun"} trou noir caché`;
}

const sameTurn = (a, b) => a.game === b.game && a.turn === b.turn;

function render(next) {
  if (latest && next.revision < latest.revision) return;
  latest = next;
  next.at = performance.now();
  if (waiting.length && sameTurn(waiting.at(-1), next)) waiting.pop();
  waiting.push(next);
  if (!showing) paint();
}

/** Shows the oldest state not shown yet. A turn just played is first shown on the plate alone: the words come after. */
function paint() {
  const next = waiting.shift(), still = state === null;
  const played = !still && next.game === state.game && next.turn > state.turn;
  state = next;
  if (played) {
    kept = null;
    const long = field.show({ open: state.open, last: state.last, holes: state.holes, playable: false, kept: null, votes: null, still: false });
    countDown(0, null);
    $("#status").textContent = "Les choix sont faits…";
    document.querySelectorAll(".player").forEach((panel, i) => {
      panel.querySelector(".doing").textContent = state.last[i] ? `Ouvre ${state.last[i]}` : "";
      panel.querySelector(".did").textContent = "";
      panel.querySelector(".say").hidden = true;
      panel.classList.toggle("active", Boolean(state.last[i]));
    });
    showing = setTimeout(() => {
      showing = 0;
      if (waiting.length && sameTurn(waiting[0], state)) state = waiting.shift();
      words();
      if (waiting.length) paint();
    }, long);
  } else words(still);
}

function words(still = false) {
  document.querySelectorAll(".player").forEach((panel, i) => {
    const seat = state.seats[i];
    panel.style.visibility = seat ? "" : "hidden";
    if (!seat) return;
    panel.classList.toggle("active", state.over !== null || toChoose(seat));
    panel.querySelector("h2").textContent = seat.name;
    panel.querySelector(".doing").textContent = doing(seat);
    const say = panel.querySelector(".say");
    say.textContent = seat.say;
    say.hidden = !seat.say;
    const line = panel.querySelector(".did");
    line.textContent = did(i);
    line.classList.toggle("hit", state.open[state.last[i]] === -1);
    showLives(panel.querySelector(".lives"), seat.lives, i);
  });
  const human = !stream && state.seats.some((s) => s.kind === "human" && toChoose(s));
  if (kept && (kept.game !== state.game || kept.turn !== state.turn)) kept = null;
  const votes = state.chat && !human && Object.keys(state.chat.votes).length ? state.chat.votes : null;   // a human chooses without them
  field.show({ open: state.open, last: state.last, holes: state.holes, playable: human && !state.error, kept: human ? null : kept?.cell ?? null, votes, still });
  const chat = state.seats.findIndex((s) => s.kind === "chat"), left = state.chat?.left ?? null;
  const running = left !== null && !state.over && state.seats[chat].lives > 0;
  countDown(chat, running ? left - (performance.now() - state.at) / 1000 : null);   // it kept running while a turn was shown
  $("#status").textContent = sentence();
  $("#rematch").hidden = !state.over;
  $("#retry").hidden = !state.error;
}

function showLives(canvas, left, seat) {
  const max = state.lives_max;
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
  seatFields(fieldset, `mind4-mines-seat-${i}`, i ? [NOBODY, ...KINDS] : KINDS, i ? "" : "human", () => {
    fieldset.lastElementChild.classList.toggle("off", !fieldset.querySelector("select").value);   // nobody has no name
    showHelp();
  }));
function openNew() {
  if (!$("#new").open) $("#new").showModal();
}
$("#open-new").addEventListener("click", openNew);
$("#new").addEventListener("close", () => {
  if ($("#new").returnValue === "start") send("new", { seats: seats.map((read) => read()).filter((seat) => seat.kind) });
  $("#new").returnValue = "";
  $("#board").focus();
});
$("#rematch").addEventListener("click", () => send("rematch", {}));
$("#retry").addEventListener("click", () => send("retry", {}));

soundButton();
addEventListener("resize", () => { sky.paint(); emblems(); if (state && !showing) words(true); });
document.body.classList.toggle("stream", stream);
sky.twinkle();
sky.paint();
emblems();
connect("/api/")("sky").then(({ sky: shapes }) => sky.setPast(shapes)).catch(() => {});
document.fonts.load("20px Federo").then(() => field.resize());
follow();
