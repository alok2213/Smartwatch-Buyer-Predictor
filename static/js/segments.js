(async () => {
  let d;
  try { d = await api('/api/segments'); } catch (e) { showError($('#t-tree').parentElement, e.message); return; }
  const P = palette();
  const actionCls = a => a.split(' ')[0];
  $('#t-tree').innerHTML = `<thead><tr><th>Rule</th><th>Action</th><th class="r">Customers</th><th class="r">Buy rate</th><th class="r">Lift</th><th class="r">Share of all buyers</th></tr></thead><tbody>` +
    d.tree.map(t => `<tr><td style="white-space:normal;min-width:15rem"><a href="/customers?leaf=${t.leaf}">${esc(t.rule)}</a></td><td>${tag(t.action, actionCls(t.action))}</td>
      <td class="r">${fmt.int(t.customers)}</td>
      <td class="r"><span class="bar"><i style="width:${t.buy_rate * 100}%"></i></span>${fmt.pct(t.buy_rate, 0)}</td>
      <td class="r">${fmt.x(t.lift)}</td><td class="r"><span class="bar"><i style="width:${t.share_of_buyers * 100 * 2.5}%;background:var(--c3)"></i></span>${fmt.pct(t.share_of_buyers, 0)}</td></tr>`).join('') + '</tbody>';

  $('#t-km').innerHTML = `<thead><tr><th>Group</th><th class="r">Customers</th><th class="r">Buy rate</th><th class="r">Lift</th><th class="r">Avg age</th><th class="r">Men</th><th class="r">Women</th><th class="r">Unknown</th><th class="r">Visits / yr</th><th class="r">Tenure (yrs)</th><th>Profile</th></tr></thead><tbody>` +
    d.kmeans.map(s => `<tr><td><b>${esc(s.name)}</b></td><td class="r">${fmt.int(s.customers)} <small class="muted">(${fmt.pct(s.share, 0)})</small></td>
      <td class="r"><span class="bar"><i style="width:${s.buy_rate * 100 * 2}%"></i></span>${fmt.pct(s.buy_rate, 0)}</td><td class="r">${fmt.x(s.lift)}</td><td class="r">${s.age.toFixed(0)}</td>
      <td class="r">${fmt.pct(s.pct_male, 0)}</td><td class="r">${fmt.pct(s.pct_female, 0)}</td><td class="r">${fmt.pct(s.pct_unknown, 0)}</td>
      <td class="r">${s.visits12m.toFixed(0)}</td><td class="r">${s.tenure.toFixed(0)}</td><td style="white-space:normal;min-width:16rem" class="muted">${esc(s.note)}</td></tr>`).join('') + '</tbody>';
})();
