// Tests for frontdoor/frontdoor.mjs. Node's built-in test runner only; no dependencies.
// Run from the repository root:  node --test --test-reporter=spec frontdoor/tests/frontdoor.test.mjs
//
// Each test starts the real front door as a child process, in front of a stub upstream that
// records what it receives. Everything runs on loopback with random ports, a random secret and a
// temporary directory; nothing outside this machine is contacted.
import { describe, test, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const FRONT_DOOR = fileURLToPath(new URL('../frontdoor.mjs', import.meta.url));
const MIB = 1024 * 1024;
const NL = '\n';

// ---------------------------------------------------------------- helpers

function newSecret(bytes = 32) {
  return randomBytes(bytes).toString('base64url');
}

function freePort() {
  return new Promise((resolve, reject) => {
    const probe = net.createServer();
    probe.on('error', reject);
    probe.listen(0, '127.0.0.1', () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

function makeTempDir() {
  return mkdtempSync(path.join(os.tmpdir(), 'helo-frontdoor-'));
}

function removeDir(dir) {
  rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
}

// A stub upstream: records every request and answers with `respond` (200 "ok" by default).
async function startUpstream() {
  const requests = [];
  const state = {
    respond: (_entry, res) => {
      res.writeHead(200, { 'content-type': 'text/plain' });
      res.end('ok');
    },
  };
  const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      const entry = { method: req.method, url: req.url, headers: req.headers, body: Buffer.concat(chunks) };
      requests.push(entry);
      state.respond(entry, res);
    });
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return {
    port: server.address().port,
    requests,
    respondWith(fn) {
      state.respond = fn;
    },
    reset() {
      requests.length = 0;
    },
    async close() {
      server.closeAllConnections();
      await new Promise((resolve) => server.close(resolve));
    },
  };
}

// Run the front door with `args` and resolve when it exits (for start-up failures).
function runToExit(args, { timeoutMs = 10000 } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(process.execPath, [FRONT_DOOR, ...args], { stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (d) => (stdout += d));
    child.stderr.on('data', (d) => (stderr += d));
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('front door did not exit within ' + timeoutMs + ' ms; stdout=' + stdout));
    }, timeoutMs);
    child.on('exit', (code) => {
      clearTimeout(timer);
      resolve({ code, stdout, stderr });
    });
  });
}

// Start the front door and resolve once it reports that it is listening.
async function startFrontDoor({ dir, secret = newSecret(), secretText, upstreamPort, listenPort } = {}) {
  const port = listenPort ?? (await freePort());
  const secretFile = path.join(dir, 'secret-' + port + '.txt');
  const logFile = path.join(dir, 'frontdoor-' + port + '.log');
  writeFileSync(secretFile, secretText ?? secret + NL);
  const child = spawn(process.execPath, [FRONT_DOOR, String(port), String(upstreamPort), secretFile, logFile], {
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  const output = { stdout: '', stderr: '' };
  child.stdout.on('data', (d) => (output.stdout += d));
  child.stderr.on('data', (d) => (output.stderr += d));
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      child.kill();
      reject(new Error('front door did not start; stdout=' + output.stdout + ' stderr=' + output.stderr));
    }, 10000);
    child.stdout.on('data', () => {
      if (output.stdout.includes('listening')) {
        clearTimeout(timer);
        resolve();
      }
    });
    child.on('exit', (code) => {
      clearTimeout(timer);
      reject(new Error('front door exited with code ' + code + ' before listening; stderr=' + output.stderr));
    });
  });
  return {
    port,
    secret,
    secretFile,
    logFile,
    output,
    path: (suffix = '') => '/mcp/' + secret + suffix,
    log: () => readLog(logFile),
    logText: () => readLogText(logFile),
    async stop() {
      if (child.exitCode !== null) return;
      const exited = new Promise((resolve) => child.on('exit', resolve));
      child.kill();
      await exited;
    },
  };
}

function readLogText(file) {
  try {
    return readFileSync(file, 'utf8');
  } catch {
    return '';
  }
}

