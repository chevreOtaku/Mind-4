// The minesweeper's page: reads the table, shows it, sends what the human does. It decides nothing about the rules.
import { INK, disc, fit, star } from "./art.js";
import { Field } from "./field.js";
import { $, GONE, connect, countDown, emblems, seatFields, sender, showHelp, soundButton, stream } from "./page.js";
import * as sky from "./sky.js";

const KINDS = [["human", "Humain", "Joueur"], ["claude", "Claude automatique", "Claude auto"], ["guest", "Place à prendre", "Invité"],
  ["chat", "Le chat", "Le chat"], ["careful", "Ordinateur prudent", "Observatoire"], ["random", "Ordinateur au hasard", "Apprenti"]];
const NOBODY = ["", "Personne", ""];
const api = connect("/api/mines/"), send = sender(api, (next) => render(next));
let state = null, kept = null;            // kept: this page's own choice, {game, turn, cell}, until it opens

const field = new Field($("#board"), (cell) => {
  if (state.seats.filter((s) => s.kind === "human").length === 1) kept = { game: state.game, turn: state.turn, cell };
  send("play", { cell, turn: state.turn });
});

const missing = () => state.seats.some((s) => !s.ready);
const toChoose = (seat) => !missing() && !state.over && !seat.chose;

function doing(seat) {
  if (!seat.ready) return "Siège libre";
  if (state.over) return "";
  if (seat.kind === "chat") return "Le chat vote : écrivez une case";
  if (seat.chose) return "A choisi";
  return missing() ? "" : seat.kind === "human" ? "À toi de choisir" : "Réfléchit…";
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

function render(next) {
  if (state && next.revision < state.revision) return;
  const still = state === null;
  state = next;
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
  });
  const human = !stream && state.seats.some((s) => s.kind === "human" && toChoose(s));
  if (kept && (kept.game !== state.game || kept.turn !== state.turn)) kept = null;
  const votes = state.chat && !human && Object.keys(state.chat.votes).length ? state.chat.votes : null;   // a human chooses without them
  field.show({ open: state.open, last: state.last, holes: state.holes, playable: human && !state.error, kept: human ? null : kept?.cell ?? null, votes, still });
  countDown(state.seats.findIndex((s) => s.kind === "chat"), state.chat && !state.over ? state.chat.left : null);
  showLives();
  $("#status").textContent = sentence();
  $("#rematch").hidden = !state.over;
  $("#retry").hidden = !state.error;
}

function showLives() {
  const box = $("#lives"), max = state.lives_max, left = state.lives;
  box.hidden = !max;
  if (!max) return;
  const canvas = box.querySelector("canvas") ?? document.createElement("canvas");
  canvas.style.aspectRatio = `${max} / 1`;
  box.replaceChildren(max > 1 ? "Vies" : "Vie", canvas);
  box.setAttribute("aria-label", `Vies : ${left} sur ${max}`);
  const { ctx, h } = fit(canvas);
  for (let i = 0; i < max; i++) {
    const x = (i + 0.5) * h;
    if (i < left) star(ctx, x, h / 2, h * 0.12, INK.sun);
    else disc(ctx, x, h / 2, h * 0.1, INK.plateLight);
  }
}

async function follow() {
  let first = true;
  for (;;) {
    try {
      const next = await api(state ? `state?since=${state.revision}` : "state");
      if (state && next.revision < state.revision) state = null;   // the server was restarted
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
addEventListener("resize", () => { sky.paint(); emblems(); if (state) showLives(); });
document.body.classList.toggle("stream", stream);
sky.twinkle();
sky.paint();
emblems();
connect("/api/")("sky").then(({ sky: shapes }) => sky.setPast(shapes)).catch(() => {});
document.fonts.load("20px Federo").then(() => field.resize());
follow();
