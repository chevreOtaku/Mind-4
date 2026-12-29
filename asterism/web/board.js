// The board: a pierced plate over the night. It draws only while something moves.
import { INK, TINT, disc, figure, fit, token } from "./art.js";
import * as sound from "./sound.js";

const COLUMNS = 7, ROWS = 6, LETTERS = "ABCDEFG";
const SIDE = 0.48;                     // the plate's margin beside the columns, in cells: the row numbers live there
const GRAVITY = 62, BOUNCE = 0.3;      // cells per second squared; speed kept at the first landing
const TRACE = 900, HOLD = 1700, DISSOLVE = 1500;
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const ease = (t) => t * t * (3 - 2 * t);
const between = (value, from, length) => Math.min(1, Math.max(0, (value - from) / length));

/** Height above the landing cell, in cells, t seconds after the release; null once at rest. */
function height(drop, t) {
  const fall = Math.sqrt((2 * drop) / GRAVITY);
  if (t < fall) return drop - (GRAVITY * t * t) / 2;
  let speed = GRAVITY * fall * BOUNCE, since = t - fall;
  while (speed > 1.6) {
    const flight = (2 * speed) / GRAVITY;
    if (since < flight) return speed * since - (GRAVITY * since * since) / 2;
    since -= flight;
    speed *= BOUNCE;
  }
  return null;
}

export class Board {
  constructor(canvas, onPlay) {
    Object.assign(this, { canvas, onPlay, stones: [], queue: [], falling: null, end: null, hover: null, aim: null, votes: null, frame: 0 });
    canvas.addEventListener("pointermove", (e) => this.point(this.columnAt(e)));
    canvas.addEventListener("pointerleave", () => this.point(null));
    canvas.addEventListener("click", (e) => this.pick(this.columnAt(e)));
    canvas.addEventListener("keydown", (e) => this.key(e));
    new ResizeObserver(() => this.resize()).observe(canvas);
  }

  // ---- what the page tells it

  /** stones: [{column, row, side}]; end: null or {figure, side} (side null for a draw); aim: side about to play here */
  show(stones, end, aim) {
    const shown = this.stones.concat(this.falling ?? [], this.queue);
    const follows = shown.length <= stones.length && shown.every((s, i) => s.column === stones[i].column && s.side === stones[i].side);
    if (!follows) Object.assign(this, { stones: [], queue: [], falling: null, end: null });
    const fresh = follows ? stones.slice(shown.length) : stones;
    if ((!this.stones.length && !this.queue.length && !this.falling && fresh.length > 1) || calm.matches) {
      this.stones.push(...this.queue.splice(0), ...fresh);
    } else {
      this.queue.push(...fresh);
    }
    this.coming = end;
    if (!end) this.end = null;
    this.aim = aim;
    this.canvas.classList.toggle("playable", aim !== null);
    this.wake();
  }

  /** votes: {counts: {D: 4, ...}, side} or null */
  poll(votes) {
    this.votes = votes;
    this.wake();
  }

  // ---- input

  columnAt(event) {
    const x = event.clientX - this.canvas.getBoundingClientRect().left;
    const column = Math.floor((x - this.x) / this.cell);
    return column >= 0 && column < COLUMNS ? column : null;
  }

  point(column) {
    if (column === this.hover) return;
    this.hover = column;
    this.wake();
  }

  filled(column) {
    return this.stones.concat(this.falling ?? [], this.queue).filter((s) => s.column === column).length;
  }

  pick(column) {
    if (this.aim === null || column === null || this.filled(column) >= ROWS) return;
    this.onPlay(column);
  }

  key(event) {
    if (/^[a-g]$/i.test(event.key) && !event.ctrlKey && !event.metaKey && !event.altKey) {
      return this.pick(LETTERS.indexOf(event.key.toUpperCase()));
    }
    if (event.key === "ArrowLeft") this.point(((this.hover ?? 4) + 6) % 7);
    else if (event.key === "ArrowRight") this.point(((this.hover ?? 2) + 1) % 7);
    else if (event.key === "Enter" || event.key === " ") this.pick(this.hover);
    else return;
    event.preventDefault();
  }

  // ---- drawing

  resize() {
    const { ctx, w, h, ratio } = fit(this.canvas);
    if (!w || !h) return;
    this.cell = Math.min(w / (COLUMNS + SIDE * 2 + 0.2), h / (ROWS + 1.85));
    this.x = (w - this.cell * COLUMNS) / 2;
    this.y = (h - this.cell * (ROWS + 1.85)) / 2 + this.cell * 1.15;
    Object.assign(this, { ctx, w, h });
    this.plate = this.drawPlate(ratio);
    this.wake();
  }

