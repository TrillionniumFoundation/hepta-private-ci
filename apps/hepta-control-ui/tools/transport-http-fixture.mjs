import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { performance } from 'node:perf_hooks';
import { once } from 'node:events';
import { MAX_RESPONSE } from './transport-browser-cases.mjs';

const sha = data => createHash('sha256').update(data).digest('hex');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const page = Buffer.from(String.raw`<!doctype html><meta charset="utf-8"><title>Rust transport qualification</title><link rel="icon" href="data:,">
<script type="module">
import init, { qualify_transport } from '/generated/transport_browser_qualification.js';
await init();
const calls = new Map();
window.heptaQ = {
  ready: true,
  start(c) {
    if (calls.has(c.id)) throw new Error('duplicate case');
    const controller = new AbortController(), aborts = [], began = performance.now();
    controller.signal.addEventListener('abort', () => aborts.push(performance.now()));
    if (c.preAbort) controller.abort();
    const invoke = async () => JSON.parse(await qualify_transport(
      c.base, c.api === 'lookup_twice' ? 'lookup' : c.api,
      JSON.stringify(c.input), c.csrf, c.timeoutMs, controller.signal));
    const promise = (async () => {
      let result;
      if (c.api === 'native_cache') {
        const one = await fetch(c.base + 'cache-control', {headers: {accept: 'application/json'}});
        const first = await one.json();
        const two = await fetch(c.base + 'cache-control', {headers: {accept: 'application/json'}});
        result = {kind: 'native_cache_control', values: [first, await two.json()]};
      } else if (c.api === 'lookup_twice') {
        result = {kind: 'pair', values: [await invoke(), await invoke()]};
      } else result = await invoke();
      return {result, pageElapsedMs: performance.now() - began, externalAborts: aborts};
    })().catch(error => ({bridgeException: {name: error?.name, message: String(error),
      stack: error?.stack}, pageElapsedMs: performance.now() - began, externalAborts: aborts}));
    calls.set(c.id, {controller, promise});
    return c.id;
  },
  abort(id) { calls.get(id).controller.abort(); },
  result(id) { return calls.get(id).promise; }
};
</script>`);

