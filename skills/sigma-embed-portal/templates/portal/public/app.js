// Portal front end. Everything about identity lives in the signing function;
// this file only asks it for /api/embed-url?meta=1 (labels) and for a signed
// URL per persona and view.
//
// Deep links: ?persona=<id>&view=<id>&inspect=claims|token|url

const API = '/api/embed-url';
const $ = (id) => document.getElementById(id);
const iframe = $('sigmaEmbed');
const store = {
  get: (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} },
};
const ICONS = {
  chart: '<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  doc: '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h5"/>',
  map: '<path d="m9 4-6 2v14l6-2 6 2 6-2V4l-6 2-6-2Z"/><path d="M9 4v14M15 6v14"/>',
  people: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>',
};
const svg = (name) => `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[name] || ICONS.chart}</svg>`;
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

let meta = null;      // portal description from the server
let last = null;      // last signed response
const state = { persona: null, view: null };

async function init() {
  try {
    const r = await fetch(`${API}?meta=1`, { cache: 'no-store' });
    if (!r.ok) throw new Error('Server returned ' + r.status);
    meta = await r.json();
  } catch (err) { return showError('Could not reach the portal server. ' + err.message); }

  document.title = `${meta.appName} | ${meta.company}`;
  $('brandName').textContent = meta.company;
  $('brandApp').textContent = meta.appName;
  $('sideLabel').textContent = meta.appName;

  const q = new URLSearchParams(location.search);
  const known = (id) => meta.personas.some((p) => p.id === id);
  state.persona = [q.get('persona'), store.get('portal_persona'), meta.defaultPersona].find(known);
  store.set('portal_persona', state.persona);
  state.view = meta.views.some((v) => v.id === q.get('view')) ? q.get('view') : meta.defaultView;

  $('nav').innerHTML = meta.views.map((v) =>
    `<button class="nav-item" data-view="${esc(v.id)}">${svg(v.icon)}<span>${esc(v.label)}</span></button>`).join('');
  document.querySelectorAll('.nav-item').forEach((b) => b.addEventListener('click', () => {
    if (b.dataset.view !== state.view) { state.view = b.dataset.view; loadEmbed(); }
  }));

  await loadEmbed();
  if (q.get('inspect')) openInspector(q.get('inspect'));
}

async function sign() {
  const r = await fetch(`${API}?persona=${encodeURIComponent(state.persona)}&view=${encodeURIComponent(state.view)}`, { cache: 'no-store' });
  const data = await r.json().catch(() => ({}));
  if (!r.ok || data.error) throw new Error(data.error || 'Server returned ' + r.status);
  return data;
}

async function loadEmbed() {
  $('loadingState').hidden = false; $('errorState').hidden = true; iframe.hidden = true;
  try {
    last = await sign();
    state.view = last.view;          // the server may refuse a view this persona can't see
    syncChrome();
    iframe.onload = () => { $('loadingState').hidden = true; iframe.hidden = false; };
    iframe.src = last.url;
    if ($('jwtModal').classList.contains('open')) renderInspector();
  } catch (err) { showError(err.message); }
}

function showError(msg) {
  $('loadingState').hidden = true; $('errorState').hidden = false;
  $('errorMessage').textContent = msg || 'Unable to load the dashboard.';
}
$('retry').addEventListener('click', loadEmbed);

function syncChrome() {
  const p = meta.personas.find((x) => x.id === state.persona);
  $('acctAv').textContent = p.avatar || p.label.slice(0, 2).toUpperCase();
  $('acctAv').dataset.i = meta.personas.indexOf(p) % 4;
  $('acctName').textContent = p.label;
  $('sideName').textContent = last ? last.personaName : '—';
  $('sideRole').textContent = last ? last.personaRole : '';
  $('acctRls').innerHTML = meta.rlsAttribute ? `<span>Row-level security</span><b>user_attributes.${esc(meta.rlsAttribute)}</b>` : '';
  document.querySelectorAll('.nav-item').forEach((b) => {
    b.classList.toggle('active', b.dataset.view === state.view);
    b.hidden = !p.views.includes(b.dataset.view);
  });
  $('acctList').innerHTML = meta.personas.map((x, i) =>
    `<button class="acct-opt${x.id === state.persona ? ' sel' : ''}" role="option" data-id="${esc(x.id)}">
       <span class="acct-av" data-i="${i % 4}">${esc(x.avatar || x.label.slice(0, 2).toUpperCase())}</span>
       <span class="acct-opt-txt"><b>${esc(x.label)}</b><small>${esc(x.role)} · ${esc(x.account_type)}</small></span></button>`).join('');
  $('acctList').querySelectorAll('.acct-opt').forEach((o) => o.addEventListener('click', () => {
    closeAcct();
    if (o.dataset.id === state.persona) return;
    state.persona = o.dataset.id; store.set('portal_persona', state.persona); loadEmbed();
  }));
}

