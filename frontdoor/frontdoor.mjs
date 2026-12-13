// Helo front door (v3). A small reverse proxy placed in front of one local MCP bridge.
// Only requests to /mcp/<secret> are forwarded; every other path receives a bare 404.
// It listens on the loopback interface only. The bridge and its local /mcp path are unchanged.
// v3: transparent header forwarding (all request and response headers except hop-by-hop).
//     Earlier versions forwarded a hand-picked header list; newer MCP clients check request
//     headers against the body, so a dropped header made the bridge answer 400.
// On a 4xx/5xx the log keeps header names, the protocol version and the first 400 characters
// of both bodies. The secret is never logged (it appears only in the URL path, which is not logged).
// A request body over 1 MiB is answered with 413 and never forwarded. The rest of the upload is discarded
// (not buffered) and the connection is closed; a client that keeps sending past 2 MiB is disconnected.
// Usage: node frontdoor.mjs <listenPort> <upstreamPort> <secretFile> <logFile>
import http from 'node:http';
import { readFileSync, appendFileSync } from 'node:fs';
import { timingSafeEqual } from 'node:crypto';

const [listenPort, upstreamPort, secretFile, logFile] = process.argv.slice(2);
if (!listenPort || !upstreamPort || !secretFile || !logFile) { console.error('usage: frontdoor.mjs <listen> <upstream> <secretFile> <logFile>'); process.exit(2); }
const secret = readFileSync(secretFile, 'utf8').trim();
if (!/^[A-Za-z0-9_-]{40,}$/.test(secret)) { console.error('secret missing or too short'); process.exit(2); }
const want = Buffer.from('/mcp/' + secret);
const MAX_BODY = 1024 * 1024;
const HOP = new Set(['host', 'connection', 'keep-alive', 'proxy-connection', 'transfer-encoding', 'upgrade', 'te', 'trailer', 'content-length']);

function log(o) { try { appendFileSync(logFile, JSON.stringify({ t: new Date().toISOString(), ...o }) + '\n'); } catch {} }
function pathOk(url) {
  const p = Buffer.from(String(url || '').split('?')[0]);
  return p.length === want.length && timingSafeEqual(p, want);
}
function notFound(res) { res.writeHead(404, { 'content-type': 'text/plain', 'cache-control': 'no-store' }); res.end('Not found'); }

const server = http.createServer((req, res) => {
  if (!pathOk(req.url) || !['POST', 'GET', 'DELETE'].includes(req.method)) {
    log({ ok: false, method: req.method, reason: 'path', len: String(req.url || '').length });
    req.resume(); return notFound(res);
  }
  const chunks = []; let n = 0; let aborted = false;
  req.on('data', c => {
    n += c.length;
    if (aborted) { if (n > 2 * MAX_BODY) req.destroy(); return; }
    if (n > MAX_BODY) {
      // Answer 413 at once and discard the rest of the upload instead of destroying the socket,
      // which could drop the 413 before a client still sending its body had read it.
      aborted = true; chunks.length = 0; res.writeHead(413, { connection: 'close' }); res.end();
    } else chunks.push(c);
  });
  req.on('end', () => {
    if (aborted) return;
    const body = Buffer.concat(chunks);
    let rpc = '', tool = '';
    try { const m = JSON.parse(body.toString('utf8') || '{}'); rpc = m.method || ''; tool = (m.params && m.params.name) || ''; } catch {}
    const headers = {};
    for (const [k, v] of Object.entries(req.headers)) if (!HOP.has(k)) headers[k] = v;
    headers['host'] = '127.0.0.1:' + upstreamPort;
    if (body.length) headers['content-length'] = body.length;
    const seen = { pv: req.headers['mcp-protocol-version'] || '', names: Object.keys(req.headers).filter(k => !HOP.has(k)).join(',') };
    const up = http.request({ host: '127.0.0.1', port: Number(upstreamPort), path: '/mcp', method: req.method, headers, timeout: 330000 }, upr => {
      const out = {};
      for (const [k, v] of Object.entries(upr.headers)) if (!HOP.has(k)) out[k] = v;
      res.writeHead(upr.statusCode, out);
      if (upr.statusCode >= 400) {
        const eb = [];
        upr.on('data', c => { eb.push(c); res.write(c); });
        upr.on('end', () => { log({ ok: true, method: req.method, rpc, tool, status: upr.statusCode, seen, reqBody: body.toString('utf8').slice(0, 400), upstreamBody: Buffer.concat(eb).toString('utf8').slice(0, 400) }); res.end(); });
      } else {
        log({ ok: true, method: req.method, rpc, tool, status: upr.statusCode, pv: seen.pv });
        upr.pipe(res);
      }
    });
    up.on('timeout', () => up.destroy(new Error('upstream timeout')));
    up.on('error', e => { log({ ok: false, rpc, tool, reason: 'upstream', err: e.message, seen }); if (!res.headersSent) { res.writeHead(502); res.end(); } else res.end(); });
    up.end(body);
  });
});
server.listen(Number(listenPort), '127.0.0.1', () => { console.log(`front door v3 listening on loopback, forwarding to local /mcp`); log({ ok: true, event: 'start', version: 3 }); });
