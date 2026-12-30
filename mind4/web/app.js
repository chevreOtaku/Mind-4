// The page: reads the table, shows it, sends what the human does. It decides nothing about the rules.
import { TINT, figure, fit } from "./art.js";
import { Board } from "./board.js";
import { $, GONE, connect, countDown, emblems, seatFields, sender, showHelp, soundButton, stream } from "./page.js";
import * as sky from "./sky.js";

const KINDS = [["human", "Humain", "Joueur"], ["easy", "Ordinateur facile", "Apprenti"], ["normal", "Ordinateur normal", "Astronome"],
  ["hard", "Ordinateur fort", "Observatoire"], ["claude", "Claude automatique", "Claude auto"],
  ["haiku", "Claude Haiku, rapide", "Haiku"], ["guest", "Place à prendre", "Invité"], ["chat", "Le chat", "Le chat"]];
const api = connect("/api/"), send = sender(api, (next) => render(next));
let state = null, constellations = 0;

const board = new Board($("#board"), (column) => send("play", { cell: "ABCDEFG"[column], turn: state.moves.length }));

function stones({ moves, first }) {
  const heights = Array(7).fill(0);
  return moves.map((column, i) => ({ column, row: heights[column]++, side: (first + i) % 2 }));
}

function doing(seat, index) {
  if (!seat.ready) return "Siège libre";
  if (state.turn === null) return state.winner === index ? "A gagné" : "";
  if (state.turn !== index) return seat.kind === "chat" && state.chat.challenger ? "Challenger du chat" : "";
  if (seat.kind === "chat") return state.chat.duel ? "Challenger, à toi : écris une case" : "Le chat vote : écrivez une case";
  return seat.kind === "human" ? "À toi de jouer" : "Réfléchit…";
}

function sentence() {
  if (!state.seats.length) return "";
  if (state.error) return `Partie arrêtée. ${state.error}`;
  const free = state.seats.find((s) => !s.ready);
  if (free) return "Une place est à prendre";
  if (state.draw) return "Ciel voilé : match nul";
  if (state.winner === null && state.chat && state.seats[state.turn].kind === "chat" && !state.chat.duel) {
    return state.chat.challenger ? `${state.chat.challenger} ne répond pas : le chat joue ce coup` : "Au tour du chat";
  }
  if (state.winner === null) return `Au tour de ${state.seats[state.turn].name}`;
  const { name, kind } = state.seats[state.winner];
  if (kind === "chat" && !state.name) return `${name} gagne en ${state.moves.length} coups`;
  if (state.name) return `« ${state.name} », constellation de ${name}`;
  return `${name} gagne en ${state.moves.length} coups` + (["claude", "haiku", "guest"].includes(kind) ? " et cherche un nom à sa constellation" : "");
}

function render(next) {
  if (state && next.revision < state.revision) return;
  const opening = state === null;
  state = next;
  document.querySelectorAll(".player").forEach((panel, i) => {
    const seat = state.seats[i];
    panel.style.visibility = seat ? "" : "hidden";
    if (!seat) return;
    panel.classList.toggle("active", state.turn === i || state.winner === i);
    panel.querySelector("h2").textContent = seat.name;
    panel.querySelector(".doing").textContent = doing(seat, i);
    const say = panel.querySelector(".say");
    say.textContent = seat.say;
    say.hidden = !seat.say;
    volunteers(panel.querySelector(".volunteers"), seat.kind === "chat" ? state.chat.volunteers : []);
  });
  const over = state.winner !== null || state.draw;
  const human = !stream && state.turn !== null && state.seats[state.turn].kind === "human" && state.seats.every((s) => s.ready);
  board.show(stones(state), over ? { figure: state.figure, side: state.winner, instant: opening } : null, human ? state.turn : null);
  showChat(state.chat);
  $("#status").textContent = sentence();
  $("#naming").hidden = !(state.winner !== null && !state.name && state.seats[state.winner].kind === "human");
  $("#rematch").hidden = !over;
  $("#retry").hidden = !state.error;
  if (over) refreshSky();
}

