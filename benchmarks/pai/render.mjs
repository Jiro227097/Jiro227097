// Exercise the checked-in PAI templates and slider handler, without a browser.
// Like any repository test this executes trusted code. No external HTML input.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../../docs/index.html', import.meta.url), 'utf8');
const blocks = new Map();
const scripts = [];
for (const [, attrs, body] of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
  const id = attrs.match(/\bid="([^"]+)"/)?.[1];
  if (id && attrs.includes('type="application/json"')) {
    assert(!blocks.has(id), `Duplicate JSON block: ${id}`);
    blocks.set(id, body);
  }
  if (!attrs.trim() && body.includes('function drawStudy(')) scripts.push(body);
}
assert.equal(scripts.length, 1, 'Expected one PAI renderer');

function render(lang) {
  const nodes = new Map();
  function el(id) {
    if (!nodes.has(id)) nodes.set(id, {
      textContent: blocks.get(id) ?? '', innerHTML: '', querySelectorAll: () => []
    });
    return nodes.get(id);
  }
  const state = { paiView: 0, studyTime: 120, studyScore: 0, studyArm: 0 };
  const context = {
    state, el, document: { getElementById: el }, Blob,
    URL: { createObjectURL: () => 'blob:test' },
    l: (ja, en) => lang === 'ja' ? ja : en,
    txt: (id, value) => { el(id).textContent = value; },
    row: (a, b, c = '') => `<div class="row"><span>${a}</span><b class="${c}">${b}</b></div>`
  };
  runInNewContext(scripts[0], context, { filename: 'docs/index.html#pai' });
  const pages = [];
  for (const [view, field, count] of [[0, 'studyTime', 1], [1, 'studyScore', 4], [2, 'studyArm', 6]]) {
    for (let i = 0; i < count; i++) {
      const index = view === 0 ? 120 : i;
      state.paiView = view;
      state[field] = index;
      el('paiRun').innerHTML = el('copy').innerHTML = '';
      context.drawStudy(view, el('paiRun'));
      const body = el('paiRun').innerHTML;
      const detail = el('copy').innerHTML;
      assert(body && detail, `Empty output for ${lang} ${field}=${index}`);
      const page = { lang, view, index, body, detail };
      if (view === 0) {
        for (const id of ['studyCut', 'cutNote', 'cutChart', 'cutValue']) {
          assert.equal(body.split(`id="${id}"`).length, 2, `Missing or duplicate ${id}`);
        }
        const slider = el('studyCut');
        page.slider = [];
        for (let s = 60; s <= 600; s++) {
          slider.value = String(s);
          el('cutNote').textContent = el('cutChart').innerHTML = '';
          slider.oninput();
          assert.equal(el('cutValue').textContent, s + context.l('秒', ' s'));
          assert(el('cutNote').textContent && el('cutChart').innerHTML, `No slider output at ${s}s`);
          page.slider.push([s, el('cutNote').textContent, el('cutChart').innerHTML]);
        }
      }
      pages.push(page);
    }
  }
  return pages;
}

process.stdout.write(JSON.stringify(['ja', 'en'].flatMap(render)));
