// The minesweeper's page: reads the table, shows it, sends what the human does. It decides nothing about the rules.
import { INK, disc, fit, token } from "./art.js";
import { Field } from "./field.js";
import { $, stream } from "./page.js";
import { chatClock, sidePanel, turnGame } from "./turns.js";

const KINDS = [["human", "Humain", "Joueur"], ["claude", "Claude automatique", "Claude auto"], ["haiku", "Claude Haiku, rapide", "Haiku"], ["guest", "Place à prendre", "Invité"],
  ["chat", "Le chat", "Le chat"], ["careful", "Ordinateur prudent", "Observatoire"], ["random", "Ordinateur au hasard", "Apprenti"]];
let state = null, kept = null;            // kept: this page's own choice, {game, turn, cell}, until it opens

const field = new Field($("#board"), (cell) => {
  if (state.seats.filter((s) => s.kind === "human").length === 1) kept = { game: state.game, turn: state.turn, cell };
  game.send("play", { cell, turn: state.turn });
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

/** The turn just played, on the plate alone: both choices, then what each one opens. */
function reveal(next) {
  state = next;
  kept = null;
  $("#status").textContent = "Les choix sont faits…";
  document.querySelectorAll(".player").forEach((panel, i) => {
    panel.querySelector(".doing").textContent = state.last[i] ? `Ouvre ${state.last[i]}` : "";
    panel.querySelector(".did").textContent = "";
    panel.querySelector(".say").hidden = true;
    panel.classList.toggle("active", Boolean(state.last[i]));
  });
  return field.show({ open: state.open, last: state.last, holes: state.holes, playable: false, kept: null, votes: null, still: false });
}

function words(next, still) {
  state = next;
  document.querySelectorAll(".player").forEach((panel, i) => {
    const seat = state.seats[i];
    sidePanel(panel, seat, seat && (state.over !== null || toChoose(seat)), seat && doing(seat));
    if (!seat) return;
    const line = panel.querySelector(".did");
    line.textContent = did(i);
    line.classList.toggle("hit", state.open[state.last[i]] === -1);
    showLives(panel.querySelector(".lives"), seat.lives, i);
  });
  const human = !stream && state.seats.some((s) => s.kind === "human" && toChoose(s));
  if (kept && (kept.game !== state.game || kept.turn !== state.turn)) kept = null;
  const votes = state.chat && !human && Object.keys(state.chat.votes).length ? state.chat.votes : null;   // a human chooses without them
  field.show({ open: state.open, last: state.last, holes: state.holes, playable: human && !state.error, kept: human ? null : kept?.cell ?? null, votes, still });
  chatClock(state, (chat) => !state.over && chat.lives > 0);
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

const game = turnGame({ root: "/api/mines/", storage: "mind4-mines-seat", kinds: KINDS, reveal, words, ready: () => field.resize() });
