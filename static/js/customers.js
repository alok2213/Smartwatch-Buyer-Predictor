const form = $('#f'); let page = 1, sort = 'propensity', dir = 'desc', seq = 0;
// allow deep links such as /customers?leaf=7
new URLSearchParams(location.search).forEach((v, k) => { if (form.elements[k]) form.elements[k].value = v; });

const params = () => { const p = new URLSearchParams(new FormData(form)); [...p.keys()].forEach(k => { if (!p.get(k)) p.delete(k); }); p.set('sort', sort); p.set('dir', dir); return p; };
const cols = [['rid', 'Row', 'rid'], ['id', 'Customer id'], ['gender', 'Gender'], ['age', 'Age', 'age'], ['affluence', 'Affluence', 'affluence'], ['visits3m', 'Visits 3M', 'visits3m'],
  ['loyalty', 'Loyalty'], ['rule', 'Rule'], ['propensity', 'Score', 'propensity'], ['tier', 'Tier'], ['bought', 'Bought']];

async function load() {
  const me = ++seq, p = params(); p.set('page', page);
  $('#export').href = '/export/customers.csv?' + params();
  let d;
  try { d = await api('/api/customers?' + p); } catch (e) { if (me === seq) showError($('.table-wrap'), e.message); return; }
  if (me !== seq) return;
  page = d.page;
  $('#count').textContent = `${fmt.int(d.total)} customers`;
  $('#rate').textContent = d.total ? `${fmt.pct(d.buy_rate)} bought` : '';
  const head = cols.map(([k, l, s]) => s ? `<th data-sort="${s}" class="${['rid', 'age', 'affluence', 'visits3m', 'propensity'].includes(k) ? 'r' : ''}" aria-sort="${sort === s ? (dir === 'asc' ? 'ascending' : 'descending') : 'none'}">${l}${sort === s ? (dir === 'asc' ? ' ▲' : ' ▼') : ''}</th>` : `<th>${l}</th>`).join('');
  const body = d.rows.length ? d.rows.map(r => `<tr><td class="r">${r.rid}</td><td>${r.id}</td><td>${r.gender}</td><td class="r">${r.age_missing ? '~' : ''}${Math.round(r.age)}</td>
    <td class="r">${r.affluence}</td><td class="r">${r.visits3m}</td><td>${r.loyalty}</td><td style="white-space:normal;min-width:13rem">${esc(r.rule)}</td>
    <td class="r"><span class="bar"><i style="width:${r.propensity * 100}%;background:${tierColor(r.tier)}"></i></span>${fmt.pct(r.propensity)}</td><td>${tag(r.tier)}</td><td>${r.bought ? 'Yes' : 'No'}</td></tr>`).join('')
    : `<tr><td colspan="${cols.length}" class="empty">No customers match these filters. Clear a filter to widen the search.</td></tr>`;
  $('#t').innerHTML = `<thead><tr>${head}</tr></thead><tbody>${body}</tbody>`;
  $$('th[data-sort]').forEach(th => th.addEventListener('click', () => { const s = th.dataset.sort; dir = (sort === s && dir === 'desc') ? 'asc' : 'desc'; sort = s; page = 1; load(); }));
  $('#pg').textContent = `Page ${d.page} of ${fmt.int(d.pages)}. A ~ before age means it was estimated.`;
  $('#prev').disabled = d.page <= 1; $('#next').disabled = d.page >= d.pages;
}
form.addEventListener('input', debounce(() => { page = 1; load(); }, 300));
form.addEventListener('submit', e => e.preventDefault());
$('#reset').addEventListener('click', () => { form.reset(); page = 1; load(); });
$('#prev').addEventListener('click', () => { page--; load(); });
$('#next').addEventListener('click', () => { page++; load(); });
load();
