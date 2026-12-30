// Eclipse's page, a hangman: reads the table, shows it, sends the human's letter or word. It never knows the secret before the end.
import { Corona } from "./corona.js";
import { $, GONE, stream } from "./page.js";
import { chatClock, showLives, sidePanel, turnGame } from "./turns.js";

const KINDS = [["human", "Humain", "Joueur"], ["claude", "Claude automatique", "Claude auto"], ["haiku", "Claude Haiku, rapide", "Haiku"],
  ["guest", "Place à prendre", "Invité"], ["chat", "Le chat", "Le chat"], ["clever", "Ordinateur fort", "Observatoire"], ["simple", "Ordinateur facile", "Apprenti"]];
const ALPHABET = [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"];
let state = null, kept = null;            // kept: what this page chose, {game, turn, choice}, until it is shown

const corona = new Corona($("#board"));
const missing = () => state.seats.some((s) => !s.ready);
const toChoose = (seat) => !missing() && !state.over && !seat.chose && seat.lives > 0;
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toUpperCase();
const places = (choice) => state.word.filter(({ letter }) => letter && plain(letter) === choice).length;
const found = (index) => state.word.filter(({ by }) => by === index).length;
const many = (count) => `${count} lettre${count > 1 ? "s" : ""}`;

const keys = Object.fromEntries(ALPHABET.map((letter) => {
  const key = document.createElement("button");
  key.type = "button";
  key.addEventListener("click", () => choose(letter));
  $("#keys").append(key);
  return [letter, key];
}));

function doing(seat) {
  if (!seat.ready) return "Siège libre";
  if (!seat.lives) return "Plus de vie";
  if (state.over) return "";
  if (seat.kind === "chat") return "Le chat vote : écrivez une lettre";
  if (seat.chose) return "A choisi";
  return missing() ? "" : seat.kind === "human" ? "À toi de choisir" : "Réfléchit…";
}

/** What this player said last turn, in words, and whether it was right. */
function did(index) {
  const choice = state.last[index];
  if (!choice) return ["", true];
  if (choice.length > 1) return state.over === "won" && plain(choice) === plain(state.secret) ? [`« ${choice} » : c'est ça !`, true] : [`« ${choice} » : non`, false];
  const right = state.letters[choice] !== null;
  return [right ? `${choice} : ${places(choice)} fois` : `${choice} : absente`, right];
}

function sentence() {
  if (!state.seats.length) return "";
  if (state.error) return `Partie arrêtée. ${state.error}`;
  if (missing()) return "Une place est à prendre";
  if (state.over === "lost") return `Éclipse totale. Le mot était : ${state.secret}`;
  if (state.over === "won") return `Trouvé : ${state.secret} !` + (state.seats.length > 1 ? ` ${state.seats.map((s, i) => `${s.name} ${many(found(i))}`).join(", ")}` : "");
  return kept ? `Ton choix : ${kept.choice}` : `Encore ${many(state.word.filter(({ letter }) => !letter).length)}${state.chosen ? ", mot choisi" : ""}`;
}

function picture(still) {
  const all = state.lives_max * state.seats.length, left = state.seats.reduce((sum, { lives }) => sum + lives, 0);
  return { game: state.game, turn: state.turn, word: state.word, last: state.last, right: state.last.map((_, i) => did(i)[1]), dark: all ? 1 - left / all : 0, step: all ? 1 / all : 0, over: state.over, still };
}

/** The letters of the turn just played go one after the other: to the word, or to the moon. */
function reveal(next) {
  state = next;
  kept = null;
  $("#status").textContent = "Les choix sont faits…";
  $("#reply").textContent = "";
  $("#saying button").disabled = true;
  Object.values(keys).forEach((key) => { key.disabled = true; key.querySelector("i")?.remove(); });
  document.querySelectorAll(".player").forEach((panel, i) => {
    panel.querySelector(".doing").textContent = state.last[i] ? `Dit « ${state.last[i]} »` : "";
    panel.querySelector(".did").textContent = "";
    panel.querySelector(".say").hidden = true;
    panel.classList.toggle("active", Boolean(state.last[i]));
  });
  return corona.show(picture(false));
}

function words(next, still) {
  state = next;
  if (kept && (kept.game !== state.game || kept.turn !== state.turn)) kept = null;
  document.querySelectorAll(".player").forEach((panel, i) => {
    const seat = state.seats[i];
    sidePanel(panel, seat, seat && (state.over !== null || toChoose(seat)), seat && doing(seat));
    if (!seat) return;
    const line = panel.querySelector(".did"), [text, right] = did(i);
    line.textContent = text;
    line.classList.toggle("hit", !right);
    showLives(panel.querySelector(".lives"), seat.lives, state.lives_max, i);
  });
  corona.show(picture(still));
  chatClock(state, (chat) => !state.over && chat.lives > 0);
  const playing = !stream && !state.over && state.seats.some((s) => s.kind === "human" && s.lives > 0);
  const human = playing && !state.error && state.seats.some((s) => s.kind === "human" && toChoose(s));
  showKeys(human);
  $("#status").textContent = sentence();
  $("#saying").hidden = !playing;
  $("#saying button").disabled = !human;
  $("#rematch").hidden = !state.over;
  $("#retry").hidden = !state.error;
}

function showKeys(human) {
  const votes = state.chat && !human ? state.chat.votes : {};       // a human chooses without them
  for (const [letter, key] of Object.entries(keys)) {
    const said = letter in state.letters, by = state.letters[letter];
    key.replaceChildren(letter);
    if (votes[letter]) key.append(Object.assign(document.createElement("i"), { textContent: votes[letter] }));
    key.disabled = said || !human;
    key.className = said ? (by === null ? "none" : `by${by}`) : kept?.choice === letter ? "kept" : "";
  }
}

/** The table's own reasons, told in French. */
function refusal(reason) {
  const [, word, why] = reason.match(/^(.+) (has already been said|does not fit the letters shown)$/) ?? [];
  if (why) return `« ${word} » ${why.startsWith("has") ? "a déjà été dit" : "ne va pas avec les lettres affichées"}`;
  return /dictionary/.test(reason) ? "Je ne connais pas ce mot" : "Ce n'est pas le moment";
}

async function choose(choice) {
  const now = game.latest();
  try {
    const next = await game.api("play", { cell: choice, turn: now.turn });
    if (now.seats.filter((s) => s.kind === "human").length === 1 && next.turn === now.turn) kept = { game: now.game, turn: now.turn, choice };
    $("#word").value = "";
    $("#reply").textContent = "";
    game.render(next);
  } catch (error) {
    $("#reply").textContent = error instanceof TypeError ? GONE : refusal(error.message);
  }
}

$("#saying").addEventListener("submit", (event) => {
  event.preventDefault();
  if ($("#word").value.trim()) choose($("#word").value.trim());
});
addEventListener("keydown", (event) => {
  if (event.target.closest("input, select, dialog") || event.ctrlKey || event.altKey || event.metaKey) return;
  const key = keys[plain(event.key)];
  if (key && !key.disabled) choose(plain(event.key));
});

const game = turnGame({ root: "/api/eclipse/", storage: "mind4-eclipse-seat", kinds: KINDS, reveal, words, ready: () => corona.resize() });
