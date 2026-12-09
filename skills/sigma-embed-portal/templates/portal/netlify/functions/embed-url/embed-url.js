// Signs a Sigma embed JWT for the chosen persona and view, and returns the
// signed URL plus a decoded copy for the portal's JWT inspector.
//
//   GET /api/embed-url?persona=<id>&view=<id>  -> { url, jwt, ... }
//   GET /api/embed-url?meta=1                  -> personas + views for the UI
//
// No npm dependencies: HS256 is an HMAC, and Node's crypto does it.
// Secrets come from Netlify environment variables, never from the browser:
//   CLIENT_ID, EMBED_SECRET, EMBED_URL (workbook), REPORT_URL (optional),
//   EMBED_TEAMS (comma-separated team names), SESSION_LENGTH (seconds).

const crypto = require('crypto');
const cfg = require('./config');

// Used only for VIEWS[].minAccount. Add your org's custom account types here;
// an unknown type ranks 0 and sees only views without minAccount.
const RANK = { Viewer: 0, Lite: 1, Essential: 1, Explorer: 1, Pro: 2, Creator: 2 };
const MAX_SESSION = 2592000;               // Sigma's ceiling: 30 days

const b64url = (buf) => Buffer.from(buf).toString('base64')
  .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');

function sign(header, payload, secret) {
  const body = `${b64url(JSON.stringify(header))}.${b64url(JSON.stringify(payload))}`;
  const sig = crypto.createHmac('sha256', secret).update(body).digest();
  return `${body}.${b64url(sig)}`;
}

function allowed(view, persona) {
  const need = view.minAccount ? RANK[view.minAccount] ?? 2 : 0;
  return (RANK[persona.account_type] ?? 0) >= need;
}

const json = (statusCode, body) => ({
  statusCode,
  headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' },
  body: JSON.stringify(body),
});

exports.handler = async function (event) {
  const q = event.queryStringParameters || {};

  // Public description of the portal: labels only, no identities or secrets.
  if (q.meta) {
    return json(200, {
      company: cfg.company, appName: cfg.appName, rlsAttribute: cfg.rlsAttribute,
      defaultPersona: cfg.defaultPersona, defaultView: cfg.defaultView,
      personas: Object.entries(cfg.PERSONAS).map(([id, p]) => ({
        id, label: p.label, role: p.role, avatar: p.avatar, account_type: p.account_type,
        views: Object.keys(cfg.VIEWS).filter((v) => allowed(cfg.VIEWS[v], p)),
      })),
      views: Object.entries(cfg.VIEWS).map(([id, v]) => ({ id, label: v.label, icon: v.icon })),
    });
  }

  try {
    const { CLIENT_ID, EMBED_SECRET, EMBED_URL, REPORT_URL } = process.env;
    if (!CLIENT_ID || !EMBED_SECRET || !EMBED_URL) return json(500, { error: 'Portal is missing CLIENT_ID, EMBED_SECRET or EMBED_URL' });

    const key = cfg.PERSONAS[q.persona] ? q.persona : cfg.defaultPersona;
    const p = cfg.PERSONAS[key];
    let view = cfg.VIEWS[q.view] ? q.view : cfg.defaultView;
    if (!allowed(cfg.VIEWS[view], p)) view = cfg.defaultView;   // enforce here, not just by hiding nav items
    const v = cfg.VIEWS[view];
    if (v.report && !REPORT_URL) return json(500, { error: 'REPORT_URL is not set' });

    const now = Math.floor(Date.now() / 1000);
    const sessionLength = Math.min(parseInt(process.env.SESSION_LENGTH, 10) || 3600, MAX_SESSION);
    const payload = {
      sub: p.sub,
      iss: CLIENT_ID,
      jti: crypto.randomUUID(),
      iat: now,
      exp: now + sessionLength,
      account_type: p.account_type,
      teams: (process.env.EMBED_TEAMS || '').split(',').map((t) => t.trim()).filter(Boolean),
      first_name: p.first_name,
      last_name: p.last_name,
    };
    if (p.user_attributes && Object.keys(p.user_attributes).length) payload.user_attributes = p.user_attributes;

    const header = { alg: 'HS256', typ: 'JWT', kid: CLIENT_ID };   // kid is required
    const token = sign(header, payload, EMBED_SECRET);

    const base = (v.report ? REPORT_URL : EMBED_URL).split('?')[0];
    const params = [[':jwt', token], [':embed', 'true']];
    if (v.report) {
      params.push([':menu_position', 'bottom']);
    } else {
      if (v.page) params.push([':nodeId', v.page]);
      params.push([':menu_position', cfg.menuPosition || 'none']);
    }
    params.push([':hide_folder_navigation', 'true']);
    if (!v.report) for (const [k, val] of Object.entries(p.controls || {})) params.push([k, val]);
    const url = `${base}?${params.map(([k, val]) => `${k}=${k === ':jwt' ? val : encodeURIComponent(val)}`).join('&')}`;

    return json(200, {
      url, expiresIn: sessionLength, persona: key, view, kind: v.report ? 'report' : 'workbook',
      personaLabel: p.label, personaRole: p.role, personaName: `${p.first_name} ${p.last_name}`,
      jwt: { header, payload, token, baseUrl: base },
    });
  } catch (err) {
    console.error(err);
    return json(500, { error: 'Failed to generate embed URL' });
  }
};
