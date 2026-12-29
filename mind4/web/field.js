// The minesweeper's plate: tiles over the night. A number is that many stars; a hole swallows. It draws only while something moves.
import { INK, TINT, disc, fit, star } from "./art.js";
import * as sound from "./sound.js";

const SIZE = 9, LETTERS = "ABCDEFGHI", HOLE = -1;
const EDGE = 0.55;                                     // the frame around the tiles, in cells: names live there
const RING = 55, LIFT = 260, PULSE = 600, WAVE = 100;  // ms: between two rings of an area, a tile leaving, a hole, two rings of the end
const COLOR = [null, "#8fd0ff", "#9be7a8", "#ffa08c", "#7fa6ff", "#cfa2ff", "#7ff0ee", "#ff6f96", "#58dcae"];
const PLACES = {                                        // like a die, up to 8
  1: [[0, 0]], 2: [[-1, -1], [1, 1]], 3: [[-1, -1], [0, 0], [1, 1]], 4: [[-1, -1], [1, -1], [-1, 1], [1, 1]],
  5: [[-1, -1], [1, -1], [0, 0], [-1, 1], [1, 1]], 6: [[-1, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [1, 1]],
  7: [[-1, -1], [1, -1], [-1, 0], [0, 0], [1, 0], [-1, 1], [1, 1]],
  8: [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]],
};
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const within = (value) => Math.min(1, Math.max(0, value));
const placeOf = (name) => [LETTERS.indexOf(name[0]), Number(name[1]) - 1];
const nameOf = (c, r) => LETTERS[c] + (r + 1);
const distance = (a, b) => Math.max(Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]));

export class Field {
  constructor(canvas, onPick) {
    Object.assign(this, { canvas, onPick, open: {}, since: {}, last: [], holes: [], ended: null, playable: false, hover: null, kept: null, votes: null, frame: 0 });
    canvas.addEventListener("pointermove", (e) => this.point(this.cellAt(e)));
    canvas.addEventListener("pointerleave", () => this.point(null));
    canvas.addEventListener("click", (e) => this.pick(this.cellAt(e)));
    canvas.addEventListener("keydown", (e) => this.key(e));
    new ResizeObserver(() => this.resize()).observe(canvas);
  }

  /** open: {D3: 2}; last: the cells just chosen, one per seat (or null); holes: every hole once it is over;
      kept: the cell this page chose, still closed; votes: {D3: 4} or null; still: show it with no movement */
  show({ open, last, holes, playable, kept, votes, still }) {
    const now = performance.now(), quiet = still || calm.matches;
    const fresh = Object.keys(open).filter((name) => !(name in this.open));
    const chosen = last.filter(Boolean).map(placeOf);
    if (Object.keys(this.open).some((name) => !(name in open))) this.since = {};
    let latest = now;
    const rings = new Set();
    for (const name of fresh) {
      const far = chosen.length ? Math.min(...chosen.map((cell) => distance(cell, placeOf(name)))) : 0;
      this.since[name] = quiet ? -1e6 : now + far * RING;
      latest = Math.max(latest, this.since[name]);
      rings.add(Math.min(far, 5));
    }
    if (fresh.length && !quiet) {
      rings.forEach((far) => sound.open(far));
      if (fresh.some((name) => open[name] === HOLE)) sound.swallow();
    }
    if (!holes.length) this.ended = null;
    else this.ended ??= { start: quiet ? -1e6 : latest + LIFT, from: chosen.find((c) => open[nameOf(...c)] === HOLE) ?? chosen[0] };
    Object.assign(this, { open, last, holes, playable, kept, votes });
    this.canvas.classList.toggle("playable", playable);
    this.wake();
  }

  // ---- input

  cellAt(event) {
    const box = this.canvas.getBoundingClientRect();
    const c = Math.floor((event.clientX - box.left - this.x) / this.cell), r = SIZE - 1 - Math.floor((event.clientY - box.top - this.y) / this.cell);
    return c >= 0 && c < SIZE && r >= 0 && r < SIZE ? nameOf(c, r) : null;
  }

  point(name) {
    if (name === this.hover) return;
    this.hover = name;
    this.wake();
  }

  pick(name) {
    if (this.playable && name && !(name in this.open)) this.onPick(name);
  }

