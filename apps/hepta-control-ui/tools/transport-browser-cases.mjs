import assert from 'node:assert/strict';

export const MAX_RESPONSE = 1024 * 1024;
export const CASE_WATCHDOG_MS = 15000;
const messages = {
  TRANSPORT: 'Backend communication failed; refresh or recover unresolved operations.',
  AMBIGUOUS_SUBMISSION: 'Acceptance is uncertain; recover the original operation without resubmitting.',
  ABORTED: 'The attempt was cancelled; preserve unresolved operation identities.',
  INVALID_INPUT: 'The request or backend response is invalid.',
  PERMISSION_DENIED: 'The session does not permit this request.',
};
const error = (code, retryable, request_dispatched, details = {}) => ({
  kind: 'error', code: 'UI_CONTROL_' + code, message: messages[code],
  retryable, request_dispatched, details,
});
const ok = value => ({ kind: 'success', value });

export function casesFor(runId) {
  const out = [];
  const add = (group, id, api, fixture, expected, extra = {}) => {
    const operationId = 'op:' + runId + ':' + id;
    const input = api.startsWith('lookup') ? {
      operationId, sessionId: 'session:' + runId, connectionGeneration: 1,
      semanticDigest: 'a'.repeat(64),
    } : { operationId, case: id };
    out.push({ group, id, api, fixture, expected, input, csrf: 'hepta-qualification-csrf',
      timeoutMs: 5000, requests: 1, ...extra });
  };
  add('complete_read', 'complete', 'read', 'complete', ok({ case: 'complete', ok: true }));
  add('complete_http_error', 'http-503', 'read', 'http-503',
    error('TRANSPORT', true, true, { status: 503, backendCode: 'fixture_unavailable' }));
  add('complete_http_error', 'http-403', 'request', 'http-403',
    error('PERMISSION_DENIED', false, true, { status: 403, backendCode: 'fixture_denied' }));
  for (const api of ['read', 'request']) {
    const mutation = api === 'request';
    add('truncated_body', 'truncated-' + api, api, 'truncated',
      mutation ? error('AMBIGUOUS_SUBMISSION', true, true,
        { operationId: 'op:' + runId + ':truncated-' + api }) :
        error('TRANSPORT', false, true, { status: 200 }), { action: 'truncate' });
    add('abort_in_flight', 'abort-' + api, api, 'hold',
      error(mutation ? 'AMBIGUOUS_SUBMISSION' : 'ABORTED', true, true, { mutation }),
      { action: 'abort' });
    add('single_absolute_deadline', 'deadline-' + api, api, 'deadline',
      error(mutation ? 'AMBIGUOUS_SUBMISSION' : 'ABORTED', true, true, { mutation }),
      { timeoutMs: 2000 });
  }
  add('abort_before_dispatch', 'pre-aborted', 'read', 'complete',
    error('ABORTED', true, false), { preAbort: true, requests: 0 });
  for (const fixture of ['declared-limit', 'streaming-limit']) {
    add(fixture === 'declared-limit' ? 'declared_response_limit' : 'streaming_response_limit',
      fixture, 'read', fixture, error('TRANSPORT', false, true,
        { status: 200, maxBytes: MAX_RESPONSE }));
  }
  add('exact_response_limit', 'exact-limit', 'read', 'exact-limit',
    ok({ x: 'x'.repeat(MAX_RESPONSE - 8) }));
  add('request_limit', 'request-limit', 'read', 'complete', error('INVALID_INPUT', false, false),
    { input: { parts: Array.from({ length: 80 }, () => 'x'.repeat(900)) }, requests: 0 });
  add('body_and_header_contracts', 'unicode', 'read', 'unicode', ok({ text: '€🙂' }));
  for (const fixture of ['invalid-utf8', 'unfinished-utf8', 'invalid-json', 'array', 'plain']) {
    add('body_and_header_contracts', fixture, 'read', fixture,
      error('TRANSPORT', false, true, { status: 200 }));
  }
  add('no_store', 'cache-control', 'native_cache', 'cache', {
    kind: 'native_cache_control', values: [{ case: 'cache-control', counter: 1 },
      { case: 'cache-control', counter: 1 }],
  });
  add('no_store', 'no-store', 'lookup_twice', 'cache', {
    kind: 'pair', values: [ok({ case: 'no-store', counter: 1 }),
      ok({ case: 'no-store', counter: 2 })],
  }, { requests: 2 });
  for (const api of ['connect', 'request']) {
    add('unsent_authority_and_url_guards', 'no-csrf-' + api, api, 'complete',
      error('PERMISSION_DENIED', false, false), { csrf: null, requests: 0 });
  }
  for (const baseMode of ['cross-origin', 'invalid-base']) {
    add('unsent_authority_and_url_guards', baseMode, 'construct', 'complete',
      error('INVALID_INPUT', false, false), { baseMode, requests: 0 });
  }
  for (const api of ['connect', 'request', 'lookup']) {
    add('browser_request_policy', 'policy-' + api, api, 'complete',
      ok({ case: 'policy-' + api, ok: true }), { policy: true });
  }
  add('browser_request_policy', 'redirect', 'lookup', 'redirect',
    error('TRANSPORT', true, true));
  assert.equal(new Set(out.map(c => c.group)).size, 14);
  assert.equal(new Set(out.map(c => c.id)).size, out.length);
  assert.equal(out.length, 30);
  return out;
}