const SHOWN = 6;
function volunteers(list, waiting) {
  list.hidden = !waiting.length;
  list.replaceChildren(...waiting.slice(0, SHOWN).map(({ ticket, name }) => {
    const row = document.createElement("li"), number = document.createElement("b");
    number.textContent = ticket;
    row.append(number, name);
    return row;
  }));
  if (waiting.length > SHOWN) list.append(Object.assign(document.createElement("li"), { textContent: `et ${waiting.length - SHOWN} de plus` }));
}

function showChat(chat) {
  const seat = state.seats.findIndex((s) => s.kind === "chat"), playing = chat && state.turn === seat;
  board.poll(playing && Object.keys(chat.votes).length ? { counts: chat.votes, side: seat } : null);
  countDown(seat, playing ? chat.left : null);
}

/** The game just won is on the board itself: it joins the sky behind when the next one begins. */
async function refreshSky(all = false) {
  const { sky: shapes } = await api("sky");
  const behind = !all && state.winner !== null ? shapes.slice(0, -1) : shapes;
  if (behind.length !== constellations) {
    constellations = behind.length;
    sky.setPast(behind);
  }
  return shapes;
}

async function follow() {
  let game = null;
  for (;;) {
    try {
      const next = await api(state ? `state?since=${state.revision}` : "state");
      if (state && next.revision < state.revision) state = null;   // the server was restarted
      render(next);
      if (next.game !== game && next.winner === null) await refreshSky(true);
      if (game === null && !next.seats.length && !stream) openNew();
      game = next.game;
    } catch (error) {
      $("#status").textContent = GONE;
      await new Promise((done) => setTimeout(done, 2000));
    }
  }
}

// ---- a new game

const seats = [...document.querySelectorAll("#new fieldset")].map((fieldset, i) => seatFields(fieldset, `mind4-seat-${i}`, KINDS, i ? "normal" : "human", showHelp));
function openNew() {
  if (!$("#new").open) $("#new").showModal();
}
$("#open-new").addEventListener("click", openNew);
$("#new").addEventListener("close", () => {
  if ($("#new").returnValue === "start") send("new", { seats: seats.map((read) => read()) });
  $("#new").returnValue = "";
  $("#board").focus();
});
$("#rematch").addEventListener("click", () => send("rematch", {}));
$("#retry").addEventListener("click", () => send("retry", {}));
$("#naming").addEventListener("submit", (event) => {
  event.preventDefault();
  send("name", { name: $("#figure-name").value });
  $("#figure-name").value = "";
});

// ---- the sky, the sound

$("#open-sky").addEventListener("click", async () => {
  const shapes = (await api("sky")).sky.reverse();
  $("#no-sky").hidden = shapes.length > 0;
  $("#figures").replaceChildren(...shapes.map((shape) => {
    const item = document.createElement("li"), title = document.createElement("strong"), by = document.createElement("span");
    title.textContent = shape.name || "Sans nom";
    by.textContent = `${shape.winner}, ${shape.moves} coups, ${new Date(shape.date).toLocaleDateString("fr-FR")}`;
    item.append(document.createElement("canvas"), title, by);
    return item;
  }));
  $("#gallery").showModal();
  document.querySelectorAll("#figures canvas").forEach((canvas, i) => {
    const { ctx, w, h } = fit(canvas), unit = Math.min(w / 7.6, h / 6.6);
    const at = ([c, r]) => [w / 2 + (c - 3) * unit, h / 2 + (2.5 - r) * unit];
    figure(ctx, shapes[i], at, unit * 1.3, TINT[shapes[i].side]);
  });
});
soundButton();
addEventListener("resize", () => { sky.paint(); emblems(); });
document.body.classList.toggle("stream", stream);
sky.twinkle();
sky.paint();
emblems();
document.fonts.load("20px Federo").then(() => board.resize());
follow();