// ---------- persona menu ----------
const acct = $('acct');
function closeAcct() { acct.classList.remove('open'); $('acctBtn').setAttribute('aria-expanded', 'false'); }
$('acctBtn').addEventListener('click', (e) => { e.stopPropagation(); $('acctBtn').setAttribute('aria-expanded', acct.classList.toggle('open')); });
document.addEventListener('click', (e) => { if (!acct.contains(e.target)) closeAcct(); });
$('signOut').addEventListener('click', () => { try { sessionStorage.removeItem('portal_signed_in'); } catch (e) {} location.href = 'login.html'; });

// ---------- JWT inspector ----------
const CLAIM_INFO = {
  sub: 'Embed user identity. Sigma provisions this user the first time it sees the value; the host app passes whoever is signed in.',
  first_name: 'Display name inside Sigma.',
  last_name: 'Display name inside Sigma.',
  account_type: 'What this user can do. A creator type (Pro) can explore, edit and write back; a lighter type keeps drill-down, underlying data and download.',
  teams: 'The Sigma team that holds the grants on the workbook and report. One team serves every persona; row-level security does the rest.',
  iat: 'Issued at.',
  exp: 'Expiry. Required by Sigma, 30 days at most.',
  jti: 'Unique token id. Each token works once, which blocks replay.',
  iss: 'Embed client id that issued the token.',
};
const GROUPS = [['Identity', ['sub', 'first_name', 'last_name']], ['Access', ['account_type', 'teams']], ['Session', ['iat', 'exp', 'jti', 'iss']]];
const PARAM_INFO = {
  ':embed': 'Render in embed mode', ':nodeId': 'Workbook page to open', ':menu_position': 'Sigma toolbar placement',
  ':hide_folder_navigation': 'Hide Sigma folder chrome',
};
const when = (t) => new Date(t * 1000).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
const short = (s, n) => (s = String(s)).length > n + 8 ? s.slice(0, n) + '…' + s.slice(-6) : s;
function claimVal(k, v) {
  if (k === 'iat' || k === 'exp') return `${v}<span class="sub">${when(v)}</span>`;
  if (k === 'teams') return v.map((t) => `<span class="jd-chip">${esc(t)}</span>`).join('') || '<span class="warn">none: the embed will be refused</span>';
  if (k === 'account_type') return `<span class="jd-chip">${esc(v)}</span>`;
  if (k === 'iss' || k === 'jti') return `<span title="${esc(v)}">${esc(short(v, 16))}</span>`;
  return esc(v);
}
function hl(obj) {
  return esc(JSON.stringify(obj, null, 2))
    .replace(/^(\s*)&quot;([^&]+)&quot;:/gm, '$1<span class="k">"$2"</span>:')
    .replace(/: &quot;(.*?)&quot;(,?)$/gm, ': <span class="s">"$1"</span>$2')
    .replace(/: (\d+)(,?)$/gm, ': <span class="n">$1</span>$2');
}
function renderInspector() {
  if (!last) return;
  const { header, payload, token, baseUrl } = last.jwt;
  const view = meta.views.find((v) => v.id === last.view);
  $('mPersona').textContent = last.personaLabel;
  $('mRole').textContent = last.personaRole;
  $('mView').textContent = view ? view.label : last.view;

  const attrs = payload.user_attributes || {};
  const rls = Object.keys(attrs).length ? `<div class="jd-group jd-rls"><div class="jd-group-h">Row-level security</div><div class="jd-rls-body">` +
    Object.entries(attrs).map(([k, v]) => `<div class="jd-rls-kv"><code>user_attributes.${esc(k)}</code><span class="arrow">→</span><span class="jd-rls-val">${esc(v)}</span></div>`).join('') +
    `<p>${Object.values(attrs).includes('ALL') ? 'Sees every row.' : 'Every SQL source filters to this value before the query runs, so pages, exports and the agent see only these rows.'}</p></div></div>` : '';
  $('paneClaims').innerHTML = rls + GROUPS.map(([title, keys]) => `<div class="jd-group"><div class="jd-group-h">${title}</div>` +
    keys.filter((k) => k in payload).map((k) => `<div class="jd-claim"><div class="jd-k">${k}</div><div class="jd-v">${claimVal(k, payload[k])}</div><div class="jd-d">${CLAIM_INFO[k] || ''}</div></div>`).join('') + '</div>').join('');

  const [h, p, s] = token.split('.');
  $('tokStrip').innerHTML = `<span class="h">${h}</span><span class="d">.</span><span class="p">${p}</span><span class="d">.</span><span class="s">${s}</span>`;
  $('tokParts').innerHTML =
    `<div class="jd-part h"><div class="jd-part-h"><span class="tag">Header</span><span>algorithm &amp; key id</span></div><pre>${hl(header)}</pre></div>` +
    `<div class="jd-part p"><div class="jd-part-h"><span class="tag">Payload</span><span>the claims</span></div><pre>${hl(payload)}</pre></div>` +
    `<div class="jd-part s"><div class="jd-part-h"><span class="tag">Signature</span><span>HMAC-SHA256(header.payload, secret)</span></div><pre>${esc(s)}</pre></div>`;

  const params = last.url.split('?')[1].split('&').map((kv) => { const i = kv.indexOf('='); return [kv.slice(0, i), decodeURIComponent(kv.slice(i + 1))]; });
  $('urlParts').innerHTML = `<div class="jd-url-row"><div class="lbl">${last.kind === 'report' ? 'Report' : 'Workbook'}</div><div class="val">${esc(baseUrl)}</div></div>` +
    params.map(([k, v]) => `<div class="jd-url-row"><div class="lbl">${esc(k)}</div><div class="val${k === ':jwt' ? ' tok' : ''}">${esc(v)}` +
      `<span class="what">${esc(PARAM_INFO[k] || (k.startsWith(':') ? '' : 'Control value'))}</span></div></div>`).join('');
}
function openInspector(tab) {
  renderInspector();
  if (tab && document.querySelector(`.jd-tab[data-tab="${tab}"]`)) selectTab(tab);
  $('jwtModal').classList.add('open'); $('jwtModal').setAttribute('aria-hidden', 'false');
}
function closeInspector() { $('jwtModal').classList.remove('open'); $('jwtModal').setAttribute('aria-hidden', 'true'); }
function selectTab(tab) {
  document.querySelectorAll('.jd-tab').forEach((x) => x.classList.toggle('active', x.dataset.tab === tab));
  document.querySelectorAll('.jd-pane').forEach((x) => x.classList.toggle('active', x.dataset.pane === tab));
  document.querySelector('.jd-body').scrollTop = 0;
}
document.querySelectorAll('.jd-tab').forEach((t) => t.addEventListener('click', () => selectTab(t.dataset.tab)));
$('jwtBtn').addEventListener('click', () => openInspector());
document.querySelectorAll('#jwtModal [data-close]').forEach((el) => el.addEventListener('click', closeInspector));
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeInspector(); closeAcct(); } });
function flash(btn, text) { const s = btn.querySelector('span'), old = s.textContent; s.textContent = text; setTimeout(() => { s.textContent = old; }, 1500); }
$('copyUrl').addEventListener('click', async (e) => {
  const btn = e.currentTarget;
  try { await navigator.clipboard.writeText((await sign()).url); flash(btn, 'Copied a fresh URL'); } catch (err) { flash(btn, 'Copy failed'); }
});
$('openUrl').addEventListener('click', async () => {
  const w = window.open('about:blank', '_blank');   // open synchronously so popup blockers allow it
  try { w.location = (await sign()).url; } catch (err) { w.close(); }
});
$('resign').addEventListener('click', loadEmbed);

init();
