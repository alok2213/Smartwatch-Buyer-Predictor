(async () => {
  let d;
  try { d = await api('/api/model'); } catch (e) { showError($('#kpis'), e.message); return; }
  const m = d.metrics, P = palette();
  $('#kpis').innerHTML = [['Champion', d.champion, 'tuned, refit on all data'], ['ROC-AUC', m['ROC-AUC'].toFixed(3), 'hold-out'], ['PR-AUC', m['PR-AUC'].toFixed(3), 'hold-out'],
    ['KS', m.KS.toFixed(2), 'hold-out'], ['Lift at 10%', fmt.x(m['Lift@10%']), 'hold-out'], ['Gain at 20%', fmt.pct(m['Gain@20%'], 0), 'of buyers']]
    .map(([t, v, s]) => `<div><dt>${t}</dt><dd>${v}<small>${s}</small></dd></div>`).join('');

  const dec = d.deciles;
  mk('c-cal', { type: 'bar',
    data: { labels: dec.map(x => x.decile), datasets: [
      { label: 'Actual', data: dec.map(x => x.actual * 100), backgroundColor: P[0], borderRadius: 3 },
      { label: 'Predicted', type: 'line', data: dec.map(x => x.pred * 100), borderColor: P[1], backgroundColor: P[1], pointRadius: 4, borderWidth: 2 }] },
    options: { plugins: { tooltip: { callbacks: { label: c => `${c.dataset.label}: ${c.parsed.y.toFixed(1)}%` } } },
               scales: { x: { title: { display: true, text: 'Score decile (1 = highest)' }, grid: { display: false } }, y: { beginAtZero: true, ticks: { callback: v => v + '%' } } } } });

  mk('c-roc', { type: 'line',
    data: { datasets: [{ label: 'Model', data: d.roc.fpr.map((x, i) => ({ x, y: d.roc.tpr[i] })), borderColor: P[0], pointRadius: 0, borderWidth: 2.5, parsing: false, fill: false },
                       { label: 'No skill', data: [{ x: 0, y: 0 }, { x: 1, y: 1 }], borderColor: P[4], borderDash: [5, 4], pointRadius: 0, borderWidth: 1.5, parsing: false }] },
    options: { scales: { x: { type: 'linear', min: 0, max: 1, title: { display: true, text: 'False positive rate' } }, y: { min: 0, max: 1, title: { display: true, text: 'True positive rate' } } } } });
  $('#roc-note').textContent = `Out-of-fold AUC ${d.oof_auc.toFixed(3)}`;

  const bars = (id, src, color, fmtv) => mk(id, { type: 'bar',
    data: { labels: src.map(x => x.name), datasets: [{ data: src.map(x => x.value), backgroundColor: color, borderRadius: 3, maxBarThickness: 26 }] },
    options: { indexAxis: 'y', plugins: { legend: { display: false }, tooltip: { callbacks: { label: c => fmtv(c.parsed.x) } } },
               scales: { y: { grid: { display: false } }, x: { beginAtZero: id !== 'c-cv', min: id === 'c-cv' ? 0.82 : undefined } } } });
  bars('c-imp', d.importance, P[2], v => `AUC drops by ${v.toFixed(3)}`);
  bars('c-cv', d.cv_auc, P[0], v => `AUC ${v.toFixed(3)}`);

  $('#t-dec').innerHTML = `<thead><tr><th class="r">Decile</th><th class="r">Customers</th><th class="r">Score range</th><th class="r">Predicted</th><th class="r">Actual</th><th class="r">Buyers captured</th></tr></thead><tbody>` +
    dec.map(x => `<tr><td class="r">${x.decile}</td><td class="r">${fmt.int(x.customers)}</td><td class="r">${fmt.pct(x.lo, 0)} to ${fmt.pct(x.hi, 0)}</td><td class="r">${fmt.pct(x.pred)}</td><td class="r">${fmt.pct(x.actual)}</td><td class="r">${fmt.pct(x.captured, 0)}</td></tr>`).join('') + '</tbody>';
  $('#t-met').innerHTML = '<tbody>' + Object.entries(m).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="r">${v.toFixed(3)}</td></tr>`).join('') +
    Object.entries(d.params).map(([k, v]) => `<tr><td class="muted">${esc(k)}</td><td class="r muted">${esc(v)}</td></tr>`).join('') + '</tbody>';
  $('#feat').innerHTML = d.features.map(f => `<span class="chip" style="cursor:default">${esc(f)}</span>`).join('');
})();