function readLog(file) {
  return readLogText(file)
    .split(NL)
    .filter(Boolean)
    .map((line) => JSON.parse(line));
}

// One HTTP request. Resolves { status, headers, body } or { error } (never rejects).
// By default each request uses its own connection (agent: false). Pass a keep-alive agent to behave
// like a real MCP client, which reuses connections.
function request({ port, method = 'GET', path: target = '/', headers = {}, body, chunked = false, agent = false }) {
  return new Promise((resolve) => {
    const finalHeaders = { ...headers };
    if (body !== undefined && !chunked && finalHeaders['content-length'] === undefined) {
      finalHeaders['content-length'] = Buffer.byteLength(body);
    }
    const req = http.request({ host: '127.0.0.1', port, method, path: target, headers: finalHeaders, agent }, (res) => {
      const chunks = [];
      res.on('data', (chunk) => chunks.push(chunk));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, body: Buffer.concat(chunks) }));
      res.on('error', (e) => resolve({ error: e.code || e.message }));
    });
    req.on('error', (e) => resolve({ error: e.code || e.message }));
    if (body !== undefined) req.write(body);
    req.end();
  });
}

function connectOutcome(host, port, timeoutMs = 8000) {
  return new Promise((resolve) => {
    const socket = net.connect({ host, port });
    const timer = setTimeout(() => {
      socket.destroy();
      resolve('TIMEOUT');
    }, timeoutMs);
    socket.on('connect', () => {
      clearTimeout(timer);
      socket.destroy();
      resolve('CONNECTED');
    });
    socket.on('error', (e) => {
      clearTimeout(timer);
      resolve(e.code || e.message);
    });
  });
}

function firstNonLoopbackIPv4() {
  for (const addresses of Object.values(os.networkInterfaces())) {
    for (const a of addresses || []) {
      if (a.family === 'IPv4' && !a.internal) return a.address;
    }
  }
  return null;
}

function flipLastCharacter(secret) {
  const last = secret.at(-1);
  return secret.slice(0, -1) + (last === 'A' ? 'B' : 'A');
}

// ---------------------------------------------------------------- routing

describe('routing: only the secret path is forwarded', () => {
  let dir;
  let upstream;
  let door;

  before(async () => {
    dir = makeTempDir();
    upstream = await startUpstream();
    door = await startFrontDoor({ dir, upstreamPort: upstream.port });
  });
  after(async () => {
    await door.stop();
    await upstream.close();
    removeDir(dir);
  });

  test('forwards the exact secret path to the upstream /mcp path, body intact', async () => {
    upstream.reset();
    const payload = JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' });
    const res = await request({ port: door.port, method: 'POST', path: door.path(), headers: { 'content-type': 'application/json' }, body: payload });
    assert.equal(res.status, 200);
    assert.equal(res.body.toString(), 'ok');
    assert.equal(upstream.requests.length, 1);
    assert.equal(upstream.requests[0].method, 'POST');
    assert.equal(upstream.requests[0].url, '/mcp');
    assert.equal(upstream.requests[0].body.toString(), payload);
  });

  test('forwards GET and DELETE as well', async () => {
    upstream.reset();
    for (const method of ['GET', 'DELETE']) {
      const res = await request({ port: door.port, method, path: door.path() });
      assert.equal(res.status, 200, method);
    }
    assert.deepEqual(upstream.requests.map((r) => r.method), ['GET', 'DELETE']);
  });

  test('answers 404 to any other method and does not forward it', async () => {
    upstream.reset();
    for (const method of ['PUT', 'PATCH', 'HEAD', 'OPTIONS']) {
      const res = await request({ port: door.port, method, path: door.path() });
      assert.equal(res.status, 404, method);
    }
    assert.equal(upstream.requests.length, 0);
  });

  test('answers a bare 404 to every wrong path and does not forward it', async () => {
    upstream.reset();
    const secret = door.secret;
    const encodedFirst = '%' + secret.charCodeAt(0).toString(16).padStart(2, '0');
    const wrongPaths = {
      root: '/',
      'no secret': '/mcp',
      'empty secret': '/mcp/',
      'trailing slash': '/mcp/' + secret + '/',
      'extra character': '/mcp/' + secret + 'x',
      'truncated secret': '/mcp/' + secret.slice(0, -1),
      'same length, one character different': '/mcp/' + flipLastCharacter(secret),
      'wrong prefix case': '/MCP/' + secret,
      'extra leading segment': '/x/mcp/' + secret,
      'doubled slash': '//mcp/' + secret,
      'percent-encoded secret': '/mcp/' + encodedFirst + secret.slice(1),
      'secret without the mcp segment': '/' + secret,
    };
    for (const [name, target] of Object.entries(wrongPaths)) {
      const res = await request({ port: door.port, method: 'POST', path: target, body: '{}' });
      assert.equal(res.status, 404, name);
      assert.equal(res.body.toString(), 'Not found', name);
      assert.equal(res.headers['content-type'], 'text/plain', name);
      assert.equal(res.headers['cache-control'], 'no-store', name);
    }
    assert.equal(upstream.requests.length, 0, 'a wrong path reached the upstream');
  });

  test('accepts a query string on the secret path and does not forward it', async () => {
    upstream.reset();
    const res = await request({ port: door.port, path: door.path('?a=1&b=2') });
    assert.equal(res.status, 200);
    assert.equal(upstream.requests[0].url, '/mcp');
  });
});

