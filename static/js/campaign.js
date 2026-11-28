const form = $('#f');
let seq = 0;
const val = id => $('#' + id).value;

async function run() {
  $('#o-rate').textContent = val('rate') + '%';
  const me = ++seq;
  let r;
  try {
    r = await postJSON('/api/roi', { cost: val('cost'), profit: val('profit'), cap: val('cap'), db_size: val('db'), rate: val('rate') });
  } catch (e) { if (me === seq) showError($('#err'), e.message); return; }
  if (me !== seq) return;
  $('#err').innerHTML = '';
  render(r);
}

function render(r) {
  const m = r.main, i = r.inputs, P = palette();
  $('#kpis').innerHTML = [
    ['Contacts to make', fmt.int(m.contacts), `of ${fmt.int(i.db_size)} customers`, 'brass'],
    ['Expected buyers', fmt.int(m.buyers), `${fmt.pct(m.response)} response`, ''],
    ['Campaign cost', fmt.usd(m.cost), '', ''],
    ['Expected profit', fmt.usd(m.profit), `${fmt.x(m.roi)} return on cost`, ''],
    ['Gain over random', fmt.usd(m.uplift), `random earns ${fmt.usd(m.random_profit)}`, ''],
  ].map(([t, v, s, c]) => `<div><dt>${t}</dt><dd class="${c}">${v}<small>${s}</small></dd></div>`).join('');

  $('#verdict').innerHTML = m.cap_binding
    ? `The <b>${fmt.int(i.cap)}</b> limit is the constraint. ${fmt.int(m.worthwhile_contacts)} customers clear break-even (${fmt.pct(r.breakeven, 2)}), so the limit leaves profitable contacts on the table.`
    : `Stop at about <b>${fmt.int(m.contacts)}</b> contacts. Beyond that every extra contact scores below break-even (${fmt.pct(r.breakeven, 2)}) and loses money, so the ${fmt.int(i.cap)} limit should not be filled.`;

  const c = r.curve, k = c.contacts.map((x, j) => ({ x, y: c.model[j] })), rd = c.contacts.map((x, j) => ({ x, y: c.random[j] }));
  mk('c-curve', {
    type: 'line',
    data: { datasets: [
      { label: 'Contact by model score', data: k, borderColor: P[0], backgroundColor: P[0], pointRadius: 0, borderWidth: 2.5, parsing: false },
      { label: 'Contact at random', data: rd, borderColor: P[4], borderDash: [5, 4], pointRadius: 0, borderWidth: 1.5, parsing: false },
      { label: 'Recommended stop', data: [{ x: m.contacts, y: m.profit }], borderColor: P[1], backgroundColor: P[1], pointRadius: 7, pointStyle: 'rectRot', showLine: false, parsing: false },
    ] },
    options: {
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      plugins: { tooltip: { callbacks: { title: it => fmt.int(it[0].parsed.x) + ' contacts', label: it => `${it.dataset.label}: ${fmt.usd(it.parsed.y)}` } } },
      scales: { x: { type: 'linear', title: { display: true, text: 'Customers contacted' }, ticks: { callback: v => fmt.compact(v) } },
                y: { title: { display: true, text: 'Profit' }, ticks: { callback: v => (v < 0 ? '-' : '') + '$' + fmt.compact(Math.abs(v)) } } },
    },
    plugins: [{ id: 'cap', afterDraw(ch) { // vertical line at the contact limit
      const x = ch.scales.x.getPixelForValue(i.cap), a = ch.chartArea, ctx = ch.ctx;
      if (x < a.left || x > a.right) return;
      ctx.save(); ctx.strokeStyle = css('--bad'); ctx.setLineDash([4, 4]); ctx.beginPath(); ctx.moveTo(x, a.top); ctx.lineTo(x, a.bottom); ctx.stroke();
      ctx.fillStyle = css('--bad'); ctx.fillText('limit', x + 5, a.bottom - 8); ctx.restore(); } }],
  });

  $('#t-sens').innerHTML = `<thead><tr><th>Response</th><th class="r">Contacts</th><th class="r">Profit</th><th class="r">Random</th></tr></thead><tbody>` +
    r.sensitivity.map(s => `<tr${Math.abs(s.rate - i.rate) < 1e-9 ? ' style="font-weight:700"' : ''}><td>${fmt.pct(s.rate, Math.abs(Math.round(s.rate * 100) - s.rate * 100) > 1e-6 ? 1 : 0)}</td><td class="r">${fmt.int(s.contacts)}</td>
      <td class="r">${fmt.usd(s.profit)}</td><td class="r">${fmt.usd(s.random_profit)}</td></tr>`).join('') + '</tbody>';

  const g = r.grid;
  $('#t-grid').innerHTML = `<thead><tr><th>Profit \\ Cost</th>${g.costs.map(c => `<th class="r">$${c}</th>`).join('')}</tr></thead><tbody>` +
    g.profits.map((p, a) => `<tr><td>$${p}</td>${g.values[a].map(v => { const hi = Math.min(1, v / 0.05);
      return `<td class="cell" style="background:color-mix(in srgb, var(--brass) ${Math.round(hi * 55)}%, transparent)">${fmt.pct(v, 2)}</td>`; }).join('')}</tr>`).join('') + '</tbody>';

  $('#t-pilot').innerHTML = `<thead><tr><th class="r">Contacted</th><th class="r">Customers</th><th class="r">Buyers</th><th class="r">Response</th><th class="r">Buyers reached</th><th class="r">Profit</th><th class="r">Random</th><th class="r">Return</th></tr></thead><tbody>` +
    r.pilot.map(p => `<tr><td class="r">${fmt.pct(p.share, 0)}</td><td class="r">${fmt.int(p.contacts)}</td><td class="r">${fmt.int(p.buyers)}</td><td class="r">${fmt.pct(p.response)}</td>
      <td class="r">${fmt.pct(p.captured, 0)}</td><td class="r">${fmt.usd(p.profit)}</td><td class="r">${fmt.usd(p.random)}</td><td class="r">${fmt.x(p.roi)}</td></tr>`).join('') + '</tbody>';
}

form.addEventListener('input', debounce(run, 220));
form.addEventListener('submit', e => { e.preventDefault(); run(); });
run();
