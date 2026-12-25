// Checks for the ways this page could break without anyone noticing.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execSync } from 'node:child_process';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { build } from 'esbuild';

const readme = readFileSync('README.md', 'utf8');
const markup = readFileSync('site/index.html', 'utf8');
const source = readFileSync('site/src/projects.js', 'utf8');
const all = (re, s) => [...s.matchAll(re)].map((m) => m[1]);
const art = [...new Set(all(/(?:src|srcset)="([^"]+)"/g, readme))];

test('every picture in the README exists and is light enough to load', () => {
  assert.ok(art.length >= 11);
  for (const f of art) {
    assert.ok(existsSync(f), `${f} is missing`);
    assert.ok(statSync(f).size < 6e6, `${f} is over 6 MB`);
  }
});

test('moving pictures move, loop forever, and have a still twin', () => {
  for (const f of art) {
    const b = readFileSync(f), anim = b.indexOf('ANIM');
    if (f.includes('still')) { assert.equal(anim, -1, `${f} moves`); continue; }
    assert.ok(anim > 0, `${f} is not animated`);
    assert.equal(b.readUInt16LE(anim + 12), 0, `${f} stops after a while`);
  }
  assert.equal(all(/(prefers-reduced-motion)/g, readme).length, 3);
});

test('nothing in the README is something GitHub strips', () => {
  assert.doesNotMatch(readme, /<(script|style|iframe|object|form|video)\b|\sstyle=/i);
});

test('every image sits in <picture>, or GitHub wraps it in a link to itself', () => {
  assert.doesNotMatch(readme.replace(/<picture>[\s\S]*?<\/picture>/g, ''), /<img/);
});

test('no paragraph has a line starting with <source>, which ends it and strips the dark version', () => {
  for (const block of readme.split(/\n\s*\n/)) {
    if (!/^<(details|br|p|div|summary)\b/.test(block)) assert.doesNotMatch(block, /^\s*<source/m);
  }
});

test('every image is described', () => {
  for (const tag of readme.match(/<img[^>]*>/g)) assert.match(tag, /alt="[^"]{40,}"/, tag);
});

test('the drawers share a name, so opening one closes the last', () => {
  const drawers = readme.match(/<details[^>]*>/g);
  assert.equal(drawers.length, 7);
  assert.ok(drawers.every((d) => d === '<details name="desk">'));
  assert.equal(readme.match(/<\/details>/g).length, 7);
});

test('links into the live desk open a panel that exists', () => {
  const known = [...all(/^ {2}(\w+): \{$/gm, source), 'dont'];
  const used = all(/Saraid10\.?\w*\/#(\w+)/gi, readme);
  assert.equal(used.length, 7 - 1);
  for (const h of used) assert.ok(known.includes(h), `#${h}`);
  for (const k of all(/data-key="(\w+)"/g, markup)) assert.ok(known.includes(k), k);
});

test('the live page has every file it asks for', () => {
  const main = readFileSync('site/src/main.js', 'utf8');
  const wanted = [...all(/'(assets\/[^']+)'/g, main), ...all(/url\((assets\/[^)]+)\)/g, readFileSync('site/style.css', 'utf8'))];
  assert.ok(wanted.length >= 6);
  for (const f of [...wanted, 'app.js', 'style.css']) assert.ok(existsSync(`site/${f}`), f);
});

test('every part the code moves is in the model', () => {
  const main = readFileSync('site/src/main.js', 'utf8');
  const glb = readFileSync('site/assets/desk.glb');
  const names = new Set(JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12))).nodes.map((n) => n.name));
  const wanted = new Set(all(/\bN\.(\w+)/g, main));
  assert.ok(wanted.size > 20);
  for (const n of wanted) assert.ok(names.has(n), `${n} is not in desk.glb`);
});

test('the published bundle matches its source', async () => {
  const { outputFiles } = await build({
    entryPoints: ['site/src/main.js'], bundle: true, minify: true, format: 'esm',
    target: 'es2022', legalComments: 'eof', write: false,
  });
  assert.ok(Buffer.from(outputFiles[0].contents).equals(readFileSync('site/app.js')), 'run npm run build');
});

test('no tool signatures in the repository', () => {
  const banned = [['co-authored', '-by: cl'], ['generated ', 'with ['], ['anthro', 'pic']].map((p) => p.join(''));
  for (const f of execSync('git ls-files', { encoding: 'utf8' }).trim().split('\n')) {
    if (/\.(webp|jpg|glb|woff2|ttf)$/.test(f) || !existsSync(f)) continue;
    const t = readFileSync(f, 'utf8').toLowerCase();
    for (const b of banned) assert.ok(!t.includes(b), `${f}: ${b}`);
  }
});
