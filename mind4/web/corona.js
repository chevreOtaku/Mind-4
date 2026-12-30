// The sun, the moon that covers it a little more at each mistake, and the word below. It draws only while something moves.
import { INK, TINT, disc, fit, star } from "./art.js";
import * as sound from "./sound.js";

const PICK = 1300, FLY = 750, NEXT = 260, SLIDE = 1100, REST = 800, END = 1800;   // ms
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const within = (value) => Math.min(1, Math.max(0, value));
const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2);
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toUpperCase();

export class Corona {
  constructor(canvas) {
    Object.assign(this, { canvas, game: null, turn: 0, word: [], since: [], choices: [], slides: [], dark: 0, over: null, ended: null, frame: 0 });
    new ResizeObserver(() => this.resize()).observe(canvas);
  }

  /** word: [{letter, by}], letter = null while it is hidden; last: what each seat said, right: was it; dark: 0 to 1, how much of
      the sun is covered; step: what one mistake covers. Returns how long it takes to show, ms. */
  show({ game, turn, word, last, right, dark, step, over, still }) {
    const now = performance.now(), quiet = still || calm.matches, fresh = game !== this.game;
    if (fresh) Object.assign(this, { game, turn: 0, word: [], since: [], choices: [], slides: [], dark: 0, ended: null });
    let clock = now;
    if (turn !== this.turn && !quiet) {
      const start = now, wrong = last.filter((choice, i) => choice && !right[i]).length;
      let from = Math.max(0, dark - wrong * step);
      this.choices = [];
      clock += PICK;
      last.forEach((choice, seat) => {
        if (!choice) return;
        const act = { choice, seat, right: right[seat], start, at: clock, to: [] };
        this.choices.push(act);
        if (right[seat]) {
          word.forEach(({ letter, by }, i) => {
            if (!letter || this.word[i]?.letter || i in this.since || by !== seat) return;
            if (choice.length === 1 && plain(letter) !== choice) return;
            this.since[i] = clock + act.to.length * NEXT + FLY;
            sound.letter(act.to.length, (this.since[i] - now) / 1000);
            act.to.push(i);
          });
          clock += FLY + act.to.length * NEXT + REST;
        } else {
          this.slides.push({ from, to: from + step, at: clock });
          from += step;
          sound.swallow(clock / 1000 - now / 1000);
          clock += SLIDE + REST;
        }
      });
    }
    word.forEach(({ letter }, i) => { if (letter) this.since[i] ??= quiet ? -1e6 : clock; });
    if (over && this.ended === null) {
      this.ended = quiet ? -1e6 : clock;
      if (!quiet) {
        if (over === "won") sound.victory((clock - now) / 1000);
        clock += END;
      }
    }
    Object.assign(this, { turn, word, dark, over });
    this.wake();
    return clock - now;
  }

  resize() {
    const { ctx, w, h } = fit(this.canvas);
    if (!w || !h) return;
    Object.assign(this, { ctx, w, h, cx: w / 2, cy: h * 0.38, r: Math.min(h * 0.21, w * 0.15) });
    this.wake();
  }

  wake() {
    this.frame ||= requestAnimationFrame((now) => {
      this.frame = 0;
      if (this.ctx && this.draw(now)) this.wake();
    });
  }

  write(size) {
    this.ctx.font = `${size}px Federo, serif`;
    this.ctx.textAlign = "center";
    this.ctx.textBaseline = "middle";
  }

  /** How much of the sun is covered at this instant. */
  covered(now) {
    const slide = this.slides.findLast((s) => now >= s.at);
    if (!this.slides.length) return this.dark;
    if (!slide) return this.slides[0].from;
    return slide.from + (slide.to - slide.from) * ease(within((now - slide.at) / SLIDE));
  }

  /** One image; true while something still moves. */
  draw(now) {
    const { ctx } = this;
    ctx.clearRect(0, 0, this.w, this.h);
    const end = this.over && now >= this.ended ? within((now - this.ended) / END) : 0;
    this.drawSky(this.covered(now), end);
    this.drawWord(now, end);
    const busy = this.choices.filter((act) => this.drawChoice(act, now)).length;
    return Boolean(busy) || this.slides.some((s) => now < s.at + SLIDE) || this.since.some((at) => now < at + 400) || Boolean(this.over && end < 1);
  }

