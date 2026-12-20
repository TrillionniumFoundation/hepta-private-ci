import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {EventEmitter} from 'node:events';
import test from 'node:test';
import {holdOwnerResponse} from '../tools/hold-original-owner-response.mjs';

const ownerUrl = 'http://127.0.0.1:18081/api/hepta/owner-status';
const originalBody = JSON.stringify({
  schema: 'hepta.owner-lease-observation.v1', observation: {status: 'not_attached'},
});
function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return {promise, resolve, reject};
}
const turn = () => new Promise(resolve => setImmediate(resolve));
function fixture(t, {body = originalBody, sends = {}, opening} = {}) {
  t.mock.timers.enable({apis: ['setTimeout']});
  const request = deferred(), calls = [], records = [];
  const nativeRequest = {url: () => ownerUrl};
  const session = new EventEmitter();
  session.send = async (method, params) => {
    calls.push({method, params});
    if (sends[method]) return sends[method](params);
    if (method === 'Fetch.getResponseBody') return {body, base64Encoded: false};
  };
  session.detach = async () => {
    calls.push({method: 'detach'});
    if (sends.detach) return sends.detach();
  };
  const page = {
    context: () => ({newCDPSession: () => opening ? opening.promise : Promise.resolve(session)}),
    waitForRequest(predicate, options) {
      assert.deepEqual(options, {timeout: 5000});
      assert.equal(predicate(nativeRequest), true);
      assert.equal(predicate({url: () => ownerUrl.replace('owner-status', 'runtime')}), false);
      return request.promise;
    },
  };
  return {
    calls, records, session, request, nativeRequest,
    open: () => holdOwnerResponse(page, ownerUrl, value => {
      assert.equal(value, nativeRequest);
      return 7;
    }, 'fixture', record => records.push(record)),
    pause(overrides = {}) {
      request.resolve(nativeRequest);
      session.emit('Fetch.requestPaused', {
        requestId: 'owner-response-1', networkId: 'network-1',
        request: {url: ownerUrl, method: 'GET'}, responseStatusCode: 200,
        responseHeaders: [{name: 'Content-Length', value: String(Buffer.byteLength(body))}],
        ...overrides,
      });
    },
    async expire() {
      await turn();
      t.mock.timers.tick(5000);
      await turn();
    },
  };
}
function assertClosed(f) {
  assert.equal(f.calls.filter(call => call.method === 'Fetch.disable').length, 1);
  assert.equal(f.calls.filter(call => call.method === 'detach').length, 1);
  assert.equal(f.session.listenerCount('Fetch.requestPaused'), 0);
}
function assertFailedOperation(f, operation) {
  assert.ok(f.records[0].operations.some(step => step.operation === operation && step.state === 'failed'));
}

test('pauses the exact original response and releases it once without replacement', {timeout: 2000}, async t => {
  const f = fixture(t), held = await f.open();
  f.pause();
  await held.ready;
  assert.equal(held.requestId, 7);
  assert.equal(f.records.length, 1);
  assert.equal(f.calls.some(call => call.method === 'Fetch.continueResponse'), false);
  assert.deepEqual(f.calls.find(call => call.method === 'Fetch.enable').params, {
    patterns: [{urlPattern: ownerUrl, requestStage: 'Response'}],
  });
  const finishing = held.finish();
  assert.equal(held.finish(), finishing);
  const record = await finishing;
  assert.equal(record, f.records[0]);
  assert.equal(record.bodySha256, createHash('sha256').update(originalBody).digest('hex'));
  assert.equal(record.bodyBytes, Buffer.byteLength(originalBody));
  assert.equal(record.continued, true);
  assert.deepEqual(f.calls.filter(call => call.method === 'Fetch.continueResponse'), [
    {method: 'Fetch.continueResponse', params: {requestId: 'owner-response-1'}},
  ]);
  assertClosed(f);
});

test('a missing Fetch response event fails ready and still closes the interceptor', {timeout: 2000}, async t => {
  const f = fixture(t), held = await f.open();
  f.request.resolve(f.nativeRequest);
  const failed = assert.rejects(held.ready, /observe held response/);
  await f.expire();
  await failed;
  await assert.rejects(held.finish(), /observe held response/);
  assertFailedOperation(f, 'observe held response');
  assertClosed(f);
});

test('a stalled original response-body read cannot strand teardown', {timeout: 2000}, async t => {
  const never = deferred();
  const f = fixture(t, {sends: {'Fetch.getResponseBody': () => never.promise}});
  const held = await f.open();
  f.pause();
  const failed = assert.rejects(held.ready, /timed out/);
  await f.expire();
  await failed;
  await assert.rejects(held.finish(), /timed out/);
  assertFailedOperation(f, 'read original response');
  assertClosed(f);
});

