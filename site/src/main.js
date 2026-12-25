import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as snd from './sound.js';
import { weld } from './weld.js';
import { PROJECTS } from './projects.js';

const $ = (s) => document.querySelector(s);
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };

// The model is in key units: x to the right, z towards you, y up.
const CAP_TOP = .66, TRAVEL = .15, DESK_Y = -.24, RIM_Y = .285;
const HOME = new T.Vector3(-3, 0, -1);
const ORDER = ['trustgate', 'cardkholo', 'format', 'alpha', 'llm', 'devdex'];

/** A damped spring; the whole desk moves on these. */
class Spring {
  constructor(v = 0, k = 180, c = 16) { this.v = this.to = v; this.s = 0; this.k = k; this.c = c; }
  step(dt) { this.s += ((this.to - this.v) * this.k - this.s * this.c) * dt; this.v += this.s * dt; return this.v; }
}

// ------------------------------------------------------------------- stage
const canvas = $('#scene');
const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.toneMapping = T.NeutralToneMapping;
renderer.toneMappingExposure = .92;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = T.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
let ratio = Math.min(devicePixelRatio, 1.5);
const scene = new T.Scene();
scene.background = new T.Color('#3a2415');
const camera = new T.PerspectiveCamera(30, 2, .1, 120);

const sun = new T.DirectionalLight('#ffe9cf', 3);
sun.position.set(-7, 8.5, -5);
sun.castShadow = true;
sun.shadow.mapSize.set(1536, 1536);
Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 5, bottom: -5, near: 2, far: 24 });
sun.shadow.bias = -.0006; sun.shadow.normalBias = .02; sun.shadow.radius = 5;
const fill = new T.DirectionalLight('#dbe8ff', .9);
fill.position.set(6, 6, 8);
const moon = new T.DirectionalLight('#8fa8ff', 0);
moon.position.set(8, 6, -5);
const under = new T.PointLight('#ff9a6b', 0, 7, 1.6);
scene.add(sun, fill, moon, under);

// A small room of softboxes gives metal and glass something to reflect.
{
  const room = new T.Scene();
  room.background = new T.Color('#5a6a80');
  const box = (c, i, x, y, z, w, h) => {
    const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(i), side: T.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  };
  box('#fff0dc', 9, -7, 7, -5, 5, 6);
  box('#dfeaff', 2.4, 7, 6, 7, 9, 7);
  box('#b88a5d', 1, 0, -6, 0, 30, 30);
  box('#ffffff', 3, 2, 9, -8, 8, 2);
  const pm = new T.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(room, .03).texture;
}

