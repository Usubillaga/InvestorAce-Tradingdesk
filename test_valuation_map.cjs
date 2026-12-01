const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('./dist/valuation-map.js');

const snap = {as_of: '2026-12-01', median_pe: 20, median_growth: 0.1, rows: {
  ADBE: {pe: 14, growth: 0.09, band: 'HOLD POS', quadrant: 'cheap_slow'},
  AAPL: {pe: 30, growth: 0.06, band: 'HOLD NEG', quadrant: 'pricey_slow'},
  'WKL.AS': {pe: 25, growth: 0.05, band: null, quadrant: 'pricey_slow'},
  'BRK-B': {pe: 22, growth: 0.04, quadrant: 'pricey_slow'},
  TSLA: {pe: 191, growth: 0.15, band: 'SELL', quadrant: 'pricey_growing'},
  LOSS: {pe: null, growth: 0.3}}};

test('holdings come from both round-2 accounts and the leader legs, never the ETF legs', () => {
  const held = vm.deskHoldings({accounts: {score: {positions: [{symbol: 'ADBE'}]}, rules: {positions: [{symbol: 'ADBE'}, {symbol: 'WKL.AS'}]}}},
    {position: {legs: [{side: 'leader', symbol: 'AAPL'}, {side: 'leader', symbol: 'AAPL'}, {side: 'etf', symbol: 'SPY'}]}});
  assert.deepEqual([...held.keys()].sort(), ['AAPL', 'ADBE', 'WKL.AS']);
  assert.deepEqual(held.get('ADBE'), ['Round 2 · score', 'Round 2 · rules']);
  assert.deepEqual(held.get('AAPL'), ['Panic & euphoria']);
  assert.deepEqual([...vm.deskHoldings(null, null).keys()], []);
});

test('held stocks are drawn larger, off-scale values stay readable, unplaced stocks are explained', () => {
  const held = new Map([['ADBE', ['Round 2 · score']], ['BRK.B', ['Panic & euphoria']], ['XYZ', ['Round 2 · rules']], ['LOSS', ['x']]]);
  const keys = vm.heldKeys(snap, held);
  assert.deepEqual([...keys.keys()].sort(), ['ADBE', 'BRK-B', 'LOSS']);   // dot and dash spellings meet
  const svg = vm.svg(snap, keys);
  assert.match(svg, /r="6.5"[^>]*stroke="#fff"/);
  assert.match(svg, /TSLA \(191x\)/);
  assert.doesNotMatch(svg, />LOSS</);
  const table = vm.heldTable(snap, held);
  assert.match(table, /not in InvestorAce/);
  assert.match(table, /not placed \(loss or no estimate\)/);
  assert.match(table, /Cheap for a reason\?/);
});

test('mount fills the page from the InvestorAce source and the desk files', async () => {
  const slots = {};
  const el = {querySelector: s => (slots[s] = slots[s] || {})};
  const seen = [];
  await vm.mount(el, async u => { seen.push(u); if (u === vm.SOURCE) return snap; if (u === 'paper-round2.json') return {accounts: {}}; throw new Error('missing'); });
  assert.equal(seen[0], vm.SOURCE);
  assert.equal(slots['[data-vm="asof"]'].textContent, '2026-12-01');
  assert.match(slots['[data-vm="chart"]'].innerHTML, /<svg/);
});
