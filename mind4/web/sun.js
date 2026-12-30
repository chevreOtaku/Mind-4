// Hidden Sun's page: reads the table, shows it, sends the human's word. It never knows the secret before the end.
import { $, GONE, stream } from "./page.js";
import { Solar, heat, placeOf } from "./solar.js";
import { chatClock, sidePanel, turnGame } from "./turns.js";

const KINDS = [["human", "Humain", "Joueur"], ["claude", "Claude automatique", "Claude auto"], ["haiku", "Claude Haiku, rapide", "Haiku"],
  ["guest", "Place à prendre", "Invité"], ["chat", "Le chat", "Le chat"], ["explorer", "Ordinateur", "Observatoire"]];
const BEST = 5;
let state = null, kept = null;            // kept: the word this page proposed, {game, turn, word}, until it is shown

const solar = new Solar($("#board"));
const missing = () => state.seats.some((s) => !s.ready);
const toChoose = (seat) => !missing() && !state.over && !seat.chose;
const lastOnes = () => state.guesses.filter((g) => g.turn === state.turn);

function doing(seat, index) {
  if (!seat.ready) return "Siège libre";
  if (state.over) return lastOnes().some((g) => g.seat === index && g.degrees === 100) ? "A trouvé" : "";
  if (seat.kind === "chat") {
    const count = state.chat.proposals;
    return count ? `${count} mot${count > 1 ? "s" : ""} proposé${count > 1 ? "s" : ""}` : "Écrivez un mot dans le chat";
  }
  if (seat.chose) return "A choisi";
  return missing() ? "" : seat.kind === "human" ? "À toi de proposer" : "Réfléchit…";
}

function sentence() {
  if (!state.seats.length) return "";
  if (state.error) return `Partie arrêtée. ${state.error}`;
  if (missing()) return "Une place est à prendre";
  if (state.over === "won") return `Trouvé en ${state.turn} tour${state.turn > 1 ? "s" : ""} : ${state.secret} !`;
  if (state.over === "lost") return `Perdu. Le mot était : ${state.secret}`;
  return `Tour ${state.turn + 1} sur ${state.turns_max}${state.chosen ? ", mot choisi" : ""}`;
}

const picture = (still) => ({ guesses: state.guesses, turn: state.turn, hint: state.hint, secret: state.secret, over: state.over, still });

/** The words of the turn just played reach the sky one after the other. */
function reveal(next) {
  state = next;
  kept = null;
  $("#status").textContent = "Les mots sont dits…";
  $("#reply").textContent = "";
  $("#saying button").disabled = true;            // type ahead, but choose once the words are read
  document.querySelectorAll(".player").forEach((panel, i) => {
    const word = lastOnes().find((g) => g.seat === i);
    panel.querySelector(".doing").textContent = word ? `« ${word.word} »` : "";
    panel.querySelector(".say").hidden = true;
    panel.classList.toggle("active", Boolean(word));
  });
  return solar.show(picture(false));
}

function words(next, still) {
  state = next;
  if (kept && (kept.game !== state.game || kept.turn !== state.turn)) kept = null;
  document.querySelectorAll(".player").forEach((panel, i) => {
    const seat = state.seats[i];
    sidePanel(panel, seat, seat && (state.over !== null || toChoose(seat)), seat && doing(seat, i));
    showBest(panel.querySelector(".best"), i);
  });
  solar.show(picture(still));
  chatClock(state, () => !state.over);
  const human = !stream && !state.over && state.seats.some((s) => s.kind === "human");
  $("#status").textContent = kept ? `Ton mot : ${kept.word}` : sentence();
  const appears = human && $("#saying").hidden;
  $("#saying").hidden = !human;
  if (appears) $("#word").focus();
  $("#saying button").disabled = !human || Boolean(state.error) || !state.seats.some((s) => s.kind === "human" && toChoose(s));
  $("#rematch").hidden = !state.over;
  $("#retry").hidden = !state.error;
}

function showBest(list, index) {
  const best = state.guesses.filter((g) => g.seat === index).sort((a, b) => b.degrees - a.degrees).slice(0, BEST);
  list.hidden = !best.length;
  list.replaceChildren(...best.map(({ word, degrees, rank, by, turn }) => {
    const row = document.createElement("li"), value = document.createElement("b"), name = document.createElement("span");
    value.textContent = `${degrees}°`;
    value.style.color = heat(degrees);
    name.textContent = word;
    row.append(value, name);
    const more = [rank ? placeOf(rank) + (by ? "" : " plus proche") : "", by].filter(Boolean).join(", ");
    if (more) row.append(Object.assign(document.createElement("small"), { textContent: more }));
    row.classList.toggle("new", turn === state.turn);
    return row;
  }));
}

/** The table's own reasons, told in French. */
function refusal(reason) {
  const said = reason.match(/^(.+) has already been said$/);
  if (said) return `« ${said[1]} » a déjà été dit`;
  return /dictionary/.test(reason) ? "Je ne connais pas ce mot : un seul mot français, nom, verbe ou adjectif" : "Ce n'est pas le moment";
}

$("#saying").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#word"), word = input.value.trim(), now = game.latest();
  if (!word) return;
  try {
    const next = await game.api("play", { cell: word, turn: now.turn });
    if (now.seats.filter((s) => s.kind === "human").length === 1 && next.turn === now.turn) kept = { game: now.game, turn: now.turn, word };
    input.value = "";
    $("#reply").textContent = "";
    game.render(next);
  } catch (error) {
    $("#reply").textContent = error instanceof TypeError ? GONE : refusal(error.message);
    input.select();
  }
});

const game = turnGame({ root: "/api/sun/", storage: "mind4-sun-seat", kinds: KINDS, reveal, words, ready: () => solar.resize() });