const tex = (u) => { const t = new T.TextureLoader().load(u); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.MirroredRepeatWrapping; t.anisotropy = 8; return t; };
function desktop(url, y) {
  const g = new T.PlaneGeometry(90, 60);
  const uv = g.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 3 - 1, uv.getY(i) * 3 - 1);
  const m = new T.Mesh(g, new T.MeshBasicMaterial({ map: tex(url), toneMapped: false, transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.y = DESK_Y - y; m.renderOrder = -10 + (y ? 0 : 1);
  scene.add(m);
  return m;
}
const deskNight = desktop('assets/desk-night.jpg', .004), deskDay = desktop('assets/desk-day.jpg', 0);

const blob = (() => {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 6, 64, 64, 62);
  r.addColorStop(0, 'rgba(30,12,0,.62)'); r.addColorStop(.5, 'rgba(30,12,0,.3)'); r.addColorStop(1, 'rgba(30,12,0,0)');
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  const m = new T.Mesh(new T.PlaneGeometry(1.9, 1.5), new T.MeshBasicMaterial({ map: new T.CanvasTexture(c), transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.y = DESK_Y + .004; m.renderOrder = -5; scene.add(m);
  return m;
})();

// ------------------------------------------------------------------- model
const N = {};            // every named node
const keys = [];         // { name, node, x, z, w, spring, char }
const base = {};         // resting transforms
let esc, del;

function adopt(gltf) {
  const root = gltf.scene;
  root.traverse((o) => {
    N[o.name] = o;
    base[o.name] = { p: o.position.clone(), q: o.quaternion.clone() };
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    const m = o.material;
    if (m.name === 'glass') {
      o.material = new T.MeshPhysicalMaterial({ name: 'glass', color: '#ffffff', roughness: .03, transparent: true, opacity: .16, envMapIntensity: 2.4, clearcoat: 1 });
      o.castShadow = false;
    }
    if (m.name === 'foil') Object.assign(m, { iridescence: 1, iridescenceIOR: 1.9, envMapIntensity: 1.6 });
  });
  scene.add(root);
  weld(root, (n) => /^(key_|fc_\d|esc(_body|_eye_.|_arm_.|_leg_.)?$|del(_jaw|_eye_.)?$|(tg_coin|ck_hinge|ck_slip|al_wire|ll_weight|ll_lid|ll_e1|ll_e2|dd_card|ck_card|cable|board)$)/.test(n) && !/^fc_[hsb]/.test(n));
  esc = N.esc; del = N.del; del.visible = false;
  scene.attach(esc); scene.attach(del);
  const add = (name, char, w = 1) => {
    const node = N['key_' + name];
    keys.push({ name, char, w, node, x: node.position.x, z: node.position.z, y: node.position.y, press: new Spring(0, 900, 24), tipX: new Spring(0, 620, 13), tipZ: new Spring(0, 620, 13), held: 0, q: node.quaternion.clone() });
  };
  [...'SARANSH'].forEach((c, i) => add('r1_' + i, c));
  [...'BAID'].forEach((c, i) => add('r2_' + i, c));
  add('hello', '\n', 3);
  ORDER.forEach((n, i) => add(n, String(i + 1)));
}

const keyAt = (x, z) => keys.find((k) => Math.abs(x - k.x) <= k.w / 2 + .02 && Math.abs(z - k.z) <= .52);
const onBoard = (x, z) => Math.abs(x) < 3.55 && Math.abs(z) < 1.55;
function ground(x, z) {
  if (onBoard(x, z)) { const k = keyAt(x, z); return CAP_TOP - (k ? k.press.v * TRAVEL : 0); }
  return Math.abs(x) < 3.85 && Math.abs(z) < 1.85 ? RIM_Y : DESK_Y;
}
/** The nearest place Esc can stand without squashing a sculpture. */
function perch(x, z) {
  if (Math.abs(x) < 4.05 && z > -1.75 && z < 2.05) {
    if (z < .5) return [clamp(Math.round(x), -3, 3), 0];
    return x > .5 ? [clamp(x, 1, 3.05), 1] : [clamp(Math.round(x), -3, 0), 1];
  }
  if (Math.abs(x) < 4.6 && z > -2.6 && z < 2.6) {
    if (z >= 2.05) return [x, 2.6];
    if (z <= -1.75) return [x, -2.6];
    return [Math.sign(x) * 4.65, z];
  }
  return [clamp(x, -bounds.x, bounds.x), clamp(z, -3.2, bounds.z)];
}
const bounds = { x: 6, z: 2.9 };

/** Something hit the board at (x, z). Nearby keys rattle, sculptures wobble, and the cable feels it last. */
function jolt(x, z, force) {
  for (const k of keys) {
    const dx = k.x - x, dz = k.z - z, d = Math.hypot(dx, dz);
    if (d < .55) continue;
    const f = force * Math.exp(-d * .85);
    setTimeout(() => { k.press.s += f * 5; k.tipZ.s -= f * 1.5 * dx / d; k.tipX.s += f * 1.5 * dz / d; if (WOBBLE[k.name]) WOBBLE[k.name].s += f * 9 * (Math.random() < .5 ? -1 : 1); }, d * 26);
  }
  board.cable.s += force * 5 * Math.exp(-Math.hypot(x - 2.4, z + 1.8) * .35);
  board.dip.s -= force * .16; board.roll.s -= force * .05 * x / 3.5; board.pitch.s += force * .05 * z / 1.5;
}
const board = { dip: new Spring(0, 900, 22), roll: new Spring(0, 900, 20), pitch: new Spring(0, 900, 20), cable: new Spring(0, 90, 3.4) };
function press(k, vol = 1, x = k.x, z = k.z) {
  k.press.s += 26;
  k.tipZ.s -= clamp(x - k.x, -.5, .5) * 9 / k.w + (Math.random() - .5) * 1.4; k.tipX.s += clamp(z - k.z, -.5, .5) * 9;
  jolt(k.x, k.z, vol);
  k.press.to = Math.max(k.press.to, k.held ? 1 : 0);
  snd.thock(k.w === 3 ? .72 : .9 + (k.x + 3) * .045 - k.z * .03, vol);
}

// --------------------------------------------------------------------- Esc
const E = {
  mode: 'stand', pos: new T.Vector3(3.05, CAP_TOP, 1), vel: new T.Vector3(), want: null, hop: null, wait: .4,
  yaw: new Spring(0, 130, 15), lean: new Spring(0, 130, 12), nod: new Spring(0, 130, 14), squash: new Spring(1, 420, 16),
  armL: new Spring(0, 160, 11), armR: new Spring(0, 160, 11), blink: 0, nextBlink: 2, idle: 0, pet: 0, fear: 0, key: null, wave: 1.8,
};
const pointer = { x: 0, y: 0, world: new T.Vector3(1.6, 0, 3), seen: false, t: 0, speed: 0 };

function standOn(x, z) {
  const k = onBoard(x, z) ? keyAt(x, z) : null;
  if (E.key && E.key !== k) { E.key.held = 0; E.key.press.to = 0; }
  E.key = k;
  if (k) { k.held = 1; k.press.to = 1; }
}
function hopTo(x, z, opts = {}) {
  const d = Math.hypot(x - E.pos.x, z - E.pos.z);
  if (d < .04) return;
  standOn(99, 99);
  E.mode = 'hop';
  E.hop = { x0: E.pos.x, z0: E.pos.z, y0: E.pos.y, x1: x, z1: z, t: 0, dur: opts.dur || clamp(.25 + d * .09, .3, .75), h: opts.h || .42 + d * .2, spin: opts.spin || 0, then: opts.then };
  E.squash.s = 5;
}
function land() {
  const h = E.hop; E.hop = null;
  E.pos.set(h.x1, ground(h.x1, h.z1), h.z1);
  E.mode = 'stand'; E.wait = .03;
  E.squash.s = -7.5;
  standOn(h.x1, h.z1);
  if (E.key) press(E.key, .8, h.x1 - (h.x1 - h.x0) * .12, h.z1 - (h.z1 - h.z0) * .12); else snd.thock(.5, .35);
  if (h.then) h.then();
}
/** One hop towards where Esc wants to be. */
function chase() {
  const [tx, tz] = perch(E.want.x, E.want.z);
  const dx = tx - E.pos.x, dz = tz - E.pos.z, d = Math.hypot(dx, dz);
  if (d < .2) return false;
  for (const reach of [1.1, 1.7, 2.4, 9]) {
    const s = Math.min(1, reach / d);
    const [x, z] = perch(E.pos.x + dx * s, E.pos.z + dz * s);
    const left = Math.hypot(tx - x, tz - z);
    if (left < d - .12) { hopTo(x, z, { dur: d > 2.5 ? .25 : 0 }); return true; }
  }
  return false;
}

function stepEsc(dt, now) {
  E.wait -= dt; E.idle += dt; E.wave = Math.max(0, E.wave - dt);
  const look = E.mode === 'hide' ? HOME : pointer.world;
  const near = Math.hypot(pointer.world.x - E.pos.x, pointer.world.z - E.pos.z) < .75;

  if (E.mode === 'stand') {
    E.pos.y = ground(E.pos.x, E.pos.z);
    if (E.want && E.wait <= 0 && !panelOpen) { if (!chase()) E.want = null; }
    E.pet = near && pointer.seen ? E.pet + dt : 0;
    if (E.pet > .9) { E.pet = -1.6; E.squash.s = 6; E.armL.s = E.armR.s = 22; snd.whee(); }
  }
  if (E.mode === 'hop') {
    const h = E.hop; h.t += dt / h.dur;
    const u = Math.min(1, h.t);
    E.pos.x = lerp(h.x0, h.x1, u); E.pos.z = lerp(h.z0, h.z1, u);
    E.pos.y = lerp(h.y0, ground(h.x1, h.z1), u) + 4 * h.h * u * (1 - u);
    if (u >= 1) land();
  }
  if (E.mode === 'held') {
    const to = E.grab;
    E.vel.set((to.x - E.pos.x) * 16, (to.y - E.pos.y) * 16, (to.z - E.pos.z) * 16);
    E.pos.addScaledVector(E.vel, dt);
  }
  if (E.mode === 'fall') {
    E.vel.y -= 26 * dt;
    E.pos.addScaledVector(E.vel, dt);
    E.pos.x = clamp(E.pos.x, -bounds.x - 1, bounds.x + 1); E.pos.z = clamp(E.pos.z, -4, bounds.z + .6);
    const g = ground(E.pos.x, E.pos.z);
    if (E.pos.y <= g && E.vel.y < 0) {
      const hit = -E.vel.y;
      E.pos.y = g;
      const k = onBoard(E.pos.x, E.pos.z) && keyAt(E.pos.x, E.pos.z);
      if (k) press(k, clamp(hit / 8, .2, 1.6), E.pos.x, E.pos.z); else snd.thock(.5, clamp(hit / 10, .15, .7));
      E.squash.s = -clamp(hit, 2, 11);
      E.vel.set(E.vel.x * .5, hit > 2.6 ? hit * .38 : 0, E.vel.z * .5);
      if (!E.vel.y) {
        E.mode = 'stand'; E.wait = .35;
        const [x, z] = perch(E.pos.x, E.pos.z);
        if (Math.hypot(x - E.pos.x, z - E.pos.z) > .05) hopTo(x, z); else standOn(x, z);
      }
    }
  }
  const air = E.mode === 'hop' || E.mode === 'fall' || E.mode === 'held';
  const u = E.hop ? E.hop.t : 0;
  const dx = look.x - E.pos.x, dz = look.z - E.pos.z;
  const drag = E.mode === 'held' ? clamp(-E.vel.x * .055, -.9, .9) : 0;
  E.yaw.to = E.mode === 'hop' ? clamp((E.hop.x1 - E.hop.x0) * .55, -.8, .8) : clamp(Math.atan2(dx, Math.abs(dz) + 2.4) * .95, -.85, .85);
  E.lean.to = E.mode === 'hop' ? clamp((E.hop.x0 - E.hop.x1) * .12, -.2, .2) : drag - clamp(dx * .012, -.05, .05);
  E.nod.to = E.mode === 'stand' ? clamp(dz * .05, -.16, .13) : 0;
  E.squash.to = E.mode === 'home' ? .97 : 1;
  const flap = air ? (E.mode === 'held' ? 1.9 + .5 * Math.sin(now * 17) : E.mode === 'fall' ? 2.1 + .5 * Math.sin(now * 28) : 1.8 * Math.sin(Math.min(1, u) * Math.PI)) : E.fear ? .5 : .06 + .05 * Math.sin(now * 2.1);
  E.armL.to = flap; E.armR.to = E.wave && !air ? 1.75 + .45 * Math.sin(now * 13) : flap;
  [E.yaw, E.lean, E.nod, E.squash, E.armL, E.armR].forEach((s) => s.step(dt));

  E.nextBlink -= dt;
  if (E.nextBlink < 0) { E.blink = 1; E.nextBlink = 1.6 + Math.random() * 3.6; }
  E.blink = Math.max(0, E.blink - dt * 7);

  const shiver = E.fear ? Math.sin(now * 62) * .022 * E.fear : 0;
  E.fear = Math.max(0, E.fear - dt * .28);
  esc.position.set(E.pos.x + shiver, E.pos.y, E.pos.z);
  esc.rotation.set(E.nod.v, E.yaw.v + (E.hop ? E.hop.spin * ease(u) : 0), E.lean.v, 'YXZ');
  const sq = clamp(E.squash.v, .6, 1.4), wide = 1 / Math.sqrt(sq);
  const breathe = air ? 0 : .008 * Math.sin(now * 2.4);
  N.esc_body.scale.set(wide, sq + breathe, wide);
  const lid = E.mode === 'home' ? .12 : E.fear > .25 ? 1.14 : Math.max(.08, 1 - Math.sin(Math.min(1, E.blink) * Math.PI));
  N.esc_eye_l.scale.y = N.esc_eye_r.scale.y = E.pet < 0 ? .16 : lid;
  N.esc_arm_l.rotation.z = -E.armL.v; N.esc_arm_r.rotation.z = E.armR.v;
  const tuck = E.mode === 'hop' ? Math.sin(Math.min(1, u) * Math.PI) : 0, kick = E.mode === 'held' || E.mode === 'fall' ? Math.sin(now * 15) * .55 : 0;
  N.esc_leg_l.rotation.x = tuck * .5 + kick; N.esc_leg_r.rotation.x = -tuck * .35 - kick;
  N.esc_leg_l.position.y = N.esc_leg_r.position.y = base.esc_leg_l.p.y + tuck * .1 - (1 - Math.min(1, sq)) * .1;
  N.esc_leg_l.visible = N.esc_leg_r.visible = E.mode !== 'home';

  const lift = clamp((E.pos.y - DESK_Y) / 3, 0, 1);
  blob.visible = Math.abs(E.pos.x) > 3.6 || Math.abs(E.pos.z) > 1.6;
  blob.position.x = E.pos.x + .18 + lift * 1.6; blob.position.z = E.pos.z + .05 + lift * 1.1;
  blob.material.opacity = (1 - lift * .75) * light.bright;
}

// ----------------------------------------------- the six sculptures' moves
const S = { flap: new Spring(0, 60, 11), slip: new Spring(0, 70, 10), pegs: Array.from({ length: 9 }, () => new Spring(1, 210, 11)), wire: new Spring(1, 110, 8), weight: new Spring(0, 120, 9), spin: new Spring(0, 24, 5), tilt: new Spring(0, 60, 9) };
const PEG = ['held', 'held', 'open', 'failed', 'held', 'open', 'held', 'failed', 'open'];
export const desk = {
  act() { S.spin.to += Math.PI * 2; },
  set(what, v) {
    if (what === 'pegs') S.pegs.forEach((s, i) => setTimeout(() => { s.to = v; if (PEG[i] !== 'held') snd.thock(1.5, .35); }, i * 90));
    else S[what].to = v;
    if (what === 'flap') setTimeout(() => { S.slip.to = v; }, v ? 420 : 0);
  },
};
const WOBBLE = Object.fromEntries(ORDER.map((n) => [n, new Spring(0, 260, 4.2)])); // light things on thin pins ring for a while
const Q = new T.Quaternion(), X = new T.Vector3(1, 0, 0), Z = new T.Vector3(0, 0, 1), Y = new T.Vector3(0, 1, 0), ID = new T.Quaternion();
function stepSculptures(dt, now) {
  [S.flap, S.slip, S.wire, S.weight, S.spin, S.tilt, ...S.pegs, ...Object.values(WOBBLE), ...Object.values(board)].forEach((s) => s.step(dt));
  const wob = (n, a) => clamp(WOBBLE[n].v, -1, 1) * a;
  N.tg_coin.quaternion.copy(base.tg_coin.q).premultiply(Q.setFromAxisAngle(Y, S.spin.v + .22 * Math.sin(now * .8))).premultiply(Q.setFromAxisAngle(Z, wob('trustgate', .5)));
  N.ck_hinge.rotation.x = clamp(S.flap.v, -.02, 1.1) * 2.75;
  N.ck_slip.position.y = base.ck_slip.p.y + .2 * S.slip.v; N.ck_slip.rotation.x = .66 * S.slip.v;
  PEG.forEach((st, i) => {
    const n = N['fc_' + i], b = base['fc_' + i], v = S.pegs[i].v;
    if (st === 'open') n.quaternion.slerpQuaternions(ID, b.q, clamp(v, 0, 1.3));
    if (st !== 'failed') n.quaternion.copy(st === 'open' ? n.quaternion : ID).premultiply(Q.setFromAxisAngle(i % 2 ? X : Z, wob('format', .22) * (1 + i % 3 * .35)));
    if (st === 'failed') n.position.y = b.p.y + .165 * (1 - clamp(v, 0, 1));
  });
  const k = .26 + .74 * S.wire.v;
  N.al_wire.rotation.x = wob('alpha', .35); N.al_wire.scale.y = k; N.al_wire.position.y = .422 * (1 - k);
  const w = S.weight.v;
  N.ll_weight.scale.setScalar(1 + .75 * w); N.ll_weight.rotation.z = wob('llm', .3); N.ll_lid.rotation.z = wob('llm', .07);
  N.ll_lid.scale.y = 1 - .16 * w; N.ll_weight.position.y = base.ll_weight.p.y - .055 * w;
  N.ll_e1.scale.y = N.ll_e2.scale.y = clamp(1 - .8 * w, .15, 1);
  S.tilt.to = clamp((pointer.x) * .7, -.7, .7);
  N.dd_card.quaternion.copy(base.dd_card.q).premultiply(Q.setFromAxisAngle(Y, S.tilt.v + wob('devdex', .35))).premultiply(Q.setFromAxisAngle(X, wob('devdex', .16)));
  N.ck_card.quaternion.copy(base.ck_card.q).premultiply(Q.setFromAxisAngle(Z, wob('cardkholo', .08)));
  board.cable.to = 0; N.cable.rotation.set(0, board.cable.v * .010, 0); N.cable.position.y = Math.max(0, board.cable.v * .02);
}

// -------------------------------------------------------------- light, lens
const light = { night: new Spring(0, 26, 10), dim: new Spring(1, 60, 15), bright: 1 };
function stepLight(dt) {
  const n = clamp(light.night.step(dt), 0, 1), d = clamp(light.dim.step(dt), 0, 1);
  light.bright = d;
  sun.color.set('#ffe9cf').lerp(new T.Color('#ffcf9c'), n);
  sun.intensity = lerp(3.3, 1.9, n) * d;
  fill.intensity = lerp(.95, .26, n) * d;
  moon.intensity = lerp(0, 1.15, n) * lerp(.28, 1, d);
  scene.environmentIntensity = lerp(.62, .30, n) * lerp(.06, 1, d);
  deskDay.material.opacity = 1 - n;
  deskDay.material.color.setScalar(lerp(.07, 1, d)); deskNight.material.color.setScalar(lerp(.09, 1, d));
}
const view = { focus: null, at: new T.Vector3(0, .1, -.35), zoom: new Spring(1, 46, 13.5), tx: new Spring(0, 46, 13.5), tz: new Spring(-.35, 46, 13.5), px: new Spring(0, 20, 9), py: new Spring(0, 20, 9), shift: new Spring(0, 46, 13.5), rise: new Spring(0, 46, 13.5), shake: 0 };
function stepView(dt, now) {
  const W = innerWidth, H = innerHeight, small = W <= 720;
  const f = view.focus;
  view.tx.to = f ? f.x : 0; view.tz.to = f ? f.z : (small ? 0 : -.35);
  view.zoom.to = f ? f.zoom : 1;
  view.shift.to = f && f.panel && !small ? .17 : 0; view.rise.to = f && f.panel && small ? .23 : 0;
  if (!calm.matches) { view.px.to = pointer.x * .55; view.py.to = pointer.y * .35; }
  Object.values(view).forEach((s) => s instanceof Spring && s.step(dt));
  const asp = W / H, tall = clamp((1.2 - asp) / .7, 0, 1); // tall screens look down more steeply
  const z = view.zoom.v, dist = lerp(17.4, 25, tall), tip = lerp(.722, 1.02, tall);
  const halfW = lerp(4.75, 4.3, tall), halfH = 3.55;
  camera.aspect = asp;
  camera.fov = 2 * T.MathUtils.radToDeg(Math.atan(Math.max(halfH, halfW / asp) / dist));
  const jx = view.shake * Math.sin(now * 91) * .05, jy = view.shake * Math.cos(now * 77) * .05;
  camera.position.set(view.tx.v + view.px.v + jx, .1 + dist * Math.sin(tip) * z - view.py.v + jy, view.tz.v + dist * Math.cos(tip) * z);
  camera.lookAt(view.tx.v + jx, .1 + (f ? .35 * (1 - z) : 0), view.tz.v);
  camera.setViewOffset(W, H, W * view.shift.v, H * view.rise.v, W, H);
  camera.updateProjectionMatrix();
  bounds.x = Math.min(7, dist * Math.tan(T.MathUtils.degToRad(camera.fov / 2)) * asp - .8);
}

// ------------------------------------------------------------------ panels
let panelOpen = null, lastFocus = null;
function open(name, fromUser = true) {
  if (scaring) return;
  if (panelOpen === name) return shut();
  if (panelOpen) leave();
  const pr = PROJECTS[name], k = keys.find((q) => q.name === name);
  panelOpen = name;
  $('#panel-title').textContent = pr.title;
  $('#panel-body').replaceChildren(...pr.build(desk));
  $('#panel').hidden = false; $('#panel').scrollTop = 0;
  document.querySelectorAll('nav button').forEach((b) => b.setAttribute('aria-current', b.dataset.key === name));
  view.focus = { x: k.x, z: k.z, zoom: name === 'hello' ? .72 : .47, panel: true };
  pr.enter?.(desk);
  if (name === 'trustgate') desk.act();
  press(k);
  const [x, z] = name === 'hello' ? [3.05, 1] : [k.x < -1 ? k.x - 1 : k.x - 2, 0];
  if (E.mode === 'stand') hopTo(x, z, { h: 1 });
  if (fromUser) { lastFocus = document.activeElement; $('#panel-title').focus({ preventScroll: true }); }
  history.replaceState(null, '', '#' + name);
}
function leave() { PROJECTS[panelOpen]?.leave?.(desk); }
function shut() {
  if (!panelOpen) return;
  leave(); panelOpen = null; view.focus = null;
  $('#panel').hidden = true;
  document.querySelectorAll('nav button').forEach((b) => b.removeAttribute('aria-current'));
  history.replaceState(null, '', location.pathname + location.search);
  lastFocus?.focus?.({ preventScroll: true });
}
const hint = (t) => { $('#hint').textContent = t; };

// ---------------------------------------------------- home, and what's in it
let scaring = false, frights = 0, teased = 0;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function goHome() {
  standOn(99, 99);
  E.want = null;
  hopTo(HOME.x, HOME.z, { h: 1.5, dur: .6, spin: calm.matches ? 0 : Math.PI * 2, then: settle });
}
function settle() {
  standOn(99, 99);
  E.mode = 'home'; E.pos.set(HOME.x, .2 - .33, HOME.z); E.squash.s = -9;
  snd.thock(.7, 1.2);
  hint('Esc is back where it belongs. All quiet.');
  keys.forEach((k) => setTimeout(() => { k.press.s += 9; }, 60 * Math.hypot(k.x + 3, k.z + 1)));
  const lurk = () => { if (E.mode === 'home') panelOpen ? setTimeout(lurk, 1500) : scare(); };
  setTimeout(lurk, 2300);
}

const D = { y: new Spring(-1.6, 9, 6), lit: 0, lunge: 0, on: false };
async function scare() {
  if (scaring || !esc) return;
  shut();
  scaring = true; frights++; teased = 1;
  document.body.classList.add('scaring');
  // Lights out. Esc has seen this before.
  snd.lampClick();
  light.dim.v = light.dim.to = .05; light.dim.s = 0;
  if (E.mode === 'home') { E.mode = 'stand'; E.pos.y = CAP_TOP; }
  if (E.mode === 'held') drop();
  E.want = null; E.fear = 3;
  setTimeout(() => hopTo(3.05, 1, { h: 1.6, dur: .7 }), 260);
  view.focus = { x: -2.1, z: -.35, zoom: .56 };
  await wait(1000);
  D.on = true; del.visible = true; D.y.v = -1.6; D.y.s = 0; D.y.to = calm.matches ? -.12 : .10;
  snd.rumble(2.7);
  D.lit = 1; await wait(1150);
  D.lit = 0; await wait(110); D.lit = 1; await wait(620);
  D.lit = 0; await wait(110); D.lit = 1; await wait(780);
  if (!calm.matches) {
    D.lunge = .001; snd.shriek(); view.shake = 1.6;
    await wait(1050);
    $('#dark').style.opacity = 1;
    await wait(420);
  } else { D.y.to = -1.7; D.lit = 0; await wait(900); }
  D.on = false; D.lunge = 0; view.shake = 0; del.visible = false;
  view.focus = null; E.fear = 2.6;
  await wait(250);
  snd.lampClick();
  light.dim.to = 1; $('#dark').style.opacity = 0;
  document.body.classList.remove('scaring');
  hint(frights > 1 ? 'You did that on purpose.' : 'That was DEL. Now you know why Esc left.');
  scaring = false;
}
const V = new T.Vector3(), Mx = new T.Matrix4();
function stepDel(dt, now) {
  under.intensity = 0;
  if (!D.on) return;
  D.y.step(dt);
  const face = new T.Vector3(HOME.x, D.y.v, HOME.z);
  if (D.lunge) D.lunge = Math.min(1, D.lunge + dt / .13);
  const u = D.lunge ? 1 - (1 - D.lunge) ** 3 : 0;
  // Close enough that the teeth nearly fill the shorter side of the screen.
  const half = Math.tan(T.MathUtils.degToRad(camera.fov / 2)) * Math.min(1, camera.aspect);
  const reach = clamp(.64 / half, 1.6, 7);
  camera.getWorldDirection(V);
  const eul = new T.Euler(lerp(0, -.44, u), lerp(.25, 0, u) + .06 * Math.sin(now * 2.2) * (1 - u), .1 * u, 'YXZ');
  const c = new T.Vector3(0, .52, .62).applyMatrix4(Mx.makeRotationFromEuler(eul));
  const near = camera.position.clone().addScaledVector(V, reach).sub(c);
  del.position.lerpVectors(face, near, u);
  if (u > .9) del.position.add(V.set(Math.sin(now * 83), Math.cos(now * 71), 0).multiplyScalar(.018));
  del.rotation.copy(eul);
  del.scale.setScalar(lerp(.66, 1, u));
  N.del_jaw.scale.set(lerp(.85, 1.1, u), lerp(.3, 1.35, u), 1);
  N.del_eye_l.scale.y = N.del_eye_r.scale.y = Math.max(.03, D.lit);
  under.position.copy(del.position).add(V.set(.3, lerp(-.1, -.2, u), lerp(1.1, 1.7, u)));
  under.intensity = lerp(1.6, 16, u) * (D.lit || .2);
}

// ------------------------------------------------------------------- input
const ray = new T.Raycaster(), ndc = new T.Vector2(), plane = new T.Plane(new T.Vector3(0, 1, 0), -.6), hold = new T.Plane(new T.Vector3(0, 1, 0), -1.7);
function aim(e) {
  pointer.x = (e.clientX / innerWidth) * 2 - 1; pointer.y = (e.clientY / innerHeight) * 2 - 1;
  ndc.set(pointer.x, -pointer.y); ray.setFromCamera(ndc, camera);
  ray.ray.intersectPlane(plane, pointer.world);
}
// What's under the pointer. Plain boxes, because testing every triangle on every mouse move stalls laptops.
const box = new T.Box3(), hitAt = new T.Vector3();
function pick() {
  let best = {}, near = Infinity;
  const test = (x0, y0, z0, x1, y1, z1, what) => {
    box.min.set(x0, y0, z0); box.max.set(x1, y1, z1);
    if (!ray.ray.intersectBox(box, hitAt)) return;
    const d = hitAt.distanceToSquared(ray.ray.origin);
    if (d < near) { near = d; best = what; }
  };
  const p = E.pos;
  test(p.x - .62, p.y, p.z - .55, p.x + .62, p.y + 1.15, p.z + .6, { esc: true });
  test(-3.42, 0, -1.42, -2.58, .5, -.58, { home: true });
  for (const k of keys) test(k.x - k.w / 2, .1, k.z - .48, k.x + k.w / 2, k.z < -.5 ? 1.1 : .66, k.z + .48, { key: k });
  return best;
}
let moved = null;
canvas.addEventListener('pointermove', (e) => { moved = e; }); // handled once per frame, however fast the mouse reports
function follow(e) {
  aim(e); pointer.seen = true;
  if (E.mode === 'held') {
    const a = new T.Vector3();
    if (ray.ray.intersectPlane(hold, a)) E.grab.set(clamp(a.x, -bounds.x - 1, bounds.x + 1), a.y - .75, clamp(a.z, -4, 5));
    return;
  }
  if (e.pointerType === 'mouse' && !scaring && !panelOpen) { E.want = pointer.world.clone(); E.idle = 0; }
  if (e.pointerType === 'mouse') { const u = pick(); canvas.style.cursor = u.esc ? 'grab' : u.key || u.home ? 'pointer' : 'default'; }
}
canvas.addEventListener('pointerdown', (e) => {
  if (!esc || scaring) return;
  snd.wake(); aim(e);
  const u = pick();
  if (u.esc && E.mode !== 'home') {
    canvas.setPointerCapture(e.pointerId); canvas.classList.add('holding'); canvas.style.cursor = '';
    standOn(99, 99); E.mode = 'held'; E.hop = null; E.grab = E.pos.clone(); E.grab.y += .7; snd.whee();
    hint('Got it. Drop Esc back on its empty switch, top left.');
  } else if (u.home || (u.esc && E.mode === 'home')) scare();
  else if (u.key) { press(u.key); if (PROJECTS[u.key.name]) open(u.key.name); else { shut(); E.want = new T.Vector3(u.key.x, 0, u.key.z); } }
  else { shut(); E.want = pointer.world.clone(); snd.boing(); }
});
function drop() {
  if (E.mode !== 'held') return;
  canvas.classList.remove('holding');
  if (Math.hypot(E.pos.x - HOME.x, E.pos.z - HOME.z) < 1.05 && !scaring) return goHome();
  E.mode = 'fall';
  E.vel.clampLength(0, 13);
}
addEventListener('pointerup', drop);
addEventListener('pointercancel', drop);

addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || !esc || scaring) return;
  snd.wake();
  const ch = e.key.toUpperCase();
  if (e.key === 'Escape') { if (panelOpen) shut(); else if (E.mode === 'stand') { hint('You pressed Esc, so Esc came home.'); goHome(); } return; }
  if (/^[1-6]$/.test(ch)) return open(ORDER[+ch - 1]);
  const arrows = { ARROWLEFT: [-1, 0], ARROWRIGHT: [1, 0], ARROWUP: [0, -1], ARROWDOWN: [0, 1] }[ch];
  if (arrows && !panelOpen) {
    e.preventDefault();
    if (E.mode === 'stand') {
      let [x, z] = perch(E.pos.x + arrows[0] * 1.02, E.pos.z + arrows[1] * 1.02);
      if (Math.hypot(x - E.pos.x, z - E.pos.z) < .1) [x, z] = perch(E.pos.x + arrows[0] * 2.4, E.pos.z + arrows[1] * 2.4);
      E.want = null; pointer.world.set(x + arrows[0], 0, z + arrows[1] + 1); hopTo(x, z);
    }
    return;
  }
  const same = keys.filter((k) => k.char === ch);
  if (same.length && !panelOpen) {
    const k = same.reduce((a, b) => ((a.used || 0) <= (b.used || 0) ? a : b));
    k.used = performance.now(); press(k); E.want = new T.Vector3(k.x, 0, k.z);
  }
});
document.querySelectorAll('nav button').forEach((b) => { b.onclick = () => { snd.wake(); open(b.dataset.key); }; });
$('#close').onclick = shut;
$('#sound').onclick = (e) => {
  const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
  e.currentTarget.setAttribute('aria-pressed', on); snd.wake(); snd.setSound(on); store('sound', on ? 'on' : 'off');
};
$('#lamp').onclick = () => { snd.wake(); snd.lampClick(); setNight(document.documentElement.dataset.light !== 'night', true); };
const store = (k, v) => { try { v === undefined || localStorage.setItem(k, v); return localStorage.getItem(k); } catch { return null; } };
function setNight(n, save) {
  document.documentElement.dataset.light = n ? 'night' : 'day';
  $('#lamp').setAttribute('aria-pressed', n); light.night.to = n ? 1 : 0;
  if (save) store('light', n ? 'night' : 'day');
}
const prefersDark = matchMedia('(prefers-color-scheme: dark)');
setNight(store('light') ? store('light') === 'night' : prefersDark.matches);
light.night.v = light.night.to;
if (store('sound') === 'off') { snd.setSound(false); $('#sound').setAttribute('aria-pressed', false); }

// -------------------------------------------------------------------- loop
function resize() { renderer.setPixelRatio(ratio); renderer.setSize(innerWidth, innerHeight, false); }
addEventListener('resize', resize); resize();
const busy = (s) => Math.abs(s.s) > .04;
let last = performance.now(), slow = 0, warm = 3, ready = 0;
function frame(t) {
  const real = Math.min(.1, (t - last) / 1000); last = t;
  const now = t / 1000;
  if (moved) { follow(moved); moved = null; }
  for (let left = real; left > 0; left -= 1 / 120) {
    const dt = Math.min(left, 1 / 120);
    keys.forEach((k) => { k.press.step(dt); k.tipX.step(dt); k.tipZ.step(dt); });
    stepEsc(dt, now); stepSculptures(dt, now); stepLight(dt); stepView(dt, now);
  }
  keys.forEach((k) => {
    k.node.position.y = k.y - clamp(k.press.v, -.35, 1.22) * TRAVEL;
    k.node.quaternion.copy(k.q).multiply(Q.setFromAxisAngle(X, clamp(k.tipX.v, -.16, .16))).multiply(Q.setFromAxisAngle(Z, clamp(k.tipZ.v, -.16, .16)));
  });
  N.board.position.y = clamp(board.dip.v, -.03, .03); N.board.rotation.set(clamp(board.pitch.v, -.01, .01), 0, clamp(board.roll.v, -.01, .01));
  camera.updateMatrixWorld(); stepDel(real, now);
  // Left alone long enough, Esc goes to look at the switch it ran from.
  if (!teased && E.idle > 9 && !panelOpen && !scaring && E.mode === 'stand') {
    teased = 1; E.fear = 1.4; E.want = null; hopTo(-2, 0, { h: 1 });
    hint('Something’s in the empty switch. Best not to poke it.');
  }
  // Shadows are half the work, so only redraw them while something that casts one is moving.
  renderer.shadowMap.needsUpdate = warm-- > 0 || D.on || E.mode !== 'stand' || E.fear > 0 || busy(E.yaw) || busy(E.squash) || busy(E.armR) || keys.some((k) => busy(k.press)) || Object.values(S).flat().some(busy) || Object.values(WOBBLE).some(busy) || busy(board.cable);
  renderer.render(scene, camera);
  // Give weak graphics chips fewer pixels instead of a slideshow. Resizing is itself a hitch, so never mid-fright.
  slow = scaring ? 0 : lerp(slow, real, .05);
  if (slow > .021 && ratio > .75 && now - ready > 1.5) { ratio = Math.max(.75, ratio * .85); slow = .016; ready = now - .5; resize(); }
  requestAnimationFrame(frame);
}
new GLTFLoader().load('assets/desk.glb', async (g) => {
  adopt(g);
  standOn(3.05, 1);
  // Draw everything once, DEL included, so the first fright doesn't stall while its shaders build.
  del.visible = true; stepView(0, 0); renderer.shadowMap.needsUpdate = true;
  await renderer.compileAsync(scene, camera);
  renderer.render(scene, camera);
  del.visible = false;
  document.body.classList.add('ready');
  if (matchMedia('(pointer: coarse)').matches) hint('Esc got loose. Tap anywhere and it’ll come.');
  const want = location.hash.slice(1);
  if (PROJECTS[want]) setTimeout(() => open(want, false), 500);
  if (want === 'dont') setTimeout(scare, 900);
  requestAnimationFrame((t) => { last = t; ready = t / 1000; warm = 3; frame(t); });
}, undefined, () => { $('#loading').textContent = 'The desk didn’t load. Reload the page to try again.'; });
if (new URLSearchParams(location.search).has('debug')) window.desk = { E, D, S, keys, view, open, shut, scare, goHome, N, light, hopTo, camera, renderer };