export async function createFixture(generated, runId, record) {
  const assets = new Map();
  for (const name of ['transport_browser_qualification.js', 'transport_browser_qualification_bg.wasm']) {
    const bytes = await readFile(generated + '/' + name);
    if (bytes.length > 32 * 1024 * 1024) throw new Error('artifact exceeds evidence limit');
    assets.set('/generated/' + name, {bytes, sha256: sha(bytes)});
  }
  const events = [], plans = new Map(), live = new Map(), sockets = new Set();
  const emit = item => {
    const event = {runId, atMs: performance.now(), ...item};
    events.push(event); record('server', event); return event;
  };
  const handler = originKind => async (req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    if (url.pathname === '/' || assets.has(url.pathname)) {
      const asset = assets.get(url.pathname) || {bytes: page, sha256: sha(page)};
      res.writeHead(200, {'content-type': url.pathname.endsWith('.wasm') ?
        'application/wasm' : url.pathname.endsWith('.js') ? 'text/javascript' : 'text/html',
      'content-length': asset.bytes.length, 'cache-control': 'no-store',
      ...(url.pathname === '/' ? {'set-cookie': 'hepta_qualification=' + runId +
        '; SameSite=Strict; Path=/'} : {})});
      res.end(asset.bytes);
      emit({type: 'asset', originKind, path: url.pathname, bytes: asset.bytes.length,
        sha256: asset.sha256});
      return;
    }
    const parts = url.pathname.split('/');
    const id = parts[3], c = parts[1] === 'run' && parts[2] === runId ? plans.get(id) : null;
    if (!c) {
      emit({type: 'unexpected-route', originKind, path: url.pathname});
      res.writeHead(404).end(); return;
    }
    if (parts[4] === 'redirect-target') {
      emit({type: 'redirect-target', id, originKind}); res.writeHead(200).end('{}'); return;
    }
    const state = {res, cleanup: false};
    if (!live.has(id)) live.set(id, []);
    live.get(id).push(state);
    emit({type: 'request', id, originKind, method: req.method, path: req.url, headers: req.headers});
    res.on('finish', () => emit({type: 'finish', id, cleanup: state.cleanup}));
    res.on('close', () => emit({type: 'close', id, writableEnded: res.writableEnded,
      cleanup: state.cleanup}));
    res.on('error', error => emit({type: 'response-error', id, message: error.message}));
    const chunks = []; let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size > 128 * 1024) throw new Error('fixture request exceeds evidence limit');
      chunks.push(chunk);
    }
    const input = Buffer.concat(chunks);
    emit({type: 'request-body', id, method: req.method, bytes: input.length,
      sha256: sha(input), json: input.length ? JSON.parse(input.toString('utf8')) : null});
    const headers = {'content-type': 'application/json', 'cache-control': 'no-store'};
    let status = 200, body = Buffer.from(JSON.stringify({case: id, ok: true}));
    if (c.fixture === 'http-503' || c.fixture === 'http-403') {
      status = c.fixture === 'http-503' ? 503 : 403;
      body = Buffer.from(JSON.stringify({errorCode: status === 503 ?
        'fixture_unavailable' : 'fixture_denied', message: 'UNTRUSTED_BACKEND_SENTINEL'}));
    }
    if (c.fixture === 'redirect') {
      status = 302; headers.location = '/run/' + runId + '/' + id + '/redirect-target';
    }
    if (c.fixture === 'cache') {
      headers['cache-control'] = 'public, max-age=3600';
      const counter = events.filter(e => e.type === 'request' && e.id === id).length;
      body = Buffer.from(JSON.stringify({case: id, counter}));
    }
    if (c.fixture === 'exact-limit' || c.fixture === 'streaming-limit') {
      body = Buffer.from(JSON.stringify({x: 'x'.repeat(MAX_RESPONSE - 8 +
        (c.fixture === 'streaming-limit' ? 1 : 0))}));
    }
    if (c.fixture === 'unicode') body = Buffer.from('{"text":"€🙂"}');
    if (c.fixture === 'invalid-utf8') body = Buffer.from([0x7b, 0x22, 0xff, 0x22, 0x3a, 0x31, 0x7d]);
    if (c.fixture === 'unfinished-utf8') body = Buffer.from([0xe2, 0x82]);
    if (c.fixture === 'invalid-json') body = Buffer.from('{"unfinished":');
    if (c.fixture === 'array') body = Buffer.from('[]');
    if (c.fixture === 'plain') headers['content-type'] = 'text/plain';
    if (c.fixture === 'declared-limit') headers['content-length'] = MAX_RESPONSE + 1;
    else if (c.fixture === 'truncated') headers['content-length'] = 16384;
    else if (['hold', 'deadline', 'streaming-limit'].includes(c.fixture)) {
      headers['transfer-encoding'] = 'chunked';
    } else headers['content-length'] = body.length;
    if (c.fixture === 'deadline') await sleep(800);
    if (res.destroyed) return;
    res.writeHead(status, headers); res.flushHeaders();
    emit({type: 'headers', id, status, headers});
    const write = bytes => {
      if (res.destroyed) return false;
      const writable = res.write(bytes);
      emit({type: 'write', id, bytes: bytes.length, sha256: sha(bytes)});
      return writable;
    };
    if (['truncated', 'hold', 'declared-limit'].includes(c.fixture)) {
      write(Buffer.from('{"data":"' + 'x'.repeat(8183))); return;
    }
    if (c.fixture === 'deadline') {
      write(Buffer.from('{"value":"'));
      for (let i = 0; i < 20 && !res.destroyed; i++) {
        await sleep(200); write(Buffer.from('progress'));
      }
      if (res.destroyed) return;
      write(Buffer.from('"}'));
    } else if (c.fixture === 'unicode') {
      write(body.subarray(0, 10)); await sleep(20);
      write(body.subarray(10, 12)); await sleep(20); write(body.subarray(12));
    } else {
      for (let at = 0; at < body.length && !res.destroyed; at += 65536) {
        if (!write(body.subarray(at, at + 65536))) {
          await new Promise(resolve => {
            const done = () => { res.off('drain', done); res.off('close', done); resolve(); };
            res.once('drain', done); res.once('close', done);
          });
        }
      }
    }
    if (!res.destroyed) { emit({type: 'end', id}); res.end(); }
  };
  const servers = ['primary', 'alternate'].map(kind => http.createServer((req, res) => {
    handler(kind)(req, res).catch(error => {
      emit({type: 'fixture-error', path: req.url, message: error.stack}); res.destroy(error);
    });
  }));
  try {
  for (const server of servers) {
    server.on('connection', socket => { sockets.add(socket); socket.on('close', () => sockets.delete(socket)); });
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
  }
  } catch (error) {
    for (const socket of sockets) socket.destroy();
    await Promise.all(servers.map(server => new Promise(resolve => server.close(resolve))));
    throw error;
  }
  return {
    origin: 'http://127.0.0.1:' + servers[0].address().port,
    alternateOrigin: 'http://127.0.0.1:' + servers[1].address().port,
    events, assets,
    arm(c) { if (plans.has(c.id)) throw new Error('duplicate fixture'); plans.set(c.id, c); },
    truncate(id) {
      const responses = live.get(id) || [];
      if (responses.length !== 1) throw new Error('truncation does not identify one response');
      emit({type: 'truncate', id}); responses[0].res.socket.destroy();
    },
    closeCase(id) { for (const state of live.get(id) || []) {
      if (!state.res.writableEnded && !state.res.destroyed) {
        state.cleanup = true; emit({type: 'cleanup', id}); state.res.destroy();
      }
    }},
    async close() {
      for (const id of plans.keys()) this.closeCase(id);
      for (const socket of sockets) socket.destroy();
      await Promise.all(servers.map(server => new Promise(resolve => server.close(resolve))));
    },
  };
}
