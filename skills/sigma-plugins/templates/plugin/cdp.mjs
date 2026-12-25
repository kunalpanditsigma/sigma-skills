// Real-time headless check: node cdp.mjs <url> <out-prefix> <ms,ms,...>  → screenshots at those times + final document.title
import { spawn } from "node:child_process"; import { writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path";
const [url, out, times] = process.argv.slice(2);
const C = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const ch = spawn(C, ["--headless=new", "--disable-gpu", "--remote-debugging-port=9333", "--window-size=1300,720", "--user-data-dir=" + join(tmpdir(), "sigma-plugin-cdp"), "about:blank"]);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws; for (let i = 0; i < 40; i++) { try { const j = await (await fetch("http://127.0.0.1:9333/json")).json(); const p = j.find(t => t.type === "page"); if (p) { ws = new WebSocket(p.webSocketDebuggerUrl); break; } } catch {} await sleep(250); }
await new Promise(r => ws.onopen = r);
let id = 0; const pend = {}; ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pend[d.id]) { pend[d.id](d.result); delete pend[d.id]; } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
await send("Page.enable"); await send("Emulation.setDeviceMetricsOverride", { width: 1300, height: 720, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url }); const t0 = Date.now();
for (const t of times.split(",").map(Number)) {
  await sleep(Math.max(0, t - (Date.now() - t0)));
  const s = await send("Page.captureScreenshot", { format: "png" }); writeFileSync(`${out}_${t}.png`, Buffer.from(s.data, "base64"));
  const ev = await send("Runtime.evaluate", { expression: "document.title + ' | ' + (document.getElementById('zg')||{}).getAttribute?.('transform')" });
  console.log(t, ev.result.value);
}
ch.kill(); process.exit(0);
