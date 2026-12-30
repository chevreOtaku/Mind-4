// Every sound is synthesised: no file to load.
const NOTES = [261.6, 293.7, 329.6, 392, 440, 523.3];
let audio = null;
export let enabled = localStorage.getItem("mind4-sound") !== "off";

export function toggle() {
  enabled = !enabled;
  localStorage.setItem("mind4-sound", enabled ? "on" : "off");
  return enabled;
}

function note(frequency, delay, length, volume) {
  if (!enabled) return;
  audio ??= new AudioContext();
  if (audio.state !== "running") {
    audio.resume();
    if (!navigator.userActivation?.hasBeenActive) return;   // else every note waits, then bursts at the first click
  }
  const at = audio.currentTime + delay;
  const gain = audio.createGain();
  gain.gain.setValueAtTime(0, at);
  gain.gain.linearRampToValueAtTime(volume, at + 0.006);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
  gain.connect(audio.destination);
  for (const [ratio, type] of [[1, "sine"], [2.76, "sine"]]) {
    const wave = audio.createOscillator();
    const part = audio.createGain();
    part.gain.value = ratio === 1 ? 1 : 0.18;
    wave.type = type;
    wave.frequency.value = frequency * ratio;
    wave.connect(part).connect(gain);
    wave.start(at);
    wave.stop(at + length);
  }
}

export const land = (row, side) => note(NOTES[row] * (side ? 1 : 0.5), 0, 0.7, 0.16);
export const victory = (delay = 0) => [0, 2, 3, 5, 5].forEach((n, i) => note(NOTES[n] * (i === 4 ? 2 : 1), delay + i * 0.16, 1.8, 0.13));
export const warmth = (degrees, delay) => note(196 * 2 ** ((degrees + 50) / 62), delay, 0.9, 0.13);
export const letter = (place, delay) => note(NOTES[place % 6] * 2, delay, 0.8, 0.11);
export const open = (far, delay) => note(NOTES[far] * 2, delay, 0.5, 0.07);
export const swallow = (delay) => [1, 0.75, 0.5].forEach((ratio, i) => note(98 * ratio, delay + i * 0.13, 1.1, 0.22));