// ---------------------------------------------------------------- forwarding

describe('forwarding: headers, status, bodies and the log', () => {
  let dir;
  let upstream;
  let door;

  before(async () => {
    dir = makeTempDir();
    upstream = await startUpstream();
    door = await startFrontDoor({ dir, upstreamPort: upstream.port });
  });
  after(async () => {
    await door.stop();
    await upstream.close();
    removeDir(dir);
  });

  test('forwards request headers except hop-by-hop ones, and rewrites host and content-length', async () => {
    upstream.reset();
    const body = JSON.stringify({ jsonrpc: '2.0', method: 'ping' });
    await request({
      port: door.port,
      method: 'POST',
      path: door.path(),
      headers: {
        'content-type': 'application/json',
        'mcp-protocol-version': '2025-06-18',
        authorization: 'Bearer test-value',
        'x-custom-header': 'custom-value',
        'proxy-connection': 'keep-alive',
        'keep-alive': 'timeout=5',
      },
      body,
    });
    const seen = upstream.requests[0].headers;
    assert.equal(seen['content-type'], 'application/json');
    assert.equal(seen['mcp-protocol-version'], '2025-06-18');
    assert.equal(seen.authorization, 'Bearer test-value');
    assert.equal(seen['x-custom-header'], 'custom-value');
    assert.equal('proxy-connection' in seen, false);
    assert.equal('keep-alive' in seen, false);
    assert.equal(seen.host, '127.0.0.1:' + upstream.port);
    assert.equal(seen['content-length'], String(Buffer.byteLength(body)));
  });

  test('returns the upstream status, headers and body unchanged', async () => {
    upstream.respondWith((_entry, res) => {
      res.writeHead(201, { 'content-type': 'application/json', 'x-from-upstream': 'yes' });
      res.end('{"created":true}');
    });
    const res = await request({ port: door.port, method: 'POST', path: door.path(), body: '{}' });
    assert.equal(res.status, 201);
    assert.equal(res.headers['x-from-upstream'], 'yes');
    assert.equal(res.headers['content-type'], 'application/json');
    assert.equal(res.body.toString(), '{"created":true}');
  });

  test('passes a large response through byte for byte', async () => {
    const payload = Buffer.alloc(300000);
    for (let i = 0; i < payload.length; i++) payload[i] = i % 251;
    upstream.respondWith((_entry, res) => {
      res.writeHead(200, { 'content-type': 'application/octet-stream' });
      res.end(payload);
    });
    const res = await request({ port: door.port, path: door.path() });
    assert.equal(res.status, 200);
    assert.ok(res.body.equals(payload), 'the response body was altered or truncated');
  });

  test('forwards a request with no body', async () => {
    upstream.reset();
    upstream.respondWith((_entry, res) => res.end('ok'));
    await request({ port: door.port, path: door.path() });
    assert.equal(upstream.requests[0].body.length, 0);
  });

  test('a success is logged without any request or response body', async () => {
    upstream.respondWith((_entry, res) => res.end('response-marker-body'));
    const marker = 'request-marker-' + randomBytes(6).toString('hex');
    const before = door.log().length;
    await request({ port: door.port, method: 'POST', path: door.path(), body: JSON.stringify({ method: 'tools/call', params: { name: 'echo', note: marker } }) });
    const entries = door.log().slice(before);
    assert.equal(entries.length, 1);
    assert.equal(entries[0].status, 200);
    assert.equal(entries[0].rpc, 'tools/call');
    assert.equal(entries[0].tool, 'echo');
    assert.ok(!door.logText().includes(marker), 'a request body was logged for a success');
    assert.ok(!door.logText().includes('response-marker-body'), 'a response body was logged for a success');
  });

  test('an upstream error is returned in full but logged cut to 400 characters', async () => {
    const errorBody = 'e'.repeat(1000);
    upstream.respondWith((_entry, res) => {
      res.writeHead(500, { 'content-type': 'text/plain' });
      res.end(errorBody);
    });
    const before = door.log().length;
    const res = await request({
      port: door.port,
      method: 'POST',
      path: door.path(),
      headers: { 'mcp-protocol-version': '2025-06-18', 'x-extra': '1' },
      body: 'r'.repeat(1000),
    });
    assert.equal(res.status, 500);
    assert.equal(res.body.toString(), errorBody);
    const [entry] = door.log().slice(before);
    assert.equal(entry.status, 500);
    assert.equal(entry.upstreamBody.length, 400);
    assert.equal(entry.reqBody.length, 400);
    assert.equal(entry.seen.pv, '2025-06-18');
    assert.match(entry.seen.names, /x-extra/);
  });

  test('a 4xx from the upstream is also logged with truncated bodies', async () => {
    upstream.respondWith((_entry, res) => {
      res.writeHead(400);
      res.end('bad request detail');
    });
    const before = door.log().length;
    const res = await request({ port: door.port, method: 'POST', path: door.path(), body: 'x' });
    assert.equal(res.status, 400);
    const [entry] = door.log().slice(before);
    assert.equal(entry.upstreamBody, 'bad request detail');
  });
});

