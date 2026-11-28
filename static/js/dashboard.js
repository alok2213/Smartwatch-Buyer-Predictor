(async () => {
  let d;
  try { d = await api('/api/overview'); } catch (e) { showError($('#kpis'), e.message); return; }
  const k = d.kpis;
  $('#kpis').innerHTML = [
    ['Pilot customers', fmt.int(k.customers), `${fmt.int(k.unique_ids)} distinct ids`, ''],
    ['Bought a watch', fmt.pct(k.buy_rate), `${fmt.int(k.buyers)} buyers`, 'brass'],
    ['Model AUC', k.auc.toFixed(3), `${k.champion}, hold-out`, ''],
    ['Top 10% lift', fmt.x(k.lift10), 'buyers vs average', ''],
    ['Top 20% reach', fmt.pct(k.gain20, 0), 'of all buyers', ''],
    ['Break-even response', fmt.pct(k.breakeven), '$1.80 / $112', ''],
  ].map(([t, v, s, c]) => `<div><dt>${t}</dt><dd class="${c}">${v}<small>${s}</small></dd></div>`).join('');

  const base = k.buy_rate, P = palette();
  const rateChart = (id, src, color, horizontal = false) => mk(id, {
    type: 'bar',
    data: { labels: src.labels, datasets: [{ data: src.rate.map(v => v * 100), backgroundColor: color, borderRadius: 3, maxBarThickness: 46 }] },
    options: {
      indexAxis: horizontal ? 'y' : 'x',
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: c => `${c.parsed[horizontal ? 'x' : 'y'].toFixed(1)}% buy rate (${fmt.int(src.n[c.dataIndex])} customers)` } },
      },
      scales: { [horizontal ? 'x' : 'y']: { beginAtZero: true, ticks: { callback: v => v + '%' }, grid: { color: css('--line') } },
                [horizontal ? 'y' : 'x']: { grid: { display: false } } },
    },
    plugins: [{ id: 'base', afterDraw(ch) { // dashed line at the overall buy rate
      const ax = ch.scales[horizontal ? 'x' : 'y'], a = ch.chartArea, v = ax.getPixelForValue(base * 100), c = ch.ctx;
      c.save(); c.strokeStyle = css('--brass'); c.setLineDash([5, 4]); c.lineWidth = 1.5; c.beginPath();
      horizontal ? (c.moveTo(v, a.top), c.lineTo(v, a.bottom)) : (c.moveTo(a.left, v), c.lineTo(a.right, v)); c.stroke(); c.restore(); } }],
  });
  rateChart('c-age', d.age, P[0]);
  rateChart('c-gender', d.gender, P[2]);
  rateChart('c-affl', d.affluence, P[0]);
  rateChart('c-visits', d.visits, P[0]);
  rateChart('c-loyal', d.loyalty, P[4]);

  mk('c-gain', {
    type: 'line',
    data: {
      labels: d.gain.x.map(x => Math.round(x * 100) + '%'),
      datasets: [
        { label: 'Contact by model score', data: d.gain.y.map(v => v * 100), borderColor: P[0], backgroundColor: P[0], pointRadius: 0, borderWidth: 2.5, tension: .15 },
        { label: 'Contact at random', data: d.gain.x.map(x => x * 100), borderColor: P[4], borderDash: [5, 4], pointRadius: 0, borderWidth: 1.5 },
      ],
    },
    options: {
      interaction: { mode: 'index', intersect: false },
      plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${c.parsed.y.toFixed(0)}% of buyers` } } },
      scales: { x: { title: { display: true, text: 'Share of customers contacted' }, ticks: { maxTicksLimit: 11 } },
                y: { title: { display: true, text: 'Share of buyers reached' }, ticks: { callback: v => v + '%' }, min: 0, max: 100 } },
    },
  });

  $('#t-tiers').innerHTML = `<thead><tr><th>Tier</th><th class="r">Customers</th><th class="r">Buy rate</th><th class="r">Lift</th></tr></thead><tbody>` +
    d.tiers.map(t => `<tr><td>${tag(t.tier)}<br><small class="muted">${t.desc}</small></td><td class="r">${fmt.int(t.customers)}</td>
      <td class="r"><span class="bar"><i style="width:${t.buy_rate * 100}%;background:${tierColor(t.tier)}"></i></span>${fmt.pct(t.buy_rate)}</td>
      <td class="r">${fmt.x(t.lift)}</td></tr>`).join('') + '</tbody>';
})();
