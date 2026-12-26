// Everything here is synthesised, and nothing plays before the first click or key.
let ctx, out, on = true;

export const setSound = (v) => { on = v; if (out) out.gain.setTargetAtTime(v ? .8 : 0, ctx.currentTime, .02); };

export function wake() {
  if (ctx) return ctx.state === 'suspended' && ctx.resume();
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  ctx = new AC();
  out = ctx.createGain();
  out.gain.value = on ? .8 : 0;
  const limit = ctx.createDynamicsCompressor(); // keeps the fright below painful
  limit.threshold.value = -14; limit.ratio.value = 12; limit.attack.value = .002;
  out.connect(limit).connect(ctx.destination);
}

let noiseBuf;
function noise(dur) {
  if (!noiseBuf) {
    noiseBuf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }
  const n = ctx.createBufferSource();
  n.buffer = noiseBuf;
  n.start(ctx.currentTime, Math.random(), dur);
  return n;
}
function env(peak, attack, dur) {
  const g = ctx.createGain(), t = ctx.currentTime;
  g.gain.setValueAtTime(.0001, t);
  g.gain.exponentialRampToValueAtTime(peak, t + attack);
  g.gain.exponentialRampToValueAtTime(.0001, t + dur);
  g.connect(out);
  return g;
}
function tone(type, f0, f1, peak, dur, attack = .002) {
  const o = ctx.createOscillator(), t = ctx.currentTime;
  o.type = type;
  o.frequency.setValueAtTime(f0, t);
  o.frequency.exponentialRampToValueAtTime(f1, t + dur);
  o.connect(env(peak, attack, dur));
  o.start(t); o.stop(t + dur);
  return o;
}
const ready = () => ctx && ctx.state === 'running' && on;

/** A key bottoming out: a woody thump under a short click. */
export function thock(pitch = 1, vol = 1) {
  if (!ready()) return;
  tone('sine', 210 * pitch, 95 * pitch, .5 * vol, .09);
  const bp = ctx.createBiquadFilter();
  bp.type = 'bandpass'; bp.frequency.value = 2300 * pitch; bp.Q.value = 1.1;
  noise(.03).connect(bp).connect(env(.42 * vol, .001, .03));
}
export function boing() { if (ready()) tone('triangle', 330, 880, .16, .16); }
export function whee() { if (ready()) tone('sine', 620, 1240, .12, .22, .03); }
export function lampClick() { if (ready()) { tone('square', 1500, 700, .06, .02); thock(1.7, .4); } }
export function chime(good) {
  if (!ready()) return;
  (good ? [660, 990] : [240, 170]).forEach((f, i) => setTimeout(() => ready() && tone('triangle', f, f * .99, .17, .3), i * 95));
}
/** Two little bells, like the phones they belong to. */
export function ring() {
  if (!ready()) return;
  for (let i = 0; i < 8; i++) setTimeout(() => ready() && tone('sine', i % 2 ? 1760 : 1480, i % 2 ? 1755 : 1475, .10, .12), i * 95);
}
export function rumble(dur) {
  if (!ready()) return;
  const lp = ctx.createBiquadFilter();
  lp.type = 'lowpass'; lp.frequency.value = 130;
  tone('sine', 38, 54, .42, dur, dur * .8);
  noise(Math.min(dur, 1.9)).connect(lp).connect(env(.5, dur * .6, dur));
}
export function shriek() {
  if (!ready()) return;
  const shape = ctx.createWaveShaper(), curve = new Float32Array(257);
  for (let i = 0; i < 257; i++) curve[i] = Math.tanh((i / 128 - 1) * 5);
  shape.curve = curve;
  const g = env(.55, .008, 1.15), t = ctx.currentTime;
  shape.connect(g);
  [[1180, 260], [1247, 233], [883, 174]].forEach(([a, b]) => {
    const o = ctx.createOscillator(), wob = ctx.createOscillator(), depth = ctx.createGain();
    o.type = 'sawtooth';
    o.frequency.setValueAtTime(a, t);
    o.frequency.exponentialRampToValueAtTime(b, t + 1.1);
    wob.frequency.value = 37; depth.gain.value = 95;
    wob.connect(depth).connect(o.frequency);
    const v = ctx.createGain(); v.gain.value = .3;
    o.connect(v).connect(shape);
    o.start(t); wob.start(t); o.stop(t + 1.2); wob.stop(t + 1.2);
  });
  const hp = ctx.createBiquadFilter();
  hp.type = 'highpass'; hp.frequency.value = 900;
  noise(1).connect(hp).connect(env(.32, .005, .9));
  tone('sine', 90, 32, .8, .5);
}
