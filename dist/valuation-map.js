// Valuation map for the Trading Desk (user's request, 1 Dec 2026): InvestorAce's weekly forward P/E against expected
// revenue growth (valuation-map/latest.json, Yahoo consensus), with the stocks the desk's paper accounts hold drawn
// larger and listed with their quadrant. The data and the medians come from InvestorAce; this page only draws them.
(function (root) {
  'use strict';
  const SOURCE = 'https://raw.githubusercontent.com/Usubillaga/InvestorAce/main/valuation-map/latest.json';
  const X_MIN = 5, X_MAX = 100, Y_MIN = -0.2, Y_MAX = 0.8;
  const W = 1000, H = 660, L = 56, R = 24, T = 30, B = 48, STRIP = 120, PR = W - R - STRIP, SKULL = '\u2620';
  const BANDS = {'STRONG BUY': '#1fbf75', 'BUY': '#1fbf75', 'HOLD POS': '#8fd16a', 'HOLD NEG': '#f0a23b', 'SELL': '#e5484d'};
  const QUADRANTS = {cheap_growing: 'Cheap and growing', pricey_growing: 'Pricey, but growing',
    cheap_slow: 'Cheap for a reason?', pricey_slow: 'Expensive and slow'};

  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
  const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
  const x = pe => L + (Math.log(clamp(pe, X_MIN, X_MAX)) - Math.log(X_MIN)) / (Math.log(X_MAX) - Math.log(X_MIN)) * (PR - L);
  const y = g => T + (Y_MAX - clamp(g, Y_MIN, Y_MAX)) / (Y_MAX - Y_MIN) * (H - T - B);
  const placed = rows => Object.fromEntries(Object.entries(rows || {}).filter(([, r]) => !r.loss && r.pe > 0 && r.growth != null));
  const losses = rows => Object.fromEntries(Object.entries(rows || {}).filter(([, r]) => (r.loss || (r.pe != null && r.pe < 0)) && r.growth != null));
  const estimated = r => !!r.pe_basis || r.growth_period === 'trailing';

  // Symbols the desk holds: both round-2 accounts and the leader legs of the panic and euphoria account.
  function deskHoldings(round2, heat) {
    const out = new Map();
    for (const [account, a] of Object.entries((round2 && round2.accounts) || {}))
      for (const p of a.positions || []) out.set(p.symbol, [...(out.get(p.symbol) || []), 'Round 2 · ' + account]);
    for (const leg of ((heat && heat.position && heat.position.legs) || []))
      if (leg.side === 'leader') out.set(leg.symbol, [...new Set([...(out.get(leg.symbol) || []), 'Panic & euphoria'])]);
    return out;
  }

  // Desk symbols may use a dot (BRK.B) where Yahoo uses a dash (BRK-B).
  const lookup = (rows, sym) => rows[sym] ? sym : rows[sym.replace('.', '-')] ? sym.replace('.', '-') : null;

  function svg(snapshot, held) {
    const rows = placed(snapshot.rows), mpe = snapshot.median_pe, mg = snapshot.median_growth;
    const xm = x(mpe), ym = y(mg);
    const p = [`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Forward P/E against expected revenue growth" class="vm-svg">`,
      `<rect x="${L}" y="${T}" width="${xm - L}" height="${ym - T}" fill="#1fbf75" opacity=".08"/>`,
      `<rect x="${xm}" y="${ym}" width="${PR - xm}" height="${H - B - ym}" fill="#e5484d" opacity=".08"/>`];
    for (const pe of [6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 70, 100])
      p.push(`<line x1="${x(pe)}" y1="${T}" x2="${x(pe)}" y2="${H - B}" stroke="#232a38"/><text x="${x(pe)}" y="${H - B + 16}" class="vm-tick" text-anchor="middle">${pe}x</text>`);
    for (const g of [-0.2, -0.1, 0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8])
      p.push(`<line x1="${L}" y1="${y(g)}" x2="${PR}" y2="${y(g)}" stroke="#232a38"/><text x="${L - 6}" y="${y(g) + 4}" class="vm-tick" text-anchor="end">${g >= 0 ? '+' : ''}${Math.round(g * 100)}%</text>`);
    p.push(`<line x1="${xm}" y1="${T}" x2="${xm}" y2="${H - B}" stroke="#c9d1e3" stroke-width="1.5"/>`,
      `<line x1="${L}" y1="${ym}" x2="${PR}" y2="${ym}" stroke="#c9d1e3" stroke-width="1.5"/>`,
      `<text x="${L + 8}" y="${T + 18}" class="vm-q" fill="#1fbf75">Cheap and growing</text>`,
      `<text x="${PR - 8}" y="${T + 18}" class="vm-q" text-anchor="end">Pricey, but growing</text>`,
      `<text x="${L + 8}" y="${H - B - 10}" class="vm-q">Cheap for a reason?</text>`,
      `<text x="${PR - 8}" y="${H - B - 10}" class="vm-q" fill="#e5484d" text-anchor="end">Expensive and slow</text>`,
      `<text x="${xm + 6}" y="${H - B - 30}" class="vm-tick">median ${mpe.toFixed(1)}x</text>`,
      `<text x="${PR - 8}" y="${ym - 6}" class="vm-tick" text-anchor="end">median ${(mg * 100).toFixed(1)}%</text>`);
    const order = Object.keys(rows).sort((a, b) => held.has(a) - held.has(b));
    for (const sym of order) {
      const r = rows[sym], hi = held.has(sym), col = BANDS[r.band] || '#8a93a6';
      const edge = x(r.pe) > PR - 90;   // labels near the right edge go to the left of the dot
      const out = r.pe > X_MAX || r.pe < X_MIN || r.growth > Y_MAX || r.growth < Y_MIN;
      const tag = sym.split('.')[0] + (r.pe > X_MAX ? ` (${Math.round(r.pe)}x)` : '') +
        (r.growth > Y_MAX || r.growth < Y_MIN ? ` (${r.growth > 0 ? '+' : ''}${Math.round(r.growth * 100)}%)` : '');
      const est = estimated(r);
      const tip = `${sym} ${r.name || ''}: forward P/E ${r.pe.toFixed(1)}x${r.pe_basis ? ' (' + r.pe_basis + ')' : ''}, revenue growth ${(r.growth * 100).toFixed(1)}% (${r.growth_period || '?'}), model ${r.band || 'no score'}` +
        (hi ? ' · held: ' + held.get(sym).join(', ') : '');
      p.push(`<g class="${hi ? 'vm-held' : ''}"><title>${esc(tip)}</title><circle cx="${x(r.pe)}" cy="${y(r.growth)}" r="${hi ? 6.5 : 4}" fill="${est ? 'none' : col}"` +
        ` stroke="${est ? col : hi ? '#fff' : '#10141c'}" stroke-width="${hi || est ? 2 : 1}"${out ? ' stroke-dasharray="2 2"' : ''}/>` +
        `<text x="${edge ? x(r.pe) - 6 : x(r.pe) + 6}" y="${y(r.growth) - 5}" text-anchor="${edge ? 'end' : 'start'}"` +
        ` class="${hi ? 'vm-lbl-held' : 'vm-lbl'}">${esc(tag)}</text></g>`);
    }
    // loss column: a skull at the expected revenue growth, one line each from the top
    p.push(`<rect x="${PR + 6}" y="${T}" width="${STRIP - 6}" height="${H - T - B}" fill="#e5484d" opacity=".07"/>` +
      `<text x="${PR + 6 + (STRIP - 6) / 2}" y="${H - B + 16}" class="vm-tick" fill="#e5484d" text-anchor="middle">Loss ${SKULL}</text>`);
    const lost = Object.entries(losses(snapshot.rows)).sort((a, b) => b[1].growth - a[1].growth);
    let last = null;
    for (const [sym, r] of lost) {
      const yy = last === null ? y(r.growth) : Math.max(y(r.growth), last + 14);
      last = yy;
      const hi = held.has(sym), col = BANDS[r.band] || '#8a93a6';
      const tip = `${sym} ${r.name || ''}: loss-making, revenue growth ${(r.growth * 100).toFixed(1)}%, model ${r.band || 'no score'}` +
        (hi ? ' · held: ' + held.get(sym).join(', ') : '');
      p.push(`<g><title>${esc(tip)}</title><text x="${PR + 14}" y="${yy + 5}" fill="${col}" font-size="${hi ? 17 : 14}" text-anchor="middle">${SKULL}</text>` +
        `<text x="${PR + 24}" y="${yy + 4}" class="${hi ? 'vm-lbl-held' : 'vm-lbl'}">${esc(sym.split('.')[0])} ${r.growth >= 0 ? '+' : ''}${Math.round(r.growth * 100)}%</text></g>`);
    }
    p.push('</svg>');
    return p.join('');
  }

  function heldTable(snapshot, held) {
    const rows = snapshot.rows || {};
    const lines = [...held.keys()].sort().map(sym => {
      const key = lookup(rows, sym), r = key ? rows[key] : null;
      const ok = r && !r.loss && r.pe > 0 && r.growth != null;
      const lossy = r && !ok && (r.loss || r.pe < 0);
      return `<tr><td>${esc(sym)}</td><td>${esc(held.get(sym).join(', '))}</td>` +
        `<td>${ok ? r.pe.toFixed(1) + 'x' + (estimated(r) ? ' *' : '') : lossy ? 'loss ' + SKULL : '—'}</td>` +
        `<td>${r && r.growth != null ? (r.growth * 100).toFixed(1) + '%' : '—'}</td>` +
        `<td>${ok ? QUADRANTS[r.quadrant] || '—' : lossy ? 'Loss-making ' + SKULL : r ? 'no estimate' : 'not in InvestorAce'}</td>` +
        `<td>${esc((r && r.band) || '—')}</td></tr>`;
    });
    return '<table class="vm-table"><thead><tr><th>Symbol</th><th>Held in</th><th>Forward P/E</th><th>Revenue growth</th>' +
      '<th>Quadrant</th><th>Model</th></tr></thead><tbody>' + lines.join('') + '</tbody></table>';
  }

  function heldKeys(snapshot, held) {
    const rows = snapshot.rows || {}, out = new Map();
    for (const [sym, where] of held) { const k = lookup(rows, sym); if (k) out.set(k, where); }
    return out;
  }

  async function mount(el, fetchJson) {
    fetchJson = fetchJson || (u => fetch(u, {cache: 'no-store'}).then(r => { if (!r.ok) throw new Error(u + ' ' + r.status); return r.json(); }));
    const [snap, round2, heat] = await Promise.all([fetchJson(SOURCE), fetchJson('paper-round2.json').catch(() => null),
      fetchJson('heat-account.json').catch(() => null)]);
    const held = deskHoldings(round2, heat);
    el.querySelector('[data-vm="asof"]').textContent = snap.as_of || '?';
    el.querySelector('[data-vm="chart"]').innerHTML = svg(snap, heldKeys(snap, held));
    el.querySelector('[data-vm="held"]').innerHTML = heldTable(snap, held);
  }

  const api = {deskHoldings, svg, heldTable, heldKeys, placed, losses, mount, SOURCE};
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ValuationMap = api;
})(typeof window !== 'undefined' ? window : globalThis);
