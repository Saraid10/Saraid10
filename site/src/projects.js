// What each key says, and the small thing you can do with it.
import { chime } from './sound.js';

const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  n.append(...kids);
  return n;
};
const p = (...kids) => el('p', {}, ...kids);
const btn = (label, onclick) => el('button', { textContent: label, onclick });
const links = (...pairs) => {
  const d = el('p', { className: 'links' });
  pairs.forEach(([t, href]) => d.append(el('a', { textContent: t, href })));
  return d;
};
const result = (html = '') => { const r = el('p', { className: 'result' }); r.setAttribute('aria-live', 'polite'); r.textContent = html; return r; };
const gh = 'https://github.com/Saraid10/';
const say = (node, head, rest, bad) => {
  node.replaceChildren(el('strong', { textContent: head, className: bad ? 'bad' : '' }), el('br'), rest);
};

export const PROJECTS = {
  trustgate: {
    title: 'TrustGate',
    build(desk) {
      const r = result('Pick something to restock.');
      const order = (head, rest, bad) => { say(r, head, rest, bad); chime(!bad); desk.act('trustgate'); };
      return [
        p('An AI agent can ask to buy something. It never decides the price, who gets paid, or whether the money moves. That’s the coin under the glass: it can look, it can’t touch.'),
        el('div', { className: 'play' },
          btn('Toor dal, 5 kg', () => order('Ready, Rs 780', 'Priced from the catalogue, inside every limit.')),
          btn('Sunflower oil, 15 L', () => order('Needs the owner, Rs 1,850', 'Above the store’s Rs 1,500 auto-limit.')),
          btn('50 packs of carry bags', () => order('Stopped', 'The listing allows five. A supplier hid an order for fifty in the description.', true)),
          btn('Send Rs 20,000 to a stranger', () => order('Nowhere to type that', 'The agent’s tool takes sku, quantity and purpose. There’s no field for an amount or a payee.', true))),
        r,
        links(['Code', gh + 'Trustgate'], ['Shop demo', gh + 'TrustGate-Merchant-Copilot']),
      ];
    },
  },
  cardkholo: {
    title: 'Card Kholo',
    build(desk) {
      const file = el('p', { className: 'file', textContent: 'Shaadi_Card_Priya.pdf…' });
      const r = result('A cousin forwarded you a wedding card.');
      const open = btn('Open the card', () => {
        desk.set('flap', 1);
        setTimeout(() => {
          file.replaceChildren('Shaadi_Card_Priya.pdf', el('span', { className: 'bad', textContent: '.apk' }));
          say(r, 'Dangerous', 'It’s an app wearing a wedding card’s name. Card Kholo tells the family before anyone installs it.', true);
          chime(false);
        }, 550);
        open.disabled = true;
      });
      return [
        p('Checks wedding invitations that arrive over chat, says why one looks wrong, reads the warning aloud and alerts a family member.'),
        file, el('div', { className: 'play' }, open), r, links(['Code', gh + 'card-kholo']),
      ];
    },
    leave(desk) { desk.set('flap', 0); },
  },
  format: {
    title: 'The Format Contract',
    enter(desk) { desk.set('pegs', 0); },
    build(desk) {
      const r = result('How many of the nine held up?');
      const row = el('div', { className: 'play' });
      for (let i = 1; i <= 9; i++) row.append(btn(String(i), () => {
        desk.set('pegs', 1);
        say(r, '4 held, 2 failed, 3 inconclusive', i === 4 ? 'You called it before seeing the data. That’s the entire method.' : `You said ${i}. Guessing first is the point: nobody can quietly change it now.`);
        chime(i === 4);
      }));
      return [
        p('Nine predictions about launch videos, committed before the code that could test them existed. The failures are on the page, one of them as the headline.'),
        row, r, links(['Code and results', gh + 'format-contract']),
      ];
    },
    leave(desk) { desk.set('pegs', 1); },
  },
  alpha: {
    title: 'Adaptive Alpha Lab',
    build(desk) {
      const r = result('Look at that climb. There’s a data leak in it, though.');
      const b = btn('Fix the leak', () => {
        desk.set('wire', 0); b.disabled = true;
        say(r, 'It went flat', 'Do learned market regimes make better trading signals? After honest validation: no convincing evidence.', true);
        chime(false);
      });
      return [
        p('Tests whether learning “market regimes” improves trading signals. Overlapping time folds had made an early result look good, so they were repaired and the weak result was kept.'),
        el('div', { className: 'play' }, b), r,
        p(el('small', { textContent: 'The wire is an illustration, not a chart of real returns.' })),
        links(['Code and paper', gh + 'adaptive-alpha-lab'], ['Live demo', 'https://adaptive-alpha-engine.streamlit.app/']),
      ];
    },
    leave(desk) { desk.set('wire', 1); },
  },
  llm: {
    title: 'LLM Benchmark',
    build(desk) {
      let n = 0;
      const lines = ['Comfortable.', 'Fans are on.', 'It’s warm to the touch.', 'Please stop.'];
      const r = result('How big a model can this laptop hold?');
      return [
        p('Which quantized model should you run on the machine you own? Measured on everyday CPUs and free GPUs instead of data-centre cards.'),
        el('div', { className: 'play' },
          btn('Bigger model', () => { n = Math.min(3, n + 1); desk.set('weight', n / 3); r.textContent = lines[n]; chime(n < 3); }),
          btn('Smaller model', () => { n = Math.max(0, n - 1); desk.set('weight', n / 3); r.textContent = lines[n]; chime(true); })),
        r, links(['Code', gh + 'llm-benchmark-platform'], ['Live demo', 'https://huggingface.co/spaces/Saraid10/llm-benchmark-platform']),
      ];
    },
    leave(desk) { desk.set('weight', 0); },
  },
  devdex: {
    title: 'DevDex Card Studio',
    build() {
      const input = el('input', { id: 'handle', placeholder: 'octocat', autocomplete: 'off', spellcheck: false, maxLength: 39 });
      const go = () => {
        const u = input.value.trim().replace(/^@/, '') || 'octocat';
        if (/^[a-z\d](?:[a-z\d-]{0,38})$/i.test(u)) window.open(`https://devdex-card-studio.onrender.com/?u=${encodeURIComponent(u)}#studio`, '_blank', 'noopener');
        else input.select();
      };
      input.onkeydown = (e) => { e.stopPropagation(); if (e.key === 'Enter') go(); };
      return [
        p('Turns any public GitHub profile into a collectible card, and shows the recipe behind its rarity. Move your mouse to tilt the foil.'),
        el('label', { htmlFor: 'handle', textContent: 'GitHub username' }), input,
        el('div', { className: 'play' }, btn('Make their card', go)),
        p(el('small', { textContent: 'Opens the live studio. It naps when idle, so the first load can take a minute.' })),
        links(['Code', gh + 'devdex-card-studio']),
      ];
    },
  },
  hello: {
    title: 'Say hello',
    build: () => [
      p('I’m Saransh. I study robotics and AI at BIT Bangalore, I’m rated Expert on Codeforces (1806), and I like building things that can’t quietly cheat.'),
      p('Tell me what broke, or what you’d build next.'),
      links(['saransh1025@gmail.com', 'mailto:saransh1025@gmail.com'], ['Everything I’ve made', gh.slice(0, -1) + '?tab=repositories'], ['Codeforces', 'https://codeforces.com/profile/SaranshBaid']),
    ],
  },
};
