// What the pages of every game share: talking to the table, the seats form, the clock, the emblems.
import { fit, token } from "./art.js";
import * as sound from "./sound.js";

export const $ = (selector) => document.querySelector(selector);
export const stream = new URLSearchParams(location.search).has("stream");
export const GONE = "La table ne répond plus : relance le jeu.";

/** root: "/api/" or "/api/mines/" */
export function connect(root) {
  return async (path, body) => {
    const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    const reply = await fetch(root + path, options);
    const data = await reply.json();
    if (!reply.ok) throw new Error(data.error);
    return data;
  };
}

/** Sends what the human does, one thing at a time; a refusal shows the table as it is. */
export function sender(api, render) {
  let busy = false;
  return async (path, body) => {
    if (busy) return;
    busy = true;
    try {
      render(await api(path, body));
    } catch (error) {
      if (error instanceof TypeError) $("#status").textContent = GONE;
      else render(await api("state"));
    } finally {
      busy = false;
    }
  };
}

/** Fills one side of « Qui joue ? »; returns what reads it. kinds: [[kind, label, usual name]] */
export function seatFields(fieldset, key, kinds, usual, changed) {
  const saved = JSON.parse(localStorage.getItem(key) ?? "null") ?? { kind: usual, name: "" };
  const kind = document.createElement("select"), name = document.createElement("input");
  kind.append(...kinds.map(([value, label]) => new Option(label, value, false, value === saved.kind)));
  name.maxLength = 32;
  name.value = saved.name;
  const suggest = () => {
    name.placeholder = kinds.find(([value]) => value === kind.value)[2];
    changed();
  };
  kind.addEventListener("change", () => { name.value = ""; suggest(); });
  for (const [text, field] of [["Joueur", kind], ["Nom", name]]) {
    const label = document.createElement("label");
    label.append(text, field);
    fieldset.append(label);
  }
  suggest();
  return () => {
    localStorage.setItem(key, JSON.stringify({ kind: kind.value, name: name.value }));
    return { kind: kind.value, name: name.value.trim() || name.placeholder };
  };
}

$("#cancel").addEventListener("click", () => $("#new").close());   // not a submit button: Enter would press it

export function showHelp() {
  const chosen = [...document.querySelectorAll("#new select")].map((s) => s.value);
  $("#guest-help").hidden = !chosen.includes("guest");
  $("#chat-help").hidden = !chosen.includes("chat");
}

/** The chat's clock. The server decides when time is up; the page only counts down. left = null: no clock. */
let ticking = 0;
export function countDown(seat, left) {
  clearInterval(ticking);
  const clocks = document.querySelectorAll(".clock"), clock = clocks[seat];
  clocks.forEach((c) => { c.hidden = true; });
  if (left === null) return;
  const end = performance.now() + left * 1000;
  const tick = () => {
    const seconds = Math.max(0, Math.ceil((end - performance.now()) / 1000));
    clock.textContent = seconds;
    clock.classList.toggle("last", seconds <= 5);
  };
  tick();
  clock.hidden = false;
  ticking = setInterval(tick, 200);
}

export function emblems() {
  document.querySelectorAll(".emblem").forEach((canvas, side) => {
    const { ctx, w } = fit(canvas);
    if (w) token(ctx, side, w / 2, w / 2, w * 0.47);
  });
}

export function soundButton() {
  $("#sound").setAttribute("aria-pressed", sound.enabled);
  $("#sound").addEventListener("click", (event) => event.currentTarget.setAttribute("aria-pressed", sound.toggle()));
}
