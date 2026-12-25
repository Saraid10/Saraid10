// The model arrives as ~250 small meshes. Drawing them one by one is what makes a laptop stutter,
// so everything that moves together is welded into one mesh, with colour and finish stored per vertex.
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const KEEP = new Set(['glass', 'foil']);
const PLASTIC = new Set(['alpha', 'accent', 'base', 'slate', 'violet', 'esc', 'cable', 'del']);

// One small tile of noise gives every surface its grain, smudges and scuffs. It wraps, so it never shows a seam.
const grain = (() => {
  const N = 256, d = new Uint8Array(N * N * 4);
  let seed = 7;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const layer = (cells, octaves) => {
    const out = new Float32Array(N * N);
    let amp = 1, sum = 0;
    for (let o = 0; o < octaves; o++, cells *= 2, amp *= .5) {
      const g = Float32Array.from({ length: cells * cells }, rnd), s = (t) => t * t * (3 - 2 * t);
      sum += amp;
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        const fx = x / N * cells, fy = y / N * cells, ix = fx | 0, iy = fy | 0, u = s(fx - ix), v = s(fy - iy);
        const a = g[iy * cells + ix], b = g[iy * cells + (ix + 1) % cells], c = g[(iy + 1) % cells * cells + ix], e = g[(iy + 1) % cells * cells + (ix + 1) % cells];
        out[y * N + x] += amp * (a + (b - a) * u + (c - a) * v + (a - b - c + e) * u * v);
      }
    }
    return out.map((q) => q / sum);
  };
  const fine = layer(64, 3), blotch = layer(6, 4), speck = layer(48, 1);
  for (let i = 0; i < N * N; i++) { d[i * 4] = fine[i] * 255; d[i * 4 + 1] = blotch[i] * 255; d[i * 4 + 2] = speck[i] * 255; d[i * 4 + 3] = 255; }
  const t = new T.DataTexture(d, N, N);
  t.wrapS = t.wrapT = T.RepeatWrapping; t.generateMipmaps = true; t.anisotropy = 4;
  t.minFilter = T.LinearMipmapLinearFilter; t.magFilter = T.LinearFilter; t.needsUpdate = true;
  return t;
})();

const finish = new T.MeshStandardMaterial({ vertexColors: true });
finish.onBeforeCompile = (s) => {
  s.uniforms.grain = { value: grain };
  s.vertexShader = s.vertexShader
    .replace('#include <common>', '#include <common>\nattribute vec4 finish; attribute vec3 glow; varying vec4 vFinish; varying vec3 vGlow; varying vec3 vAt; varying vec3 vUpAt;')
    .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFinish = finish; vGlow = glow; vAt = position; vUpAt = normal;');
  s.fragmentShader = s.fragmentShader
    .replace('#include <common>', `#include <common>
varying vec4 vFinish; varying vec3 vGlow; varying vec3 vAt; varying vec3 vUpAt;
uniform sampler2D grain;
vec3 grainAt(float scale) {
  vec3 w = pow(abs(normalize(vUpAt)), vec3(5.)); w /= w.x + w.y + w.z;
  vec3 p = vAt * scale + vFinish.w * 7.31;
  return texture2D(grain, p.zy).rgb * w.x + texture2D(grain, p.xz).rgb * w.y + texture2D(grain, p.xy).rgb * w.z;
}
vec3 gFine, gWide;`)
    // vFinish.z says what it's made of: 0 smooth, 1 moulded plastic, 2 painted metal.
    .replace('#include <color_fragment>', `#include <color_fragment>
gFine = grainAt(1.25); gWide = grainAt(.42);
float plastic = step(.5, vFinish.z) * step(vFinish.z, 1.5), metal = step(1.5, vFinish.z);
diffuseColor.rgb *= 1. - (plastic + metal) * .16 * smoothstep(.35, .7, gWide.g);
diffuseColor.rgb *= 1. - plastic * .17 * smoothstep(.86, .93, gFine.b);
float rim = smoothstep(.235, .275, vAt.y) + .7 * smoothstep(-.17, -.20, vAt.y);
float chip = metal * rim * smoothstep(.715, .73, gFine.g * .72 + gWide.g * .34);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.52, .60, .59), chip);`)
    .replace('#include <normal_fragment_maps>', `
float bumpH = (plastic + metal) * (gFine.r * .0016 + gWide.g * .014) - chip * .004;
vec3 sx = dFdx(-vViewPosition), sy = dFdy(-vViewPosition);
vec3 rx = cross(sy, normal), ry = cross(normal, sx);
float area = dot(sx, rx);
vec3 slope = sign(area) * (dFdx(bumpH) * rx + dFdy(bumpH) * ry);
normal = normalize(abs(area) * normal - slope);`)
    .replace('#include <roughnessmap_fragment>', `float roughnessFactor = vFinish.x;
roughnessFactor += (plastic + metal) * (.22 * (gWide.r + gFine.g) - .24);
roughnessFactor -= plastic * .16 * smoothstep(.40, .06, length(vAt.xz)) * smoothstep(.36, .44, vAt.y); // fingers polish the dish
roughnessFactor = clamp(roughnessFactor, .06, 1.);`)
    .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = mix(vFinish.y, 1., chip);')
    .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += vGlow;');
};

function painted(mesh, into) {
  const m = mesh.material, n = mesh.geometry.attributes.position.count;
  let g = new T.BufferGeometry();
  for (const k of ['position', 'normal']) g.setAttribute(k, mesh.geometry.attributes[k].clone());
  g.setIndex(mesh.geometry.index ? mesh.geometry.index.clone() : [...Array(n).keys()]);
  const fill = (size, ...v) => { const a = new Float32Array(n * size); for (let i = 0; i < a.length; i++) a[i] = v[i % size]; return new T.BufferAttribute(a, size); };
  const e = m.emissive.clone().multiplyScalar(m.emissiveIntensity);
  g.setAttribute('color', fill(3, m.color.r, m.color.g, m.color.b));
  const made = m.name === 'case' ? 2 : PLASTIC.has(m.name) ? 1 : 0;
  g.setAttribute('finish', fill(4, m.roughness, m.metalness, made, into.id % 97 / 97));
  g.setAttribute('glow', fill(3, e.r, e.g, e.b));
  return g.applyMatrix4(new T.Matrix4().copy(into.matrixWorld).invert().multiply(mesh.matrixWorld));
}

/** Weld every mesh to its nearest ancestor for which `moves(name)` is true. */
export function weld(root, moves) {
  root.updateMatrixWorld(true);
  const groups = new Map(), gone = [];
  root.traverse((o) => {
    if (!o.isMesh || KEEP.has(o.material.name)) return;
    let a = o;
    while (a !== root && !moves(a.name)) a = a.parent;
    if (!groups.has(a)) groups.set(a, []);
    groups.get(a).push(painted(o, a));
    gone.push([o, a]);
  });
  for (const [a, parts] of groups) {
    const g = mergeGeometries(parts);
    if (a.isMesh) { a.geometry = g; a.material = finish; a.castShadow = a.receiveShadow = true; continue; }
    const m = new T.Mesh(g, finish);
    m.castShadow = m.receiveShadow = true;
    a.add(m);
  }
  for (const [o, a] of gone) if (o !== a && !o.children.length) o.removeFromParent();
    else if (o !== a) { o.geometry = new T.BufferGeometry(); o.visible = true; }
}