// ---------------------------------------------------------------- upstream failure

describe('upstream failure', () => {
  let dir;
  let door;
  let deadPort;

  before(async () => {
    dir = makeTempDir();
    deadPort = await freePort(); // nothing listens here
    door = await startFrontDoor({ dir, upstreamPort: deadPort });
  });
  after(async () => {
    await door.stop();
    removeDir(dir);
  });

  test('answers 502 when the upstream is not listening, and logs the reason', async () => {
    const res = await request({ port: door.port, method: 'POST', path: door.path(), body: '{}' });
    assert.equal(res.status, 502);
    const failure = door.log().find((e) => e.reason === 'upstream');
    assert.ok(failure, 'no upstream failure was logged');
    assert.equal(failure.ok, false);
  });

  test('keeps answering after an upstream failure', async () => {
    const res = await request({ port: door.port, path: '/nope' });
    assert.equal(res.status, 404);
  });
});

// ---------------------------------------------------------------- size limit

describe('size limit: 1 MiB', () => {
  // These tests use a keep-alive client on purpose. With a fresh connection per request the
  // front door happened to deliver its 413 every time even before it was fixed; with a reused
  // connection, which is how MCP clients behave, about half the 413s were lost.
  let dir;
  let upstream;
  let door;
  let agent;

  before(async () => {
    dir = makeTempDir();
    agent = new http.Agent({ keepAlive: true });
    upstream = await startUpstream();
    door = await startFrontDoor({ dir, upstreamPort: upstream.port });
  });
  after(async () => {
    agent.destroy();
    await door.stop();
    await upstream.close();
    removeDir(dir);
  });

  test('forwards a body of exactly 1 MiB', async () => {
    upstream.reset();
    const res = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: Buffer.alloc(MIB, 97) });
    assert.equal(res.status, 200);
    assert.equal(upstream.requests.length, 1);
    assert.equal(upstream.requests[0].body.length, MIB);
  });

  test('refuses a body one byte over 1 MiB with 413, every time, and does not forward it', { timeout: 60000 }, async () => {
    upstream.reset();
    const results = [];
    for (let i = 0; i < 25; i++) {
      const res = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: Buffer.alloc(MIB + 1, 97) });
      results.push(res.status ?? res.error);
    }
    assert.deepEqual(results, Array(25).fill(413), 'the 413 was not delivered every time: ' + results.join(','));
    assert.equal(upstream.requests.length, 0, 'an oversized body reached the upstream');
  });

  test('refuses 1.5 MiB with 413 and closes the connection', async () => {
    upstream.reset();
    const res = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: Buffer.alloc(MIB + MIB / 2, 97) });
    assert.equal(res.status, 413);
    assert.equal(res.headers.connection, 'close');
    assert.equal(upstream.requests.length, 0);
  });

  test('refuses an oversized body sent without a content-length', async () => {
    upstream.reset();
    const res = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: Buffer.alloc(MIB + 4096, 97), chunked: true });
    assert.equal(res.status, 413);
    assert.equal(upstream.requests.length, 0);
  });

  test('a much larger upload is never forwarded, and the front door keeps serving', { timeout: 60000 }, async () => {
    upstream.reset();
    const res = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: Buffer.alloc(8 * MIB, 97) });
    // Past 2 MiB the front door stops reading and disconnects, so a client sees either the
    // 413 that was already sent or a closed connection. Both are acceptable; forwarding is not.
    assert.ok(res.status === 413 || res.error, 'unexpected outcome: ' + JSON.stringify({ status: res.status, error: res.error }));
    assert.equal(upstream.requests.length, 0);
    const after = await request({ agent, port: door.port, method: 'POST', path: door.path(), body: '{}' });
    assert.equal(after.status, 200);
  });
});

