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
  rooms: {
    title: 'Separate Rooms',
    enter(desk) { desk.ring(); },
    build(desk) {
      // Two quotes from the game's own demo round.
      const quotes = [
        { line: 1, ask: 'She tells you: “Your partner says a taxi.”', lie: false, why: 'Your partner did say a taxi. She hadn’t started lying yet.' },
        { line: -1, ask: 'Now she tells your partner: “Your partner told me the bar.”', lie: true, why: 'You said the stage. She made it up, and your partner is about to change their story.' },
      ];
      let n = 0;
      const ask = el('p', { textContent: quotes[0].ask }), r = result('Do you believe her?');
      desk.set('line', quotes[0].line);
      const guess = (lie) => {
        const q = quotes[n];
        say(r, `${lie === q.lie ? 'You read her right' : 'She got you'}. That was ${q.lie ? 'a lie' : 'true'}`, q.why, lie !== q.lie);
        chime(lie === q.lie);
        n = (n + 1) % quotes.length;
        yes.disabled = no.disabled = true;
        next.hidden = false;
      };
      const yes = btn('Believe her', () => guess(false)), no = btn('Call it a lie', () => guess(true));
      const next = btn('Next call', () => {
        ask.textContent = quotes[n].ask; r.textContent = 'Do you believe her?';
        desk.set('line', quotes[n].line); desk.ring();
        yes.disabled = no.disabled = false; next.hidden = true; yes.focus();
      });
      next.hidden = true;
      return [
        p('A phone game. Two friends ring the same number and get the same AI detective, at the same time, in separate rooms. She quotes each of you to the other, and some of it she made up.'),
        ask, el('div', { className: 'play' }, yes, no, next), r,
        p(el('small', { textContent: 'Built for the Twilio Voice AI Hackathon. The code is private for now.' })),
      ];
    },
    leave(desk) { desk.set('line', 0); },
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
  lucky: {
    title: 'Lucky or Good?',
    build(desk) {
      let tries = 0, best = 0;
      const r = result('Every strategy in here is pure noise. Find a good one anyway.');
      const roll = (n) => {
        for (let i = 0; i < n; i++) best = Math.max(best, Math.random());
        tries += n;
        const luck = Math.round(100 * (1 - best ** tries)); // the chance that this many no-skill tries does at least this well
        say(r, `Your best beats ${Math.min(99.9, best * 100).toFixed(1)}% of them`,
          tries === 1 ? 'One try, one result. Now keep going until it looks brilliant.' : `You tried ${tries}. With that many goes, luck alone does this well ${luck < 1 ? 'less than 1' : luck}% of the time.`);
        chime(true); desk.act('lucky');
      };
      return [
        p('Try enough trading strategies and one will look like genius by accident. This grades a backtest after counting every version you tried.'),
        el('div', { className: 'play' }, btn('Try a strategy', () => roll(1)), btn('Try 20 more', () => roll(20))), r,
        p(el('small', { textContent: 'The real grades come from Embargo, the engine I wrote behind it.' })),
        links(['Play it', 'https://lucky-or-good.pages.dev/play/'], ['Grade your own backtest', 'https://lucky-or-good.pages.dev/check/'], ['How it grades', 'https://lucky-or-good.pages.dev/methods/']),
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
