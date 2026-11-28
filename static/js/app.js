/* Shared helpers for every page ------------------------------------------------------- */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const nf = new Intl.NumberFormat('en-IN'), nfUS = new Intl.NumberFormat('en-US');
const fmt = {
  int: n => nf.format(Math.round(n)),
  usd: n => (n < 0 ? '-$' : '$') + nfUS.format(Math.round(Math.abs(n))),
  usd2: n => (n < 0 ? '-$' : '$') + Math.abs(n).toFixed(2),
  pct: (x, d = 1) => (x * 100).toFixed(d) + '%',
  x: n => n.toFixed(1) + 'x',
  compact: n => Math.abs(n) >= 1e6 ? (n / 1e6).toFixed(2).replace(/\.?0+$/, '') + 'M' : Math.abs(n) >= 1e3 ? (n / 1e3).toFixed(0) + 'k' : String(Math.round(n)),
};
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

async function api(url, opts = {}) {
  let res;
  try { res = await fetch(url, opts); } catch (e) { throw new Error('Cannot reach the server. Is it still running?'); }
  let data = null;
  try { data = await res.json(); } catch (e) { /* non-JSON */ }
  if (!res.ok) throw new Error((data && data.error) || `Request failed (${res.status}).`);
  return data;
}
const postJSON = (url, body) => api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

function toast(msg) {
  const t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), 3500);
}
const debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

/* Charts: colours follow the CSS tokens so light/dark both work */
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const palette = () => [css('--c1'), css('--c2'), css('--c3'), css('--c4'), css('--c5')];
function chartDefaults() {
  if (!window.Chart) return;
  Chart.defaults.font.family = css('--font'); Chart.defaults.font.size = 12;
  Chart.defaults.color = css('--muted'); Chart.defaults.borderColor = css('--line');
  Chart.defaults.maintainAspectRatio = false;
  Chart.defaults.plugins.legend.labels.boxWidth = 10;
  Chart.defaults.plugins.tooltip.padding = 9;
}
chartDefaults();
const charts = {};
function mk(id, config) {
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(document.getElementById(id), config);
  return charts[id];
}
const tierColor = t => ({ Prime: css('--t-prime'), Strong: css('--t-strong'), Moderate: css('--t-moderate'), Low: css('--t-low') }[t]);
const tag = (t, cls) => `<span class="tag ${cls || t.split(' ')[0]}">${esc(t)}</span>`;
function showError(el, msg) { el.innerHTML = `<div class="note err" role="alert">${esc(msg)}</div>`; }

/* Shell: theme + mobile menu */
$('#theme')?.addEventListener('click', () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('theme', next); } catch (e) { }
  location.reload();
});
$('#menu')?.addEventListener('click', () => document.body.classList.toggle('menu'));
$('#main')?.addEventListener('click', () => document.body.classList.remove('menu'));