  drawSky(dark, end) {
    const { ctx, cx, cy, r } = this, won = this.over === "won", total = this.over === "lost" ? end : 0;
    const shine = won ? 1 + end * 0.5 + Math.sin(end * Math.PI) * 0.5 : 1 - dark * 0.55;
    const halo = Math.min(cy, r * (1.2 + shine * 0.75)), glow = ctx.createRadialGradient(cx, cy, r * 0.9, cx, cy, halo);
    glow.addColorStop(0, total ? "#ffffff" : "#ffd08a");
    glow.addColorStop(0.3, total ? "#cfe4f0aa" : "#ff9e3d88");
    glow.addColorStop(1, "#ff9e3d00");
    if (this.game !== null && this.word.length) {
      disc(ctx, cx, cy, halo, glow);
      const face = ctx.createRadialGradient(cx - r * 0.25, cy - r * 0.25, r * 0.1, cx, cy, r);
      face.addColorStop(0, INK.sunLight);
      face.addColorStop(1, INK.sun);
      disc(ctx, cx, cy, r, face);
      const away = (won ? 1 + end * 1.2 : 1) * (1 - dark) * 2.12 * r + (won ? end * r : 0), mx = cx + away * 0.98, my = cy - away * 0.16;
      ctx.globalAlpha = won ? 1 - end : 1;
      disc(ctx, mx, my, r * 1.02, "#8fb0c0");
      disc(ctx, mx, my, r * 1.0, "#0b1c2c");
      for (const [x, y, size] of [[-0.35, -0.3, 0.2], [0.3, 0.12, 0.27], [-0.18, 0.42, 0.14], [0.22, -0.48, 0.11]]) disc(ctx, mx + x * r, my + y * r, size * r, "#14304699");
      ctx.globalAlpha = 1;
      if (total) star(ctx, cx + r * 0.72, cy - r * 0.72, r * 0.16 * total, "#ffffff");
    }
  }

  slot(i) {
    const count = this.word.length, size = Math.min(this.h * 0.17, (this.w * 0.96) / (count * 1.14)), step = size * 1.14;
    return [this.cx + (i - (count - 1) / 2) * step, this.h * 0.86, size];
  }

  drawWord(now, end) {
    const { ctx } = this;
    this.word.forEach(({ letter, by }, i) => {
      const [x, y, size] = this.slot(i), part = letter ? within((now - this.since[i]) / 400) : 0, given = by === null;
      const grown = size * (1 + 0.16 * Math.sin(part * Math.PI));
      ctx.beginPath();
      ctx.roundRect(x - grown / 2, y - grown / 2, grown, grown, size * 0.16);
      ctx.fillStyle = part > 0 && !given ? TINT[by] : "rgb(7 24 42 / .82)";
      ctx.fill();
      ctx.lineWidth = Math.max(1.5, size * 0.03);
      ctx.strokeStyle = part > 0 && given ? "#ff7b6b" : INK.line;
      ctx.stroke();
      if (!part) return;
      ctx.globalAlpha = part;
      this.write(size * 0.66);
      ctx.fillStyle = given ? "#ff9d90" : by ? "#12263a" : "#2b1600";
      ctx.fillText(letter, x, y + size * 0.03);
      ctx.globalAlpha = 1;
    });
  }

  medal(x, y, text, seat, size, alpha) {
    const { ctx } = this;
    ctx.globalAlpha = alpha;
    this.write(size);
    const w = Math.max(size * 1.5, ctx.measureText(text).width + size * 0.7), h = size * 1.5;
    ctx.beginPath();
    ctx.roundRect(x - w / 2, y - h / 2, w, h, h / 2);
    ctx.fillStyle = TINT[seat];
    ctx.fill();
    ctx.fillStyle = seat ? "#12263a" : "#2b1600";
    ctx.fillText(text, x, y + size * 0.04);
    ctx.globalAlpha = 1;
  }

  /** Both choices wait on their player's side; then each one goes, to its places or into the moon. True while it still does. */
  drawChoice({ choice, seat, right, start, at, to }, now) {
    const size = this.r * (choice.length > 1 ? 0.3 : 0.5), x = this.w * (seat ? 0.9 : 0.1) + (choice.length > 1 ? (seat ? -1 : 1) * this.w * 0.05 : 0), y = this.cy;
    if (now < at) {
      this.medal(x, y, choice.length > 1 ? choice : choice, seat, size, within((now - start) / 300));
      return true;
    }
    if (!right) {
      const t = within((now - at) / (SLIDE * 0.7));
      if (t < 1) this.medal(x, y - t * this.r * 0.5, choice, seat, size, 1 - t);
      return t < 1;
    }
    let flying = false;
    to.forEach((i, k) => {
      const t = ease(within((now - at - k * NEXT) / FLY)), [sx, sy, s] = this.slot(i);
      if (now >= this.since[i]) return;
      flying = true;
      this.medal(x + (sx - x) * t, y + (sy - y) * t - Math.sin(t * Math.PI) * this.h * 0.08, choice.length > 1 ? this.word[i].letter : choice, seat, Math.min(size, s * 0.6), 1);
    });
    return flying;
  }
}
