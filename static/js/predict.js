/* Dial geometry: v in [0,1] maps left -> top -> right on a semicircle centred at (120,120) */
const CX = 120, CY = 120;
const pt = (v, r) => [CX - r * Math.cos(Math.PI * v), CY - r * Math.sin(Math.PI * v)];
const arc = (v0, v1, r) => { const a = pt(v0, r), b = pt(v1, r); return `M${a[0].toFixed(2)} ${a[1].toFixed(2)} A${r} ${r} 0 0 1 ${b[0].toFixed(2)} ${b[1].toFixed(2)}`; };

function buildDial() {
  const zones = [['Low', 0, CUTS.Moderate], ['Moderate', CUTS.Moderate, CUTS.Strong], ['Strong', CUTS.Strong, CUTS.Prime], ['Prime', CUTS.Prime, 1]];
  let s = zones.map(([t, a, b]) => `<path d="${arc(a, b, 92)}" fill="none" stroke="${tierColor(t)}" stroke-width="12"><title>${t}</title></path>`).join('');
  for (let i = 0; i <= 20; i++) {
    const v = i / 20, major = i % 5 === 0, a = pt(v, major ? 78 : 82), b = pt(v, 86);
    s += `<line class="tick" x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke-width="${major ? 1.6 : .8}"/>`;
    if (major) { const t = pt(v, 68); s += `<text class="sub" x="${t[0]}" y="${t[1] + 2.5}" text-anchor="middle">${i * 5}%</text>`; }
  }
  s += `<g class="needle" id="needle" style="transform:rotate(-90deg)"><path d="M${CX - 2.6} ${CY} L${CX} ${CY - 82} L${CX + 2.6} ${CY}Z" fill="${css('--brass')}"/></g>
        <circle cx="${CX}" cy="${CY}" r="7" fill="${css('--ink')}"/><circle cx="${CX}" cy="${CY}" r="2.5" fill="${css('--brass')}"/>
        <text id="d-val" x="${CX}" y="${CY + 31}" text-anchor="middle" font-size="22" font-weight="700">-</text>
        <text class="sub" x="${CX}" y="${CY + 42}" text-anchor="middle">chance of buying a smartwatch</text>`;
  $('#dial').innerHTML = s;
}
buildDial();

const form = $('#f');
const read = () => {
  const fd = new FormData(form);
  return { gender: fd.get('gender'), age: fd.get('age'), affluence: fd.get('affluence'), visits3m: fd.get('visits3m'), loyalty: fd.get('loyalty') };
};
let seq = 0;
async function run() {
  $('#o-aff').textContent = form.affluence.value; $('#o-vis').textContent = form.visits3m.value;
  const me = ++seq;
  let r;
  try { r = await postJSON('/api/predict', read()); }
  catch (e) { if (me === seq) toast(e.message); return; }
  if (me !== seq) return; // a newer request superseded this one
  render(r);
}

function render(r) {
  $('#needle').style.transform = `rotate(${(r.p - 0.5) * 180}deg)`;
  $('#d-val').textContent = fmt.pct(r.p, r.p < .1 ? 1 : 0);
  $('#v-tier').innerHTML = tag(r.tier);
  $('#v-tier-s').textContent = `${r.tier_desc}; ${fmt.pct(r.tier_buy_rate, 0)} of this tier bought`;
  $('#v-rank').textContent = `Top ${Math.max(1, Math.round((1 - r.percentile) * 100))}%`;
  const ev = r.expected_profit;
  $('#v-ev').innerHTML = `<span class="${ev >= 0 ? 'delta up' : 'delta down'}">${fmt.usd2(ev)}</span>`;
  $('#v-ev-s').textContent = `at pilot response, $${DEFAULTS.profit} per sale, $${DEFAULTS.cost} per contact`;

  const ru = r.rule;
  $('#rule').innerHTML = `<p>${esc(ru.label)}</p>
    <p style="margin:.5rem 0">${tag(ru.action, ru.action.split(' ')[0])}</p>
    <p class="muted">${fmt.int(ru.customers)} pilot customers matched this rule and ${fmt.pct(ru.buy_rate, 0)} of them bought.</p>`;

  $('#whatif').innerHTML = r.what_if.map(w => {
    const d = w.delta * 100, up = d >= 0;
    return `<div class="row" style="justify-content:space-between;margin-bottom:.45rem"><span>${esc(w.label)}</span>
      <b class="num delta ${up ? 'up' : 'down'}" style="flex:none">${up ? '+' : ''}${d.toFixed(1)} pts</b></div>`;
  }).join('');

  const max = Math.max(...r.contributions.map(c => Math.abs(c.logodds)), 0.01);
  $('#contrib').innerHTML = r.contributions.map(c => {
    const w = Math.min(50, Math.abs(c.logodds) / max * 50), up = c.logodds >= 0;
    return `<div class="lbl">${esc(c.label)}<small>${esc(c.value)}</small></div>
      <div class="track"><span class="fill ${up ? 'up' : 'down'}" style="width:${w}%"></span></div>
      <div class="val">x${c.odds_x.toFixed(2)}</div>`;
  }).join('');
  $('#base-note').textContent = `Average customer: ${fmt.pct(r.base_p)}`;
}

form.addEventListener('input', debounce(run, 180));
form.addEventListener('submit', e => { e.preventDefault(); run(); });
$$('.chip').forEach(b => b.addEventListener('click', () => {
  const p = JSON.parse(b.dataset.preset);
  form.querySelector(`input[name=gender][value="${p.gender}"]`).checked = true;
  form.age.value = p.age; form.affluence.value = p.affluence; form.visits3m.value = p.visits3m; form.loyalty.value = p.loyalty;
  run();
}));
run();