// ---------------------------------------------------------------- loopback only

describe('loopback only', () => {
  let dir;
  let upstream;
  let door;

  before(async () => {
    dir = makeTempDir();
    upstream = await startUpstream();
    door = await startFrontDoor({ dir, upstreamPort: upstream.port });
  });
  after(async () => {
    await door.stop();
    await upstream.close();
    removeDir(dir);
  });

  test('accepts connections on 127.0.0.1', async () => {
    assert.equal(await connectOutcome('127.0.0.1', door.port), 'CONNECTED');
  });

  test('refuses connections made to this machine\'s non-loopback address', async (t) => {
    const address = firstNonLoopbackIPv4();
    if (!address) {
      if (process.env.HELO_REQUIRE_NONLOOPBACK === '1') {
        assert.fail('no non-loopback IPv4 address is available, and HELO_REQUIRE_NONLOOPBACK=1 forbids skipping this test');
      }
      t.skip('this machine has no non-loopback IPv4 address');
      return;
    }
    // Positive control: a server bound to every interface must be reachable at that address,
    // otherwise a refusal below would prove nothing.
    const control = net.createServer((socket) => socket.destroy());
    await new Promise((resolve) => control.listen(0, '0.0.0.0', resolve));
    try {
      assert.equal(await connectOutcome(address, control.address().port), 'CONNECTED', 'the control server was not reachable at ' + 'the machine address');
    } finally {
      await new Promise((resolve) => control.close(resolve));
    }
    assert.equal(await connectOutcome(address, door.port), 'ECONNREFUSED');
  });
});

// ---------------------------------------------------------------- start-up and the secret