  key(event) {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[event.key];
    if (step) {
      const [c, r] = this.hover ? placeOf(this.hover).map((v, i) => (v + step[i] + SIZE) % SIZE) : [4, 4];
      this.point(nameOf(c, r));
    } else if (event.key === "Enter" || event.key === " ") this.pick(this.hover);
    else return;
    event.preventDefault();
  }

  // ---- drawing

  resize() {
    const { ctx, w, h } = fit(this.canvas);
    if (!w || !h) return;
    this.cell = Math.min(w, h * 0.98) / (SIZE + EDGE * 2 + 0.1);
    Object.assign(this, { ctx, w, h, x: (w - this.cell * SIZE) / 2, y: (h - this.cell * SIZE) / 2 });
    this.wake();
  }

  corner(c, r) {
    return [this.x + c * this.cell, this.y + (SIZE - 1 - r) * this.cell];
  }

  wake() {
    this.frame ||= requestAnimationFrame((now) => {
      this.frame = 0;
      if (this.ctx && this.draw(now)) this.wake();
    });
  }

  /** One image; true while something still moves. */
  draw(now) {
    const { ctx, cell: u } = this;
    ctx.clearRect(0, 0, this.w, this.h);
    this.drawFrame(ctx, u);
    let moving = false;
    const raised = [];
    for (let r = 0; r < SIZE; r++) for (let c = 0; c < SIZE; c++) {
      const name = nameOf(c, r), [x, y] = this.corner(c, r);
      const gone = name in this.open ? within((now - this.since[name]) / LIFT) : 0;
      if (gone > 0) this.drawInside(ctx, this.open[name], x + u / 2, y + u / 2, u, gone, raised);
      if (gone < 1) this.drawTile(ctx, name, x, y, u, 1 - gone);
      moving ||= name in this.open && gone < 1;
    }
    moving = this.drawEnd(ctx, now, u, raised) || moving;
    raised.forEach(([x, y, size]) => this.drawHole(ctx, x, y, u * 0.34 * size));
    if (!moving) this.drawLast(ctx, u);
    this.drawVotes(ctx, u);
    this.drawAim(ctx, u);
    return moving;
  }

  drawFrame(ctx, u) {
    const side = u * SIZE, e = u * EDGE, frame = new Path2D();
    frame.roundRect(this.x - e, this.y - e, side + 2 * e, side + 2 * e, u * 0.3);
    frame.rect(this.x, this.y, side, side);
    ctx.fillStyle = "rgb(7 24 42 / .88)";
    ctx.fillRect(this.x, this.y, side, side);
    ctx.beginPath();                                    // each cell keeps its box: two neighbours' stars never mix
    for (let i = 1; i < SIZE; i++) {
      ctx.moveTo(this.x + i * u, this.y);
      ctx.lineTo(this.x + i * u, this.y + side);
      ctx.moveTo(this.x, this.y + i * u);
      ctx.lineTo(this.x + side, this.y + i * u);
    }
    ctx.lineWidth = Math.max(1, u * 0.015);
    ctx.strokeStyle = "rgb(127 176 203 / .3)";
    ctx.stroke();
    ctx.fillStyle = INK.plateDark;
    ctx.fill(frame, "evenodd");
    ctx.lineWidth = Math.max(1, u * 0.02);
    ctx.strokeStyle = INK.line;
    ctx.stroke(frame);
    ctx.fillStyle = "#c6dde8";
    this.write(ctx, u * 0.32);
    for (let i = 0; i < SIZE; i++) {
      const [x, y] = this.corner(i, i);
      for (const edge of [this.y - e / 2, this.y + side + e / 2]) ctx.fillText(LETTERS[i], x + u / 2, edge);
      for (const edge of [this.x - e / 2, this.x + side + e / 2]) ctx.fillText(i + 1, edge, y + u / 2);
    }
  }