test('a stalled continue operation is a failure rather than accepted cancellation', {timeout: 2000}, async t => {
  const never = deferred();
  const f = fixture(t, {sends: {'Fetch.continueResponse': () => never.promise}});
  const held = await f.open();
  f.pause();
  await held.ready;
  const failed = assert.rejects(held.finish(), /timed out/);
  await f.expire();
  await failed;
  assertFailedOperation(f, 'continue original response');
  assert.equal(f.records[0].continued, false);
  assert.equal(f.records[0].lateContinueError, undefined);
  assertClosed(f);
});

for (const [method, operation] of [
  ['Fetch.disable', 'disable response interception'],
  ['detach', 'detach session'],
]) {
  test(`stalled ${operation} fails within its control deadline`, {timeout: 2000}, async t => {
    const never = deferred();
    const f = fixture(t, {sends: {[method]: () => never.promise}});
    const held = await f.open();
    f.pause();
    await held.ready;
    const failed = assert.rejects(held.finish(), /timed out/);
    await f.expire();
    await failed;
    assertFailedOperation(f, operation);
    assertClosed(f);
  });
}

test('late cancelled response ids remain recorded for the real browser cancellation proof', {timeout: 2000}, async t => {
  const f = fixture(t, {sends: {'Fetch.continueResponse': () => {
    throw new Error('Invalid InterceptionId');
  }}});
  const held = await f.open();
  f.pause();
  await held.ready;
  const record = await held.finish();
  assert.match(record.lateContinueError, /Invalid InterceptionId/);
  assert.equal(record.continued, false);
  assert.equal(record.error, undefined);
  assertClosed(f);
});

test('a setup deadline records the failure and detaches a subsequently opened session', {timeout: 2000}, async t => {
  const opening = deferred();
  const f = fixture(t, {opening});
  const failed = assert.rejects(f.open(), /open session/);
  await f.expire();
  await failed;
  assertFailedOperation(f, 'open session');
  assert.equal(f.records.length, 1);
  opening.resolve(f.session);
  await turn();
  assert.equal(f.calls.filter(call => call.method === 'detach').length, 1);
  assert.equal(f.calls.some(call => call.method === 'Fetch.enable'), false);
});

test('a stalled enable acknowledgement still disables and detaches before rejecting setup', {timeout: 2000}, async t => {
  const never = deferred();
  const f = fixture(t, {sends: {'Fetch.enable': () => never.promise}});
  const failed = assert.rejects(f.open(), /enable response interception/);
  await f.expire();
  await failed;
  assertFailedOperation(f, 'enable response interception');
  assertClosed(f);
});

test('a request-observation error remains a failure after cleanup', {timeout: 2000}, async t => {
  const f = fixture(t), held = await f.open();
  const failed = assert.rejects(held.ready, /request was not observed/);
  f.request.reject(new Error('request was not observed'));
  await failed;
  await assert.rejects(held.finish(), /request was not observed/);
  assertClosed(f);
});

test('an incorrect real body is rejected instead of becoming an accepted held response', {timeout: 2000}, async t => {
  const f = fixture(t, {body: originalBody.replace('not_attached', 'attached')});
  const held = await f.open();
  const failed = assert.rejects(held.ready);
  f.pause();
  await failed;
  await assert.rejects(held.finish());
  assert.match(f.records[0].error, /not_attached/);
  assert.equal(f.calls.some(call => call.method === 'Fetch.continueResponse'), false);
  assertClosed(f);
});

test('an extra intercepted owner response cannot be silently accepted after ready', {timeout: 2000}, async t => {
  const f = fixture(t), held = await f.open();
  f.pause();
  await held.ready;
  f.pause({requestId: 'unexpected-owner-2'});
  await turn();
  await assert.rejects(held.finish(), /More than one held owner response/);
  assertClosed(f);
});

test('a duplicate response cannot settle an active continuation before cleanup', {timeout: 2000}, async t => {
  const continuing = deferred();
  const f = fixture(t, {sends: {'Fetch.continueResponse': () => continuing.promise}});
  const held = await f.open();
  f.pause();
  await held.ready;
  f.pause({requestId: 'duplicate-owner-response'});
  await turn();
  const failed = assert.rejects(held.finish(), /More than one held owner response/);
  await turn();
  assert.equal(f.calls.some(call => call.method === 'Fetch.disable'), false);
  continuing.resolve();
  await failed;
  assertClosed(f);
});
