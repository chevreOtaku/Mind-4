// The drawing vocabulary shared by the board, the emblems and the sky.

export const INK = {
  sun: "#ff9e3d", sunDark: "#c9611a", sunLight: "#ffd08a",
  moon: "#e6f0f3", moonDark: "#8fb0c0", moonLight: "#ffffff",
  plate: "#28638c", plateLight: "#3477a2", plateDark: "#1a4767", line: "#7fb0cb",
};
export const TINT = [INK.sun, INK.moon];

/** Fits a canvas to its CSS box in real pixels; returns {ctx, w, h} in CSS pixels. */
export function fit(canvas) {
  const ratio = Math.min(devicePixelRatio || 1, 2);
  const w = canvas.clientWidth, h = canvas.clientHeight;
  canvas.width = Math.round(w * ratio);
  canvas.height = Math.round(h * ratio);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return { ctx, w, h, ratio };
}

export function disc(ctx, x, y, r, color) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fillStyle = color;
  ctx.fill();
}

function ring(ctx, x, y, r, width, color) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.lineWidth = width;
  ctx.strokeStyle = color;
  ctx.stroke();
}

function sun(ctx, x, y, r) {
  disc(ctx, x, y, r, INK.sunDark);
  disc(ctx, x, y - r * 0.03, r * 0.95, INK.sun);
  ctx.fillStyle = INK.sunDark;
  for (let i = 0; i < 16; i++) {
    const a = (i / 16) * Math.PI * 2, long = i % 2 ? 0.7 : 0.84, half = 0.13;
    ctx.beginPath();
    ctx.moveTo(x + Math.cos(a - half) * r * 0.5, y + Math.sin(a - half) * r * 0.5);
    ctx.lineTo(x + Math.cos(a) * r * long, y + Math.sin(a) * r * long);
    ctx.lineTo(x + Math.cos(a + half) * r * 0.5, y + Math.sin(a + half) * r * 0.5);
    ctx.fill();
  }
  disc(ctx, x, y, r * 0.42, INK.sunLight);
  ring(ctx, x, y, r * 0.42, r * 0.05, INK.sunDark);
}

function moon(ctx, x, y, r) {
  disc(ctx, x, y, r, INK.moonDark);
  disc(ctx, x, y - r * 0.03, r * 0.95, INK.moon);
  ctx.save();
  ctx.beginPath();
  ctx.arc(x, y, r * 0.7, 0, Math.PI * 2);
  ctx.clip();
  disc(ctx, x, y, r * 0.7, INK.moonDark);
  disc(ctx, x + r * 0.34, y - r * 0.12, r * 0.62, INK.moon);
  ctx.restore();
  ring(ctx, x, y, r * 0.7, r * 0.045, INK.moonDark);
  ring(ctx, x + r * 0.3, y - r * 0.2, r * 0.1, r * 0.04, INK.moonDark);
  ring(ctx, x + r * 0.2, y + r * 0.22, r * 0.07, r * 0.04, INK.moonDark);
}

export function token(ctx, side, x, y, r) {
  (side ? moon : sun)(ctx, x, y, r);
}

/** A star with its glow; `size` is the core's radius. */
export function star(ctx, x, y, size, color) {
  const glow = ctx.createRadialGradient(x, y, 0, x, y, size * 4);
  glow.addColorStop(0, color);
  glow.addColorStop(0.25, color + "66");
  glow.addColorStop(1, color + "00");
  ctx.fillStyle = glow;
  ctx.fillRect(x - size * 4, y - size * 4, size * 8, size * 8);
  disc(ctx, x, y, size, "#ffffff");
}

/** A whole constellation; at(star) -> [x, y], drawn = how many edges (fractions allowed). */
export function figure(ctx, shape, at, unit, color, drawn = Infinity) {
  ctx.lineCap = "round";
  shape.edges.forEach(([a, b], i) => {
    const part = Math.min(1, drawn - i);
    if (part <= 0) return;
    const [x1, y1] = at(shape.stars[a]), [x2, y2] = at(shape.stars[b]);
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x1 + (x2 - x1) * part, y1 + (y2 - y1) * part);
    ctx.lineWidth = unit * (i < shape.bright ? 0.05 : 0.022);
    ctx.strokeStyle = color + (i < shape.bright ? "ff" : "88");
    ctx.stroke();
  });
  const main = new Set(shape.edges.slice(0, shape.bright).flat());
  shape.stars.forEach((s, i) => star(ctx, ...at(s), unit * (main.has(i) ? 0.1 : 0.06), color));
}
