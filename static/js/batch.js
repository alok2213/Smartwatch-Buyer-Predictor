const f = $('#f'), drop = $('#drop'), input = $('#file'), out = $('#out');
const setName = () => { $('#fname').textContent = input.files[0] ? input.files[0].name : 'Drop a .csv or .xlsx here, or click to browse'; };
input.addEventListener('change', setName);
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', e => { if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; setName(); } });

f.addEventListener('submit', async e => {
  e.preventDefault();
  if (!input.files[0]) { showError(out, 'Choose a .csv or .xlsx file first.'); return; }
  const btn = $('#go'); btn.disabled = true; btn.innerHTML = '<span class="spin"></span> Scoring';
  try {
    const r = await api('/api/batch', { method: 'POST', body: new FormData(f) });
    render(r);
  } catch (err) { showError(out, err.message); }
  btn.disabled = false; btn.textContent = 'Score file';
});

function render(r) {
  const T = r.tiers, total = r.rows;
  out.innerHTML = `
  <dl class="strip">
    <div><dt>Rows scored</dt><dd>${fmt.int(r.rows)}</dd></div>
    <div><dt>Contact</dt><dd class="brass">${fmt.int(r.recommended)}<small>${fmt.pct(r.recommended / total, 0)} of the list</small></dd></div>
    <div><dt>Expected buyers</dt><dd>${fmt.int(r.expected_buyers)}</dd></div>
    <div><dt>Expected profit</dt><dd>${fmt.usd(r.profit)}<small>cost ${fmt.usd(r.cost)}</small></dd></div>
  </dl>
  <div class="grid g2">
    <section class="panel"><header><h2>Customers by tier</h2></header><div class="chart short"><canvas id="c-t" role="img" aria-label="Customers per tier"></canvas></div></section>
    <section class="panel"><header><h2>Download</h2></header>
      <p class="muted" style="margin-bottom:1rem">Your original columns plus propensity${r.calibrated ? ', adjusted propensity,' : ''} tier, rank, expected profit per contact and a contact recommendation. Sorted best score first.</p>
      <a class="btn brass" href="/download/${r.token}">Download scored file (CSV)</a>
      <p class="hint" style="margin-top:.7rem">Break-even score: ${fmt.pct(r.breakeven, 2)}${r.calibrated ? '' : '. Scores are pilot-calibrated, so almost everyone clears it.'}</p>
    </section>
  </div>
  ${r.notes.length ? `<div class="note" style="margin-bottom:1rem"><b>Assumptions made</b><ul>${r.notes.map(n => `<li>${esc(n)}</li>`).join('')}</ul></div>` : ''}
  <section class="panel"><header><h2>Top of the list</h2><span>First 15 rows</span></header>
    <div class="table-wrap"><table><thead><tr>${r.preview_columns.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
    <tbody>${r.preview.map(row => `<tr>${r.preview_columns.map(c => `<td>${c === 'tier' ? tag(row[c]) : c === 'propensity' ? fmt.pct(row[c]) : esc(row[c] ?? '')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
  </section>`;
  mk('c-t', {
    type: 'bar',
    data: { labels: T.map(t => t.tier), datasets: [{ data: T.map(t => t.customers), backgroundColor: T.map(t => tierColor(t.tier)), borderRadius: 3, maxBarThickness: 56 }] },
    options: { plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => `${fmt.int(c.parsed.y)} customers (${fmt.pct(c.parsed.y / total)})` } } },
               scales: { y: { beginAtZero: true, ticks: { callback: v => fmt.compact(v) } }, x: { grid: { display: false } } } },
  });
}
