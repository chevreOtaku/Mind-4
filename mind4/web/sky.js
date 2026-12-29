// The night behind the board: painted once, then only when it changes. Past victories live in its margins.
import { TINT, disc, figure, fit } from "./art.js";

const canvas = document.getElementById("sky");
const SLOTS = [[0.02, 0.1], [0.84, 0.1], [0.02, 0.68], [0.84, 0.68], [0.15, 0.03], [0.71, 0.03], [0.14, 0.78], [0.72, 0.78]];
let past = [];

/** The same sky at every start: a small seeded generator. */
function seeded(seed) {
  return () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
}

function chart(ctx, w, h) {
  const cx = w * 0.5, cy = h * 1.25;
  ctx.strokeStyle = "rgb(127 176 203 / .13)";
  ctx.lineWidth = 1;
  for (let r = h * 0.45; r < h * 1.7 + w * 0.3; r += h * 0.2) {
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();
  }
  for (let i = 0; i <= 18; i++) {
    const a = Math.PI + (i / 18) * Math.PI;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * h * 0.45, cy + Math.sin(a) * h * 0.45);
    ctx.lineTo(cx + Math.cos(a) * (w + h), cy + Math.sin(a) * (w + h));
    ctx.stroke();
  }
}

export function paint() {
  const { ctx, w, h } = fit(canvas);
  const deep = ctx.createLinearGradient(0, 0, 0, h);
  deep.addColorStop(0, "#0a1c2e");
  deep.addColorStop(1, "#17435f");
  ctx.fillStyle = deep;
  ctx.fillRect(0, 0, w, h);
  chart(ctx, w, h);
  const random = seeded(7);
  for (let i = 0; i < 420; i++) {
    const bright = random() ** 5;
    ctx.globalAlpha = 0.25 + bright * 0.7;
    disc(ctx, random() * w, random() * h, 0.5 + bright * 1.5, "#dcebf2");
  }
  if (w > 820) {
    const unit = Math.min(w * 0.14, h * 0.24) / 7;
    past.slice(-SLOTS.length).reverse().forEach((shape, i) => {
      const [x, y] = SLOTS[i];
      ctx.globalAlpha = 0.5;
      figure(ctx, shape, ([c, r]) => [x * w + (c + 0.5) * unit, y * h + (5.5 - r) * unit], unit, TINT[shape.side]);
    });
  }
  ctx.globalAlpha = 1;
}

export function setPast(shapes) {
  past = shapes;
  paint();
}

export function twinkle() {
  const random = seeded(21), box = document.getElementById("twinkles");
  for (let i = 0; i < 16; i++) {
    const dot = document.createElement("i");
    dot.style.cssText = `left:${random() * 100}%;top:${random() * 100}%;animation-delay:-${random() * 5}s`;
    box.append(dot);
  }
}