  write(ctx, size) {
    ctx.font = `${size}px Federo, serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
  }

  drawTile(ctx, name, x, y, u, part) {
    const lit = this.playable && name === this.hover, half = u * 0.47 * (0.55 + 0.45 * part);
    ctx.globalAlpha = part;
    ctx.beginPath();
    ctx.roundRect(x + u / 2 - half, y + u / 2 - half, half * 2, half * 2, u * 0.12);
    ctx.fillStyle = lit ? "#4b93c0" : INK.plateLight;
    ctx.fill();
    ctx.lineWidth = Math.max(1, u * 0.025);
    ctx.strokeStyle = lit ? "#ffffff" : INK.line;
    ctx.stroke();
    ctx.globalAlpha = 1;
  }

  drawInside(ctx, value, x, y, u, part, raised) {
    if (value === HOLE) return raised.push([x, y, part]);
    ctx.globalAlpha = part;
    const apart = u * 0.2, size = u * 0.062;
    for (const [dx, dy] of PLACES[value] ?? []) {
      star(ctx, x + dx * apart, y + dy * apart, size, COLOR[value]);
      disc(ctx, x + dx * apart, y + dy * apart, size * 1.15, COLOR[value]);
    }
    ctx.globalAlpha = 1;
  }

  /** A black hole: light bent around nothing. */
  drawHole(ctx, x, y, r) {
    if (r <= 0) return;
    const glow = ctx.createRadialGradient(x, y, r * 0.5, x, y, r * 1.35);
    glow.addColorStop(0, "#fff1d6");
    glow.addColorStop(0.3, INK.sun);
    glow.addColorStop(0.62, "#a83212aa");
    glow.addColorStop(1, "#a8321200");
    disc(ctx, x, y, r * 1.35, glow);
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(-0.35);
    ctx.beginPath();
    ctx.ellipse(0, 0, r * 1.3, r * 0.3, 0, 0, Math.PI * 2);
    ctx.lineWidth = r * 0.12;
    ctx.strokeStyle = "#ffd08a";
    ctx.stroke();
    ctx.restore();
    disc(ctx, x, y, r * 0.62, "#02060b");
  }

  /** The end: every hole shows itself, ring after ring from the one that was hit. */
  drawEnd(ctx, now, u, raised) {
    if (!this.ended) return false;
    let moving = false;
    raised.length = 0;
    for (const name of this.holes) {
      const cell = placeOf(name), age = (now - this.ended.start - distance(cell, this.ended.from) * WAVE) / PULSE;
      const shown = name in this.open ? 1 : within(age * 3);
      if (age < 1) moving = true;
      if (shown <= 0) continue;
      const beat = age > 0 && age < 1 ? 1 + (age < 0.7 ? age / 0.7 : (1 - age) / 0.3) * 0.9 : 1;
      const [x, y] = this.corner(...cell);
      raised.push([x + u / 2, y + u / 2, shown * beat]);
    }
    return moving;
  }

  /** Who opened what, last turn: one ring in each player's colour. */
  drawLast(ctx, u) {
    this.last.forEach((name, seat) => {
      if (!name) return;
      const [x, y] = this.corner(...placeOf(name)), inset = u * (seat && this.last[0] === name ? 0.13 : 0.05);
      ctx.beginPath();
      ctx.roundRect(x + inset, y + inset, u - 2 * inset, u - 2 * inset, u * 0.12);
      ctx.lineWidth = u * 0.055;
      ctx.strokeStyle = TINT[seat];
      ctx.stroke();
    });
  }

  drawVotes(ctx, u) {
    if (!this.votes) return;
    const most = Math.max(...Object.values(this.votes)), leader = Object.keys(this.votes).find((name) => this.votes[name] === most);
    this.write(ctx, u * 0.42);
    for (const [name, count] of Object.entries(this.votes)) {
      const [x, y] = this.corner(...placeOf(name));
      disc(ctx, x + u / 2, y + u / 2, u * 0.33, name === leader ? INK.moon : INK.plateDark);
      ctx.fillStyle = name === leader ? "#12263a" : INK.moon;
      ctx.fillText(count, x + u / 2, y + u / 2 + u * 0.02);
    }
  }

  drawAim(ctx, u) {
    const name = this.kept ?? (this.playable && !(this.hover in this.open) ? this.hover : null);
    if (!name || this.votes?.[name]) return;
    const [x, y] = this.corner(...placeOf(name));
    this.write(ctx, u * 0.36);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(name, x + u / 2, y + u / 2 + u * 0.02);
    if (!this.kept) return;
    ctx.beginPath();
    ctx.roundRect(x + u * 0.05, y + u * 0.05, u * 0.9, u * 0.9, u * 0.12);
    ctx.lineWidth = u * 0.06;
    ctx.strokeStyle = INK.sun;
    ctx.stroke();
  }
}