describe('start-up and the secret', () => {
  let dir;
  let upstream;

  before(async () => {
    dir = makeTempDir();
    upstream = await startUpstream();
  });
  after(async () => {
    await upstream.close();
    removeDir(dir);
  });

  test('refuses to start without all four arguments', async () => {
    const result = await runToExit(['1', '2']);
    assert.equal(result.code, 2);
    assert.match(result.stderr, /usage/i);
  });

  test('refuses a secret shorter than 40 characters, without echoing it', async () => {
    const short = newSecret(29).slice(0, 39); // 39 characters
    assert.equal(short.length, 39);
    const file = path.join(dir, 'short.txt');
    writeFileSync(file, short);
    const result = await runToExit(['1', '2', file, path.join(dir, 'short.log')]);
    assert.equal(result.code, 2);
    assert.match(result.stderr, /too short/);
    assert.ok(!(result.stdout + result.stderr).includes(short));
  });

  test('refuses a secret with characters outside A-Z, a-z, 0-9, underscore and hyphen', async () => {
    for (const bad of ['.', '+', '/', '=', ' ', '!']) {
      const secret = newSecret(30).slice(0, 39) + bad + 'a'; // 41 characters including one bad one
      const file = path.join(dir, 'bad.txt');
      writeFileSync(file, secret);
      const result = await runToExit(['1', '2', file, path.join(dir, 'bad.log')]);
      assert.notEqual(result.code, 0, JSON.stringify(bad));
      assert.ok(!(result.stdout + result.stderr).includes(secret), JSON.stringify(bad));
    }
  });

  test('starts with a secret of exactly 40 characters', async () => {
    const secret = newSecret(30); // 40 characters
    assert.equal(secret.length, 40);
    const door = await startFrontDoor({ dir, secret, upstreamPort: upstream.port });
    try {
      const res = await request({ port: door.port, path: door.path() });
      assert.equal(res.status, 200);
    } finally {
      await door.stop();
    }
  });

  test('ignores whitespace around the secret in the file', async () => {
    const secret = newSecret();
    const door = await startFrontDoor({ dir, secret, secretText: '  ' + secret + '\r\n\r\n', upstreamPort: upstream.port });
    try {
      const res = await request({ port: door.port, path: door.path() });
      assert.equal(res.status, 200);
    } finally {
      await door.stop();
    }
  });

  test('fails to start when the secret file does not exist', async () => {
    const result = await runToExit(['1', '2', path.join(dir, 'does-not-exist.txt'), path.join(dir, 'x.log')]);
    assert.notEqual(result.code, 0);
    assert.ok(!result.stdout.includes('listening'));
  });

  test('never writes the secret to its log or its console output', async () => {
    upstream.respondWith((_entry, res) => {
      res.writeHead(500);
      res.end('upstream failure');
    });
    const door = await startFrontDoor({ dir, upstreamPort: upstream.port });
    try {
      await request({ port: door.port, method: 'POST', path: door.path(), body: '{}' }); // upstream 500
      await request({ port: door.port, method: 'PUT', path: door.path() }); // refused method
      await request({ port: door.port, path: '/mcp/' + door.secret + '/extra' }); // wrong path that contains the secret
      await request({ port: door.port, path: '/' }); // root
      upstream.respondWith((_entry, res) => res.end('ok'));
      await request({ port: door.port, path: door.path() }); // success
      const everything = door.logText() + door.output.stdout + door.output.stderr;
      assert.ok(door.logText().length > 0, 'nothing was logged, so this test proved nothing');
      assert.ok(!everything.includes(door.secret), 'the secret appeared in the log or console output');
    } finally {
      await door.stop();
    }
  });

  test('reads the secret once: replacing the file takes effect only after a restart', async () => {
    upstream.respondWith((_entry, res) => res.end('ok'));
    const first = newSecret();
    const second = newSecret();
    const port = await freePort();
    let door = await startFrontDoor({ dir, secret: first, upstreamPort: upstream.port, listenPort: port });
    try {
      writeFileSync(door.secretFile, second + NL);
      assert.equal((await request({ port, path: '/mcp/' + first })).status, 200, 'the running process should still use the old secret');
      assert.equal((await request({ port, path: '/mcp/' + second })).status, 404);
      await door.stop();
      door = await startFrontDoor({ dir, secret: second, upstreamPort: upstream.port, listenPort: port });
      assert.equal((await request({ port, path: '/mcp/' + first })).status, 404, 'the old secret still works after a restart');
      assert.equal((await request({ port, path: '/mcp/' + second })).status, 200);
    } finally {
      await door.stop();
    }
  });
});
