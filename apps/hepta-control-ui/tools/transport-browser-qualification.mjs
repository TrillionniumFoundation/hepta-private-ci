import { spawn } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { createReadStream, openSync, writeSync, closeSync } from 'node:fs';
import { mkdir, readFile, realpath, stat, writeFile } from 'node:fs/promises';
import { isAbsolute } from 'node:path';
import { performance } from 'node:perf_hooks';
import assert from 'node:assert/strict';
import { casesFor, verifyCase, CASE_WATCHDOG_MS } from './transport-browser-cases.mjs';
import { createFixture } from './transport-http-fixture.mjs';

const options = Object.fromEntries(process.argv.slice(2).map(arg => {
  const match = /^--(generated|output|chrome|input-manifest)=(.+)$/.exec(arg);
  if (!match || !isAbsolute(match[2])) throw new Error('expected absolute named paths');
  return [match[1], match[2]];
}));
assert.equal(Object.keys(options).length, 4);
const runId = randomUUID(), cdpEvents = [], results = [];
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
async function fileIdentity(path) {
  const resolved = await realpath(path), info = await stat(resolved), digest = createHash('sha256');
  assert.ok(info.isFile(), 'identity requires a regular file');
  for await (const chunk of createReadStream(resolved)) digest.update(chunk);
  return {path, resolved, bytes: info.size, sha256: digest.digest('hex')};
}
await mkdir(options.output, {mode: 0o700});
const logFd = openSync(options.output + '/events.jsonl', 'wx', 0o600);
let logBytes = 0, fatal = null, chrome, fixture, cdp, chromeExit = null, forcedCleanup = false;
const driverErrors = [], setupStages = [], cleanupErrors = [];
function record(channel, value) {
  const row = {runId, channel, atMs: performance.now(), value};
  const data = Buffer.from(JSON.stringify(row) + '\n');
  if (logBytes + data.length > 128 * 1024 * 1024) {
    fatal = new Error('explicit evidence byte limit exceeded'); throw fatal;
  }
  writeSync(logFd, data); logBytes += data.length;
  if (channel === 'cdp-event') cdpEvents.push({...value, receivedAtMs: row.atMs});
}
function errorDetails(error) {
  return {name: error.name, message: error.message, stack: error.stack,
    ...(error.code !== undefined ? {code: error.code} : {}),
    ...(error.errno !== undefined ? {errno: error.errno} : {}),
    ...(error.syscall !== undefined ? {syscall: error.syscall} : {})};
}
function diagnostic(channel, value) {
  try { record(channel, value); }
  catch (error) {
    fatal ??= error;
    driverErrors.push({origin: 'evidence-write', atMs: performance.now(), error: errorDetails(error)});
  }
}
function failDriver(origin, error) {
  fatal ??= error;
  const detail = {origin, atMs: performance.now(), error: errorDetails(error)};
  driverErrors.push(detail); diagnostic('driver-error', detail);
  cdp?.rejectPending(fatal);
}
function watchStream(name, stream) {
  stream.on('error', error => failDriver('chrome-stdio:' + name, error));
}
function setupStage(name, state, extra = {}) {
  const detail = {name, state, atMs: performance.now(), ...extra};
  setupStages.push(detail); diagnostic('setup-stage', detail);
}
async function setupPhase(name, work) {
  const began = performance.now();
  setupStage(name, 'begin');
  try {
    const value = await work();
    setupStage(name, 'end', {elapsedMs: performance.now() - began});
    return value;
  } catch (error) {
    setupStage(name, 'error', {elapsedMs: performance.now() - began, error: errorDetails(error)});
    throw error;
  }
}
async function until(predicate, milliseconds, label) {
  const end = performance.now() + milliseconds;
  while (!predicate()) {
    if (fatal) throw fatal;
    if (performance.now() >= end) throw new Error('observation deadline: ' + label);
    await new Promise(resolve => setTimeout(resolve, 20));
  }
}
class Pipe {
  constructor(child) {
    this.next = 0; this.pending = new Map(); this.bytes = Buffer.alloc(0);
    this.input = child.stdio[3];
    child.stdio[4].on('data', chunk => {
      try {
        this.bytes = Buffer.concat([this.bytes, chunk]);
        if (this.bytes.length > 48 * 1024 * 1024) throw new Error('CDP packet limit exceeded');
        let end;
        while ((end = this.bytes.indexOf(0)) >= 0) {
          const packet = this.bytes.subarray(0, end); this.bytes = this.bytes.subarray(end + 1);
          const value = JSON.parse(packet.toString('utf8'));
          record(value.id ? 'cdp-response' : 'cdp-event', value);
          if (value.id) {
            const call = this.pending.get(value.id);
            if (!call) throw new Error('unexpected CDP response ID');
            this.pending.delete(value.id); clearTimeout(call.timer);
            if (value.error) call.reject(new Error(JSON.stringify(value.error)));
            else call.resolve(value.result);
          }
        }
      } catch (error) { this.fail(error); }
    });
    child.stdio[4].on('end', () => {
      if (this.pending.size) this.fail(new Error('CDP pipe ended with pending calls'));
    });
  }
  fail(error) { failDriver('cdp', error); }
  rejectPending(error) {
    for (const call of this.pending.values()) { clearTimeout(call.timer); call.reject(error); }
    this.pending.clear();
  }
  send(method, params = {}, sessionId) {
    if (fatal) return Promise.reject(fatal);
    const id = ++this.next, packet = {id, method, params, ...(sessionId ? {sessionId} : {})};
    record('cdp-command', packet);
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => this.fail(new Error('CDP call deadline: ' + method)),
        CASE_WATCHDOG_MS);
      this.pending.set(id, {resolve, reject, timer});
      try { this.input.write(JSON.stringify(packet) + '\0'); }
      catch (error) { failDriver('cdp-write', error); }
    });
  }
}
let inputs;
async function checkInputs() {
  const observed = [];
  for (const expected of inputs.files) {
    const actual = await fileIdentity(expected.path);
    assert.equal(actual.sha256, expected.sha256, 'frozen input: ' + expected.path);
    assert.equal(actual.bytes, expected.bytes); observed.push(actual);
  }
  return observed;
}
const identity = {runId};
let setupError = null, sourceAfter = null, artifacts = [], browserVersion = null;
try {
  setupStage('driver', 'begin', {pid: process.pid, performanceTimeOriginMs: performance.timeOrigin});
  const inputText = await setupPhase('input-manifest', () => readFile(options['input-manifest'], 'utf8'));
  inputs = JSON.parse(inputText);
  assert.equal(inputs.schema, 'hepta.ui-transport-browser-inputs.v1');
  assert.equal(inputs.current_head, '71d0c30c7e8525652ad54477c81992d263dd1c3c');
  assert.ok(inputs.files.length >= 54 && new Set(inputs.files.map(x => x.path)).size === inputs.files.length);
  Object.assign(identity, {runId, inputManifest: {path: options['input-manifest'], sha256: sha(inputText)},
  node: {version: process.version, ...(await setupPhase('node-identity', () => fileIdentity(process.execPath)))},
  chrome: await setupPhase('chrome-identity', () => fileIdentity(options.chrome)),
  sourceBefore: await setupPhase('frozen-inputs', checkInputs)});
  fixture = await setupPhase('fixture', () => createFixture(options.generated, runId, record));
  const profile = options.output + '/chrome-profile';
  await setupPhase('chrome-profile', () => mkdir(profile, {mode: 0o700}));
  const args = ['--headless=new', '--remote-debugging-pipe', '--user-data-dir=' + profile,
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking', 'about:blank'];
  setupStage('chrome-spawn', 'begin', {executable: options.chrome, args, parentPid: process.pid});
  chrome = spawn(options.chrome, args, {stdio: ['ignore', 'pipe', 'pipe', 'pipe', 'pipe']});
  setupStage('chrome-spawn', 'returned', {pid: chrome.pid ?? null});
  chrome.on('spawn', () => setupStage('chrome-spawn', 'spawned', {pid: chrome.pid}));
  chrome.on('error', error => failDriver('chrome-process', error));
  chrome.on('exit', (code, signal) => diagnostic('chrome-exit', {code, signal, pid: chrome.pid}));
  chrome.on('close', (code, signal) => {
    chromeExit = {code, signal}; diagnostic('chrome-close', {...chromeExit, pid: chrome.pid});
  });
  for (const [name, stream] of [['stdout', chrome.stdout], ['stderr', chrome.stderr],
    ['cdp-write-fd3', chrome.stdio[3]], ['cdp-read-fd4', chrome.stdio[4]]]) watchStream(name, stream);
  let chromeLogBytes = 0;
  for (const [name, stream] of [['stdout', chrome.stdout], ['stderr', chrome.stderr]]) {
    stream.on('data', bytes => {
      try {
        chromeLogBytes += bytes.length;
        if (chromeLogBytes > 4 * 1024 * 1024) throw new Error('Chrome output evidence limit exceeded');
        record('chrome-' + name, {bytes: bytes.length, base64: bytes.toString('base64')});
      } catch (error) { failDriver('chrome-output:' + name, error); }
    });
  }
  cdp = new Pipe(chrome);
  browserVersion = await setupPhase('browser-version', () => cdp.send('Browser.getVersion'));
  identity.process = {pid: chrome.pid, parentPid: process.pid, args,
    exe: await realpath('/proc/' + chrome.pid + '/exe'),
    cmdline: (await readFile('/proc/' + chrome.pid + '/cmdline')).toString().split('\0').filter(Boolean)};
  assert.equal(identity.process.exe, identity.chrome.resolved);
  const target = await cdp.send('Target.createTarget', {url: 'about:blank'});
  const attached = await cdp.send('Target.attachToTarget', {targetId: target.targetId, flatten: true});
  const session = attached.sessionId;
  await cdp.send('Runtime.enable', {}, session);
  await cdp.send('Page.enable', {}, session);
  await cdp.send('Network.enable', {maxTotalBufferSize: 64 * 1024 * 1024,
    maxResourceBufferSize: 40 * 1024 * 1024}, session);
  const evaluate = async (expression, awaitPromise = false) => {
    const value = await cdp.send('Runtime.evaluate', {expression, returnByValue: true, awaitPromise}, session);
    if (value.exceptionDetails) throw new Error(JSON.stringify(value.exceptionDetails));
    assert.ok(Object.hasOwn(value.result, 'value'), 'evaluate must return a by-value result');
    return value.result.value;
  };
  await cdp.send('Page.navigate', {url: fixture.origin + '/'}, session);
  let ready = false;
  const readyEnd = performance.now() + 10000;
  while (!ready && performance.now() < readyEnd) {
    ready = await evaluate('Boolean(window.heptaQ?.ready)');
    if (!ready) await new Promise(resolve => setTimeout(resolve, 50));
  }
  assert.ok(ready, 'actual WASM bridge initialization');
  for (const [path, asset] of fixture.assets) {
    const response = cdpEvents.find(e => e.sessionId === session && e.method === 'Network.responseReceived' &&
      e.params.response.url === fixture.origin + path);
    assert.ok(response, 'actual artifact response');
    const requestId = response.params.requestId;
    await until(() => cdpEvents.some(e => e.method === 'Network.loadingFinished' &&
      e.params.requestId === requestId), 5000, 'artifact complete');
    const body = await cdp.send('Network.getResponseBody', {requestId}, session);
    const bytes = Buffer.from(body.body, body.base64Encoded ? 'base64' : 'utf8');
    assert.equal(bytes.length, asset.bytes.length); assert.equal(sha(bytes), asset.sha256);
    artifacts.push({path, requestId, bytes: bytes.length, sha256: sha(bytes)});
  }
  const cases = casesFor(runId);
  for (const c of cases) {
    if (fatal || chromeExit) break;
    fixture.arm(c);
    const baseUrl = fixture.origin + '/run/' + runId + '/' + c.id + '/';
    const base = c.baseMode === 'cross-origin' ? baseUrl.replace(fixture.origin, fixture.alternateOrigin) :
      c.baseMode === 'invalid-base' ? baseUrl.slice(0, -1) : baseUrl;
    const startIndex = cdpEvents.length, began = performance.now();
    const row = {id: c.id, group: c.group, attempt: 1, status: 'failed', source: 'actual Rust transport'};
    try {
      await evaluate('window.heptaQ.start(' + JSON.stringify({...c, expected: undefined, base}) + ')');
      if (c.action) {
        await until(() => {
          const start = cdpEvents.slice(startIndex).find(e => e.method === 'Network.requestWillBeSent' &&
            e.params.request.url.startsWith(baseUrl));
          return start && cdpEvents.some(e => e.method === 'Network.dataReceived' &&
            e.params.requestId === start.params.requestId && e.params.dataLength > 0) &&
            fixture.events.some(e => e.id === c.id && e.type === 'write');
        }, 4000, 'actual headers and body before ' + c.action);
        if (c.action === 'truncate') fixture.truncate(c.id);
        else await evaluate('window.heptaQ.abort(' + JSON.stringify(c.id) + '); true');
      }
      row.actual = await evaluate('window.heptaQ.result(' + JSON.stringify(c.id) + ')', true);
      row.actual.runId = runId; row.actual.nodeFinishedMs = performance.now();
      assert.equal(row.actual.bridgeException, undefined, 'bridge exception is not a typed outcome');
      if (c.requests) await until(() => {
        const starts = cdpEvents.slice(startIndex).filter(e => e.method === 'Network.requestWillBeSent' &&
          e.params.request.url.startsWith(baseUrl));
        return starts.length === (c.api === 'native_cache' ? 2 : c.requests) && starts.every(start =>
          cdpEvents.some(e => ['Network.loadingFinished', 'Network.loadingFailed'].includes(e.method) &&
            e.params.requestId === start.params.requestId)) &&
          fixture.events.filter(e => e.id === c.id && e.type === 'close').length === c.requests;
      }, 5000, 'actual HTTP/CDP terminal');
      const wire = fixture.events.filter(e => e.id === c.id);
      const network = cdpEvents.slice(startIndex).filter(e => e.sessionId === session);
      verifyCase(c, row.actual, wire, network, baseUrl);
      assert.equal(row.actual.externalAborts.length, c.preAbort || c.action === 'abort' ? 1 : 0);
      row.status = 'passed'; row.wire = wire;
    } catch (error) {
      row.error = {name: error.name, message: error.message, stack: error.stack};
      row.wire = fixture.events.filter(e => e.id === c.id);
    } finally {
      row.elapsedMs = performance.now() - began;
      row.cdpEventRange = [startIndex, cdpEvents.length];
      results.push(row); record('case-result', row); fixture.closeCase(c.id);
    }
  }
  const ids = new Set(results.map(r => r.id));
  for (const c of cases) if (!ids.has(c.id)) results.push({id: c.id, group: c.group,
    attempt: 0, status: 'not_run', reason: 'browser/setup interruption'});
  for (const c of cases.filter(c => !c.requests)) {
    assert.equal(fixture.events.filter(e => e.id === c.id && e.type === 'request').length, 0);
  }
  assert.equal(fixture.events.some(e => ['fixture-error', 'unexpected-route'].includes(e.type)), false);
  assert.equal(cdpEvents.some(e => e.method === 'Runtime.exceptionThrown'), false);
  sourceAfter = await checkInputs();
  assert.deepEqual(await fileIdentity(options.chrome), identity.chrome);
  const {version: _nodeVersion, ...nodeFile} = identity.node;
  assert.deepEqual(await fileIdentity(process.execPath), nodeFile);
  assert.equal(sha(await readFile(options['input-manifest'])), identity.inputManifest.sha256);
} catch (error) {
  setupError = errorDetails(error); diagnostic('setup-error', setupError);
} finally {
  if (cdp && chromeExit === null) {
    try { await cdp.send('Browser.close'); } catch (error) { diagnostic('close-error', errorDetails(error)); }
  }
  if (chrome && chromeExit === null) {
    try { await until(() => chromeExit !== null, 10000, 'owned Chrome exit'); }
    catch {
      forcedCleanup = true;
      try { chrome.kill('SIGTERM'); }
      catch (error) { cleanupErrors.push({origin: 'chrome-terminate', error: errorDetails(error)}); }
    }
  }
  if (fixture) {
    try { await fixture.close(); }
    catch (error) { cleanupErrors.push({origin: 'fixture-close', error: errorDetails(error)}); }
  }
  if (chrome && chromeExit === null) {
    await new Promise(resolve => { const timer = setTimeout(resolve, 3000);
      chrome.once('close', () => { clearTimeout(timer); resolve(); }); });
  }
  const expected = casesFor(runId);
  for (const c of expected) if (!results.some(r => r.id === c.id)) {
    results.push({id: c.id, group: c.group, attempt: 0, status: 'not_run', reason: 'setup incomplete'});
  }
  const qualified = !setupError && !fatal && cleanupErrors.length === 0 && !forcedCleanup && chromeExit?.code === 0 &&
    sourceAfter !== null && results.length === expected.length && results.every(r => r.status === 'passed');
  const report = {schema: 'hepta.ui-transport-browser-result.v1', runId, qualified,
    whole_product_qualified: false, identity, browserVersion, artifacts, sourceAfter,
    setupError, fatal: fatal?.message, driverErrors, setupStages, cleanupErrors,
    forcedCleanup, chromeExit, results,
    requiredCases: expected.map(c => ({id: c.id, group: c.group})), evidenceBytes: logBytes};
  await writeFile(options.output + '/result.json', JSON.stringify(report, null, 2) + '\n', {flag: 'wx', mode: 0o600});
  closeSync(logFd);
  process.exitCode = qualified ? 0 : 1;
}
