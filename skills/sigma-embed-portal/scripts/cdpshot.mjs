// Screenshot a page in headless Chrome over CDP, with a real-time wait.
//   node cdpshot.mjs <url> <out.png> [waitMs=45000] [width=1600] [height=1000] [js]
// Load the PORTAL, not a signed embed URL: a signed URL opened top-level renders
// blank, and --virtual-time-budget hangs on Sigma. The optional js runs after
// the wait (e.g. "document.getElementById('jwtBtn').click()").
// Set CHROME to override the Chrome path.
import { spawn } from 'node:child_process';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
const [url, out, wait = '45000', W = '1600', H = '1000', js = ''] = process.argv.slice(2);
const port = 9400 + Math.floor(Math.random() * 400);
const chrome = spawn(process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`, `--window-size=${W},${H}`,
   `--user-data-dir=${mkdtempSync(tmpdir() + '/cdp-')}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let target;
for (let i = 0; i < 50 && !target; i++) { await sleep(300); try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const pending = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending[m.id]) { pending[m.id](m.result); delete pending[m.id]; } };
const send = (method, params = {}) => new Promise(r => { pending[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: +W, height: +H, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url });
await sleep(+wait);
if (js) { await send('Runtime.evaluate', { expression: js }); await sleep(1500); }
const { data } = await send('Page.captureScreenshot', { format: 'png' });
writeFileSync(out, Buffer.from(data, 'base64'));
chrome.kill(); process.exit(0);
