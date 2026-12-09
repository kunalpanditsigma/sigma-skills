// Local preview without the Netlify CLI: serves public/ and routes
// /api/embed-url to the signing function, reading secrets from an env file.
//   node serve-local.mjs <portal-dir> [env-file] [port]
// The embed itself only loads if the env file holds real credentials.
import http from 'node:http';
import { readFileSync, existsSync, statSync } from 'node:fs';
import { join, extname, resolve } from 'node:path';
import { createRequire } from 'node:module';

const [dir = '.', envFile, port = '8888'] = process.argv.slice(2);
const root = resolve(dir);
if (envFile) for (const line of readFileSync(envFile, 'utf8').split('\n')) {
  const m = line.match(/^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$/);
  if (m && !line.trim().startsWith('#')) process.env[m[1]] = m[2].replace(/^["']|["']$/g, '');
}
const fn = createRequire(import.meta.url)(join(root, 'netlify/functions/embed-url/embed-url.js'));
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.json': 'application/json' };

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  if (url.pathname === '/api/embed-url' || url.pathname === '/.netlify/functions/embed-url') {
    const out = await fn.handler({ queryStringParameters: Object.fromEntries(url.searchParams) });
    res.writeHead(out.statusCode, out.headers); return res.end(out.body);
  }
  let file = join(root, 'public', decodeURIComponent(url.pathname));
  if (!file.startsWith(join(root, 'public'))) { res.writeHead(403); return res.end(); }
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, 'index.html');
  if (!existsSync(file)) { res.writeHead(404); return res.end('not found'); }
  res.writeHead(200, { 'Content-Type': TYPES[extname(file)] || 'application/octet-stream' });
  res.end(readFileSync(file));
}).listen(+port, () => console.log(`portal on http://localhost:${port}`));