  centre(column, row) {
    return [this.x + (column + 0.5) * this.cell, this.y + (ROWS - 0.5 - row) * this.cell];
  }

  /** The plate once and for all, holes included, on its own canvas. */
  drawPlate(ratio) {
    const plate = document.createElement("canvas"), u = this.cell;
    plate.width = this.canvas.width;
    plate.height = this.canvas.height;
    const ctx = plate.getContext("2d");
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const left = this.x - u * SIDE, top = this.y - u * 0.2, wide = u * (COLUMNS + SIDE * 2), high = u * (ROWS + 0.75);
    const outline = new Path2D();
    outline.roundRect(left, top, wide, high, u * 0.28);
    ctx.save();
    ctx.shadowColor = "rgb(4 14 24 / .6)";
    ctx.shadowBlur = u * 0.4;
    ctx.shadowOffsetY = u * 0.12;
    const metal = ctx.createLinearGradient(0, top, 0, top + high);
    metal.addColorStop(0, INK.plateLight);
    metal.addColorStop(1, INK.plateDark);
    ctx.fillStyle = metal;
    ctx.fill(outline);
    ctx.restore();
    ctx.save();
    ctx.clip(outline);
    this.engrave(ctx, left, top, wide, high);
    ctx.restore();
    ctx.lineWidth = Math.max(1, u * 0.02);
    ctx.strokeStyle = INK.line;
    ctx.stroke(outline);
    ctx.fillStyle = "#c6dde8";
    ctx.font = `${u * 0.3}px Federo, serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    for (let c = 0; c < COLUMNS; c++) ctx.fillText(LETTERS[c], this.x + (c + 0.5) * u, this.y + (ROWS + 0.24) * u);
    for (let r = 0; r < ROWS; r++) {
      const y = this.centre(0, r)[1];
      ctx.fillText(r + 1, this.x - u * 0.24, y);
      ctx.fillText(r + 1, this.x + (COLUMNS + 0.24) * u, y);
    }
    for (let c = 0; c < COLUMNS; c++) for (let r = 0; r < ROWS; r++) this.pierce(ctx, ...this.centre(c, r), u);
    return plate;
  }

  /** Hour circles and declination arcs, as on an old star atlas. */
  engrave(ctx, left, top, wide, high) {
    const u = this.cell, cx = left + wide / 2, cy = top + high * 1.35;
    ctx.strokeStyle = "rgb(166 207 226 / .28)";
    ctx.lineWidth = Math.max(0.6, u * 0.012);
    for (let r = u * 2.5; r < u * 13; r += u) {
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
    for (let i = 0; i <= 24; i++) {
      const a = Math.PI + (i / 24) * Math.PI;
      ctx.beginPath();
      ctx.moveTo(cx + Math.cos(a) * u * 2.5, cy + Math.sin(a) * u * 2.5);
      ctx.lineTo(cx + Math.cos(a) * u * 14, cy + Math.sin(a) * u * 14);
      ctx.stroke();
    }
  }

  pierce(ctx, x, y, u) {
    disc(ctx, x, y, u * 0.445, INK.plateDark);
    ctx.save();
    ctx.globalCompositeOperation = "destination-out";
    disc(ctx, x, y, u * 0.41, "#000");
    ctx.restore();
    ctx.beginPath();
    ctx.arc(x, y, u * 0.445, Math.PI * 0.15, Math.PI * 0.85);
    ctx.lineWidth = u * 0.025;
    ctx.strokeStyle = INK.line;
    ctx.stroke();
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
    this.release(now);
    ctx.clearRect(0, 0, this.w, this.h);
    const age = this.end ? now - this.end.start : 0;
    const won = this.end && this.end.side !== null;
    const gone = won ? ease(between(age, HOLD, DISSOLVE)) : 0;
    this.drawHoles(ctx, gone);
    for (const stone of this.stones) this.drawStone(ctx, stone, gone);
    if (this.falling) this.drawFalling(ctx, now);
    ctx.globalAlpha = 1 - gone * 0.8;
    ctx.drawImage(this.plate, 0, 0, this.w, this.h);
    ctx.globalAlpha = 1;
    if (won) this.drawVictory(ctx, age, gone);
    else if (this.votes && !this.falling && !this.queue.length) this.drawVotes(ctx, u);
    else this.drawAim(ctx, u);
    return Boolean(this.falling || this.queue.length || (won && age < HOLD + DISSOLVE + 1600));
  }

  release(now) {
    if (!this.falling && this.queue.length) this.falling = { ...this.queue.shift(), start: now, sounded: false };
    if (!this.falling && !this.queue.length && this.coming && !this.end) {
      const start = this.coming.instant || calm.matches ? now - 1e5 : now;
      this.end = { ...this.coming, start };
      if (this.end.side !== null && start === now) sound.victory();
    }
  }

  drawHoles(ctx, gone) {
    ctx.globalAlpha = 0.55 * (1 - gone);
    ctx.fillStyle = "#07182a";
    ctx.fillRect(this.x, this.y, this.cell * COLUMNS, this.cell * ROWS);
    ctx.globalAlpha = 1;
  }

  drawStone(ctx, { column, row, side }, gone) {
    const winner = this.end && side === this.end.side;
    ctx.globalAlpha = this.end ? 1 - gone * (winner ? 1 : 0.86) : 1;
    token(ctx, side, ...this.centre(column, row), this.cell * 0.425 * (winner ? 1 - gone * 0.7 : 1));
    ctx.globalAlpha = 1;
  }

  drawFalling(ctx, now) {
    const { column, row, side, start } = this.falling;
    const t = (now - start) / 1000, drop = ROWS - row + 0.1;
    const above = height(drop, t);
    if (!this.falling.sounded && t >= Math.sqrt((2 * drop) / GRAVITY)) {
      this.falling.sounded = true;
      sound.land(row, side);
    }
    const [x, y] = this.centre(column, row);
    token(ctx, side, x, y - (above ?? 0) * this.cell, this.cell * 0.425);
    if (above === null) {
      this.stones.push({ column, row, side });
      this.falling = null;
      this.wake();
    }
  }

  drawVictory(ctx, age, gone) {
    const { figure: shape, side } = this.end, at = ([c, r]) => this.centre(c, r);
    const line = { ...shape, edges: shape.edges.slice(0, shape.bright), stars: shape.stars };
    const traced = between(age, 150, TRACE) * shape.bright;
    if (gone < 1) {
      ctx.lineCap = "round";
      for (const [width, color] of [[0.17, INK.plateDark], [0.09, "#ffffff"]]) {
        ctx.globalAlpha = 1 - gone;
        line.edges.forEach(([a, b], i) => {
          const part = Math.min(1, traced - i);
          if (part <= 0) return;
          const [x1, y1] = at(shape.stars[a]), [x2, y2] = at(shape.stars[b]);
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x1 + (x2 - x1) * part, y1 + (y2 - y1) * part);
          ctx.lineWidth = this.cell * width;
          ctx.strokeStyle = color;
          ctx.stroke();
        });
      }
    }
    if (gone > 0) {
      ctx.globalAlpha = gone;
      const rest = between(age, HOLD + DISSOLVE * 0.6, 1600) * (shape.edges.length - shape.bright);
      figure(ctx, shape, at, this.cell * 1.15, TINT[side], shape.bright + rest);
    }
    ctx.globalAlpha = 1;
  }

  /** One bar per column asked for, standing on the plate; the leader is full, the others pale. */
  drawVotes(ctx, u) {
    const { counts, side } = this.votes, most = Math.max(...Object.values(counts));
    const leader = Object.keys(counts).find((letter) => counts[letter] === most);   // a tie: the first asked comes first
    ctx.font = `${u * 0.34}px Federo, serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "alphabetic";
    for (const [letter, count] of Object.entries(counts)) {
      const x = this.x + (LETTERS.indexOf(letter) + 0.5) * u, foot = this.y - u * 0.24, tall = u * 0.5 * (count / most);
      ctx.globalAlpha = letter === leader ? 1 : 0.45;
      ctx.fillStyle = TINT[side];
      ctx.fillRect(x - u * 0.3, foot - tall, u * 0.6, tall);
      ctx.globalAlpha = 1;
      ctx.fillText(count, x, foot - tall - u * 0.07);
    }
  }

  drawAim(ctx, u) {
    if (this.aim === null || this.hover === null || this.falling || this.queue.length) return;
    const row = this.filled(this.hover);
    if (row >= ROWS) return;
    const [x, y] = this.centre(this.hover, row);
    token(ctx, this.aim, x, this.y - u * 0.66, u * 0.4);
    ctx.beginPath();
    ctx.arc(x, y, u * 0.36, 0, Math.PI * 2);
    ctx.lineWidth = u * 0.045;
    ctx.setLineDash([u * 0.13, u * 0.1]);
    ctx.strokeStyle = TINT[this.aim];
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = TINT[this.aim];
    ctx.font = `${u * 0.3}px Federo, serif`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(LETTERS[this.hover] + (row + 1), x, y);
  }
}