export function verifyCase(c, actual, wire, network, baseUrl) {
  assert.deepEqual(actual.result, c.expected, 'actual Rust/control result');
  const requests = wire.filter(e => e.type === 'request');
  const body = wire.filter(e => e.type === 'request-body');
  const writes = wire.filter(e => e.type === 'write');
  assert.equal(requests.length, c.requests, 'actual HTTP request count');
  assert.equal(wire.filter(e => e.type === 'redirect-target').length, 0);
  const starts = network.filter(e => e.method === 'Network.requestWillBeSent' &&
    e.params.request.url.startsWith(baseUrl));
  assert.equal(starts.length, c.api === 'native_cache' ? 2 : c.requests, 'CDP request count');
  for (const request of requests) {
    assert.equal(request.headers.accept, 'application/json');
    if (c.api !== 'native_cache') {
      const id = request.headers['x-hepta-request-id'];
      assert.match(id, /^[A-Za-z0-9._:-]{1,192}$/);
      const matching = starts.find(e => Object.entries(e.params.request.headers).some(
        ([key, value]) => key.toLowerCase() === 'x-hepta-request-id' && value === id));
      assert.ok(matching, 'server request ID has passive CDP correlation');
    }
  }
  for (const item of body) {
    if (item.method === 'POST') {
      assert.deepEqual(item.json, c.api === 'request' ?
        { ...c.input, method: 'qualification' } : c.input);
      assert.equal(item.bytes <= 65536, true);
    }
  }
  const requestIds = new Set(starts.map(e => e.params.requestId));
  const terminal = network.filter(e => requestIds.has(e.params.requestId) &&
    ['Network.loadingFinished', 'Network.loadingFailed'].includes(e.method));
  assert.equal(terminal.length, starts.length, 'one actual terminal per browser request');
  assert.equal(new Set(terminal.map(e => e.params.requestId)).size, starts.length);
  const failed = terminal.filter(e => e.method === 'Network.loadingFailed');
  if (['truncated', 'hold', 'deadline', 'redirect'].includes(c.fixture)) {
    assert.equal(failed.length, 1, 'real network failure/cancellation');
  } else if (['invalid-utf8', 'plain'].includes(c.id)) {
    // The actual Rust validator cancels a rejected body; Chrome may report that
    // cleanup instead of loadingFinished even when the server already ended.
    const responses = network.filter(e => e.method === 'Network.responseReceived' &&
      requestIds.has(e.params.requestId));
    assert.equal(responses.length, 1, 'rejected content has one actual response header');
    assert.equal(responses[0].params.response.status, 200, 'actual rejected-content HTTP status');
    const headers = wire.filter(e => e.type === 'headers');
    assert.equal(headers.length, 1, 'rejected content has one fixture response header');
    assert.equal(headers[0].status, 200, 'fixture rejected-content HTTP status');
    for (const event of failed) {
      assert.equal(event.params.canceled, true, 'rejected content permits only explicit cancellation');
      assert.equal(event.params.errorText, 'net::ERR_ABORTED',
        'rejected content permits only the expected browser cancellation');
    }
  } else if (!['declared-limit', 'streaming-limit'].includes(c.fixture)) {
    assert.equal(failed.length, 0, 'complete HTTP response must finish normally');
  }
  if (['truncated', 'hold', 'deadline', 'declared-limit'].includes(c.fixture)) {
    assert.ok(wire.some(e => e.type === 'close' && !e.writableEnded && !e.cleanup),
      'body closed before an HTTP end, before fixture cleanup');
  }
  if (c.fixture === 'truncated') {
    assert.ok(wire.some(e => e.type === 'truncate'));
    assert.ok(writes.reduce((sum, e) => sum + e.bytes, 0) < 16384);
  }
  if (c.fixture === 'deadline') {
    assert.ok(actual.pageElapsedMs >= 1400 && actual.pageElapsedMs <= 3000,
      'fixture timing outside the declared deadline evidence window');
    assert.ok(writes.length >= 4, 'body made progress across multiple awaits');
    const timeline = [requests[0].atMs, ...writes.map(e => e.atMs), actual.nodeFinishedMs];
    assert.ok(timeline.slice(1).every((t, i) => t - timeline[i] < 1000),
      'stalled fixture is not evidence of a non-resetting deadline');
    const response = network.filter(e => e.method === 'Network.responseReceived' &&
      requestIds.has(e.params.requestId));
    const progress = network.filter(e => e.method === 'Network.dataReceived' &&
      requestIds.has(e.params.requestId) && e.params.dataLength > 0);
    assert.equal(response.length, 1, 'one actual browser response header');
    assert.ok(progress.length >= 3, 'browser actually received repeated body progress');
    const startTime = starts[0].params.timestamp;
    const headerTime = response[0].params.timestamp;
    const failedTime = failed[0].params.timestamp;
    assert.ok([startTime, headerTime, failedTime].every(Number.isFinite));
    assert.ok((headerTime - startTime) * 1000 >= 500,
      'delayed headers must consume a measurable part of the original budget');
    assert.ok((failedTime - headerTime) * 1000 < c.timeoutMs - 250,
      'a fresh full timeout after headers must not qualify as an absolute deadline');
    const browserTimes = [headerTime, ...progress.map(e => e.params.timestamp), failedTime];
    assert.ok(browserTimes.every(Number.isFinite));
    assert.ok(browserTimes.slice(1).every((t, i) =>
      t >= browserTimes[i] && (t - browserTimes[i]) * 1000 < 1000),
    'browser-observed stalled body is not evidence of a non-resetting deadline');
    assert.equal(wire.some(e => e.type === 'end'), false);
  }
  if (c.fixture === 'declared-limit') {
    const header = wire.find(e => e.type === 'headers');
    assert.equal(Number(header?.headers['content-length']), MAX_RESPONSE + 1);
    const response = network.filter(e => e.method === 'Network.responseReceived' &&
      requestIds.has(e.params.requestId));
    assert.equal(response.length, 1);
    const actualLength = Object.entries(response[0].params.response.headers).find(
      ([key]) => key.toLowerCase() === 'content-length')?.[1];
    assert.equal(Number(actualLength), MAX_RESPONSE + 1);
    assert.ok(writes.reduce((sum, e) => sum + e.bytes, 0) < MAX_RESPONSE,
      'declared-length rejection cannot be mistaken for streamed overflow');
  }
  if (c.fixture === 'streaming-limit') {
    assert.ok(writes.reduce((sum, e) => sum + e.bytes, 0) > MAX_RESPONSE);
    assert.ok(wire.some(e => e.type === 'headers' && e.headers['transfer-encoding'] === 'chunked'));
  }
  if (c.fixture === 'exact-limit') {
    assert.equal(writes.reduce((sum, e) => sum + e.bytes, 0), MAX_RESPONSE);
  }
  if (c.api === 'native_cache') {
    const second = starts[1].params.requestId;
    assert.ok(network.some(e => e.params.requestId === second &&
      (e.method === 'Network.requestServedFromCache' ||
        (e.method === 'Network.responseReceived' && e.params.response.fromDiskCache))),
    'cache positive control must demonstrate actual reuse');
  }
  if (c.api === 'lookup_twice') {
    assert.ok(network.filter(e => e.method === 'Network.responseReceived' &&
      requestIds.has(e.params.requestId)).every(e =>
      !e.params.response.fromDiskCache && !e.params.response.fromServiceWorker));
    assert.equal(network.some(e => e.method === 'Network.requestServedFromCache' &&
      requestIds.has(e.params.requestId)), false);
  }
  if (c.policy) for (const request of requests) {
    assert.equal(request.headers.referer, undefined);
    assert.ok(request.headers.cookie?.split('; ').includes('hepta_qualification=' + actual.runId));
    if (c.api !== 'lookup') assert.equal(request.headers['x-hepta-csrf-token'], c.csrf);
    if (c.api === 'request') assert.equal(request.headers['x-hepta-request-id'], c.input.operationId);
  }
}
