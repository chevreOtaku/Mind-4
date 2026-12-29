// The page: reads the table, shows it, sends what the human does. It decides nothing about the rules.
import { TINT, figure, fit, token } from "./art.js";
import { Board } from "./board.js";
import * as sky from "./sky.js";
import * as sound from "./sound.js";

const $ = (selector) => document.querySelector(selector);
const KINDS = [["human", "Humain", "Joueur"], ["easy", "Ordinateur facile", "Apprenti"], ["normal", "Ordinateur normal", "Astronome"],
  ["hard", "Ordinateur fort", "Observatoire"], ["claude", "Claude automatique", "Claude auto"], ["guest", "Place à prendre", "Invité"], ["chat", "Le chat", "Le chat"]];
const LEVELS = ["easy", "normal", "hard"];
const stream = new URLSearchParams(location.search).has("stream");
let state = null, constellations = 0, busy = false;

async function api(path, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const reply = await fetch(`/api/${path}`, options);
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

async function send(path, body) {
  if (busy) return;
  busy = true;
  try {
    render(await api(path, body));
  } catch (error) {
    if (error instanceof TypeError) $("#status").textContent = "La table ne répond plus : relance le jeu.";
    else render(await api("state"));
  } finally {
    busy = false;
  }
}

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
  return `${name} gagne en ${state.moves.length} coups` + (kind === "claude" || kind === "guest" ? " et cherche un nom à sa constellation" : "");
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

/** The chat's clock and its votes. The server decides when time is up; the page only counts down. */
let ticking = 0;
function showChat(chat) {
  clearInterval(ticking);
  const seat = state.seats.findIndex((s) => s.kind === "chat"), playing = chat && state.turn === seat;
  board.poll(playing && Object.keys(chat.votes).length ? { counts: chat.votes, side: seat } : null);
  document.querySelectorAll(".clock").forEach((clock) => { clock.hidden = true; });
  if (!playing || chat.left === null) return;
  const clock = document.querySelectorAll(".clock")[seat], end = performance.now() + chat.left * 1000;
  const tick = () => {
    const left = Math.max(0, Math.ceil((end - performance.now()) / 1000));
    clock.textContent = left;
    clock.classList.toggle("last", left <= 5);
  };
  tick();
  clock.hidden = false;
  ticking = setInterval(tick, 200);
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
      $("#status").textContent = "La table ne répond plus : relance le jeu.";
      await new Promise((done) => setTimeout(done, 2000));
    }
  }
}

// ---- a new game

function seatFields(fieldset, index) {
  const saved = JSON.parse(localStorage.getItem(`asterism-seat-${index}`) ?? "null") ?? { kind: index ? "normal" : "human", name: "" };
  const kind = document.createElement("select"), name = document.createElement("input");
  kind.append(...KINDS.map(([value, label]) => new Option(label, value, false, value === saved.kind)));
  name.maxLength = 32;
  name.value = saved.name;
  const suggest = () => {
    name.placeholder = KINDS.find(([value]) => value === kind.value)[2];
    const chosen = [...document.querySelectorAll("#new select")].map((s) => s.value);
    $("#guest-help").hidden = !chosen.includes("guest");
    $("#chat-help").hidden = !chosen.includes("chat");
  };
  kind.addEventListener("change", () => { name.value = ""; suggest(); });
  for (const [text, field] of [["Joueur", kind], ["Nom", name]]) {
    const label = document.createElement("label");
    label.append(text, field);
    fieldset.append(label);
  }
  suggest();
  return () => {
    localStorage.setItem(`asterism-seat-${index}`, JSON.stringify({ kind: kind.value, name: name.value }));
    return { kind: kind.value, name: name.value.trim() || name.placeholder };
  };
}

const seats = [...document.querySelectorAll("#new fieldset")].map(seatFields);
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
$("#sound").setAttribute("aria-pressed", sound.enabled);
$("#sound").addEventListener("click", (event) => event.currentTarget.setAttribute("aria-pressed", sound.toggle()));

function emblems() {
  document.querySelectorAll(".emblem").forEach((canvas, side) => {
    const { ctx, w } = fit(canvas);
    token(ctx, side, w / 2, w / 2, w * 0.47);
  });
}
addEventListener("resize", () => { sky.paint(); emblems(); });
document.body.classList.toggle("stream", stream);
sky.twinkle();
sky.paint();
emblems();
document.fonts.load("20px Federo").then(() => board.resize());
follow();
