// A hidden sun and the words around it, like planets: the closer in meaning, the nearer and the hotter. It draws only while something moves.
import { INK, TINT, disc, fit } from "./art.js";
import * as sound from "./sound.js";

const FLY = 1500, REST = 900, BURST = 1600;            // ms: a word crossing the sky, then time to read it, then the sun that lights up
const RINGS = [75, 50, 25, 0], COLDEST = -50, NEAREST = 0.3;
const SCALE = [[-50, [92, 141, 235]], [-10, [150, 200, 240]], [10, [236, 240, 214]], [35, [255, 205, 96]], [60, [255, 132, 56]], [100, [255, 66, 52]]];
const NAMED = 5;                                       // how many of the hottest keep their name
const TRIES = 28;
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const within = (value) => Math.min(1, Math.max(0, value));
const ease = (t) => 1 - (1 - t) ** 3;

/** The colour of a temperature: ice, then white, then embers. */
export function heat(degrees) {
  const i = Math.max(1, SCALE.findIndex(([at]) => at >= degrees)), [a, from] = SCALE[i - 1], [b, to] = SCALE[i], t = (degrees - a) / (b - a);
  return `rgb(${from.map((v, k) => Math.round(v + (to[k] - v) * t)).join(" ")})`;
}

/** « 12e » among the closest words; nothing for a far one, nor for the secret. */
export const placeOf = (rank) => (rank ? `${rank}${rank === 1 ? "er" : "e"}` : "");

const reach = (degrees) => NEAREST + (1 - NEAREST) * (100 - degrees) / (100 - COLDEST);

const WRITTEN = RINGS.map((degrees) => ({ x: 0, y: -reach(degrees) }));   // where the rings tell their degrees
/** Where each word stands, in parts of the ellipse: on its own ring, as far as it can be from what is already there. */
function place(guesses, known) {
  guesses.slice(known.length).forEach(({ degrees }, k) => {
    const far = reach(degrees), first = (known.length + 1) * 2.399963;
    let best = null, room = -1;
    for (let i = 0; i < TRIES; i++) {
      const angle = first + (i * Math.PI * 2) / TRIES, x = Math.cos(angle) * far, y = Math.sin(angle) * far;
      const free = Math.min(9, ...[...known, ...WRITTEN].map((p) => Math.hypot((p.x - x) * 1.5, (p.y - y) * 1.6)));
      if (free > room + 1e-9) [best, room] = [{ x, y }, free];
    }
    known.push(best);
  });
  return known;
}

export class Solar {
  constructor(canvas) {
    Object.assign(this, { canvas, guesses: [], spots: [], since: [], turn: 0, hint: "", secret: null, over: null, burst: null, frame: 0 });
    new ResizeObserver(() => this.resize()).observe(canvas);
  }

  /** Returns how long it takes to show, ms: the words of a turn arrive one after the other. */
  show({ guesses, turn, hint, secret, over, still }) {
    const now = performance.now(), quiet = still || calm.matches;
    const again = guesses.length < this.guesses.length || (guesses.length && this.guesses.length && guesses[0].word !== this.guesses[0].word);
    if (again) Object.assign(this, { spots: [], since: [] });
    let clock = now;
    guesses.slice(this.since.length).forEach(({ degrees }) => {
      this.since.push(quiet ? -1e6 : clock);
      if (quiet) return;
      sound.warmth(degrees, (clock + FLY - now) / 1000);
      clock += FLY + REST;
    });
    if (!over) this.burst = null;
    else if (this.burst === null) {
      this.burst = quiet ? -1e6 : clock - (guesses.at(-1).degrees === 100 ? REST : 0);
      if (!quiet) {
        (over === "won" ? sound.victory : sound.swallow)((this.burst - now) / 1000);
        clock = this.burst + BURST;
      }
    }
    place(guesses, this.spots);
    Object.assign(this, { guesses, turn, hint, secret, over });
    this.wake();
    return clock - now;
  }

  resize() {
    const { ctx, w, h } = fit(this.canvas);
    if (!w || !h) return;
    const unit = Math.min(h, w * 0.8);
    Object.assign(this, { ctx, w, h, unit, cx: w / 2, cy: h / 2, rx: w * 0.44, ry: Math.min(h * 0.44, w * 0.7) });
    this.wake();
  }

  wake() {
    this.frame ||= requestAnimationFrame((now) => {
      this.frame = 0;
      if (this.ctx && this.draw(now)) this.wake();
    });
  }

  at({ x, y }) {
    return [this.cx + x * this.rx, this.cy + y * this.ry];
  }

  write(size) {
    this.ctx.font = `${size}px Federo, serif`;
    this.ctx.textAlign = "center";
    this.ctx.textBaseline = "middle";
  }

  /** One image; true while something still moves. */
  draw(now) {
    const { ctx } = this;
    ctx.clearRect(0, 0, this.w, this.h);
    this.drawRings();
    const lit = this.over && now >= this.burst ? within((now - this.burst) / BURST) : 0;
    this.drawSun(lit, now);
    const bodies = this.guesses.map((guess, i) => this.body(guess, i, now)).filter(Boolean);
    bodies.forEach((b) => this.drawPlanet(b));
    this.drawNames(bodies);
    this.drawSecret(lit);
    return bodies.some((b) => b.part < 1) || bodies.length < this.guesses.length || (this.over && lit < 1);
  }

  /** A word at this instant: it comes from its player's side. */
  body(guess, i, now) {
    const part = within((now - this.since[i]) / FLY);
    if (now < this.since[i]) return null;
    const [x, y] = this.at(this.spots[i]), t = ease(part), last = guess.turn === this.turn;
    const found = guess.degrees === 100, from = guess.seat ? this.w * 1.05 : -this.w * 0.05;
    return { guess, part, last, found, x: from + ((found ? this.cx : x) - from) * t, y: this.h * 0.5 + ((found ? this.cy : y) - this.h * 0.5) * t - Math.sin(part * Math.PI) * this.h * 0.12,
      r: this.unit * (0.013 + 0.012 * within((guess.degrees + 50) / 150)) * (last ? 1.25 : 1) };
  }

  drawRings() {
    const { ctx } = this;
    this.write(this.unit * 0.026);
    for (const degrees of RINGS) {
      const far = reach(degrees);
      ctx.beginPath();
      ctx.ellipse(this.cx, this.cy, far * this.rx, far * this.ry, 0, 0, Math.PI * 2);
      ctx.lineWidth = Math.max(1, this.unit * 0.002);
      ctx.strokeStyle = heat(degrees);
      ctx.globalAlpha = 0.4;
      ctx.stroke();
      ctx.globalAlpha = 1;
      ctx.fillStyle = heat(degrees);
      ctx.fillText(`${degrees}°`, this.cx, this.cy - far * this.ry - this.unit * 0.017);
    }
  }

  /** Asleep it is only a halo around a dark disc; found, it lights up. */
  drawSun(lit, now) {
    const { ctx, cx, cy } = this, beat = lit > 0 && lit < 1 ? Math.sin(lit * Math.PI) : 0, won = this.over === "won";
    const r = this.unit * (0.092 + 0.03 * beat), halo = r * (1.55 + (won ? lit * 0.9 + beat : 0));
    const glow = ctx.createRadialGradient(cx, cy, r * 0.7, cx, cy, halo);
    glow.addColorStop(0, won && lit ? "#fff1d6" : INK.sun);
    glow.addColorStop(0.35, "#ff9e3d88");
    glow.addColorStop(1, "#ff9e3d00");
    disc(ctx, cx, cy, halo, glow);
    disc(ctx, cx, cy, r, won && lit ? INK.sun : "#0b1c2c");
  }

  /** « ? », the letters given, then the word. */
  drawSecret(lit) {
    const { ctx, unit } = this, text = lit > 0 && this.secret ? this.secret : this.hint || "?";
    this.write(unit * (text === "?" ? 0.12 : 0.055));
    const wide = ctx.measureText(text).width, x = this.cx, y = this.cy + unit * 0.005;
    if (wide > unit * 0.16) this.pill(x, y, wide + unit * 0.04, unit * 0.075, "rgb(7 24 42 / .92)", INK.sun);
    ctx.fillStyle = this.over === "won" && lit && wide <= unit * 0.16 ? "#2b1600" : "#ffd9a8";
    ctx.fillText(text, x, y);
  }

  drawPlanet({ guess, x, y, r, last, found, part }) {
    const { ctx } = this;
    if (found && part === 1) return;
    if (last) disc(ctx, x, y, r * 1.9, "rgb(255 255 255 / .16)");
    disc(ctx, x, y, r * 1.35, TINT[guess.seat]);
    disc(ctx, x, y, r * 1.12, "#0b1c2c");
    disc(ctx, x, y, r, heat(guess.degrees));
  }

  pill(x, y, w, h, fill, line) {
    const { ctx } = this;
    ctx.beginPath();
    ctx.roundRect(x - w / 2, y - h / 2, w, h, h * 0.32);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.lineWidth = Math.max(1, this.unit * 0.003);
    ctx.strokeStyle = line;
    ctx.stroke();
  }

  /** The names of the last words and of the hottest; a name that has no room is not written, except the last ones. */
  drawNames(bodies) {
    const { ctx, unit } = this;
    const hottest = [...bodies].filter((b) => !b.last).sort((a, b) => b.guess.degrees - a.guess.degrees).slice(0, NAMED);
    const taken = [[this.cx - unit * 0.12, this.cy - unit * 0.1, this.cx + unit * 0.12, this.cy + unit * 0.1]];
    const wall = bodies.map((b) => [b.x - b.r, b.y - b.r, b.x + b.r, b.y + b.r]);
    for (const b of [...bodies.filter((b) => b.last && !(b.found && b.part === 1)), ...hottest]) {
      const text = b.part < 1 ? b.guess.word : `${b.guess.word} ${b.guess.degrees}°${b.last && b.guess.rank ? `, ${placeOf(b.guess.rank)}` : ""}`, size = Math.max(11, unit * (b.last ? 0.038 : 0.028));
      this.write(size);
      const w = ctx.measureText(text).width + size * 0.8, h = size * 1.45, gap = b.r * 1.5 + 2;
      const spots = [[0, gap + h / 2], [0, -gap - h / 2], [gap + w / 2, 0], [-gap - w / 2, 0]].map(([dx, dy]) => [
        Math.min(this.w - w / 2 - 2, Math.max(w / 2 + 2, b.x + dx)), Math.min(this.h - h / 2 - 2, Math.max(h / 2 + 2, b.y + dy))]);
      const box = ([x, y]) => [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
      const hits = (spot, others) => others.filter((o) => box(spot)[0] < o[2] && box(spot)[2] > o[0] && box(spot)[1] < o[3] && box(spot)[3] > o[1]).length;
      const cost = (spot) => hits(spot, taken) * 100 + hits(spot, wall);
      const spot = spots.reduce((a, c) => (cost(c) < cost(a) ? c : a));
      if (!b.last && cost(spot) >= 100) continue;
      taken.push(box(spot));
      this.pill(...spot, w, h, "rgb(7 24 42 / .88)", b.last ? TINT[b.guess.seat] : "rgb(127 176 203 / .4)");
      ctx.fillStyle = b.part < 1 ? "#ffffff" : heat(b.guess.degrees);
      ctx.fillText(text, spot[0], spot[1] + size * 0.04);
    }
  }
}
