// Product-test fault injection. Only the owner response is paused; the runtime
// request and every asset retain their original, unintercepted network path.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

const CONTROL_TIMEOUT_MS = 5000;
class OwnerResponseDeadlineError extends Error {
  constructor(operation) {
    super(`Owner response control timed out: ${operation}`);
    this.name = 'OwnerResponseDeadlineError';
  }
}

export async function holdOwnerResponse(page, ownerUrl, observeRequest, name, observeRecord = () => {}) {
  const record = {name, mode: 'pause the original owner response only', continued: false, operations: []};
  // Register the live diagnostic before setup, so failures before ready or
  // during cleanup remain available to the outer test's raw audit.
  observeRecord(record);
  async function bounded(operation, action) {
    const step = {operation, state: 'pending'};
    record.operations.push(step);
    let timer;
    try {
      const value = await Promise.race([
        Promise.resolve().then(action),
        new Promise((_, reject) => {
          timer = setTimeout(() => reject(new OwnerResponseDeadlineError(operation)), CONTROL_TIMEOUT_MS);
        }),
      ]);
      step.state = 'completed';
      return value;
    } catch (error) {
      step.state = 'failed';
      step.error = String(error).slice(0, 500);
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }
  const opening = Promise.resolve().then(() => page.context().newCDPSession(page));
  let session;
  try {
    session = await bounded('open session', () => opening);
  } catch (error) {
    record.error = String(error).slice(0, 500);
    // A late setup completion must not leave another response interceptor.
    opening.then(late => late.detach().catch(() => {}), () => {});
    throw error;
  }
  let release, entered, rejectReady, completed;
  const gate = new Promise(resolve => { release = resolve; });
  const observed = new Promise((resolve, reject) => { entered = resolve; rejectReady = reject; });
  const done = new Promise(resolve => { completed = resolve; });
  // Setup/click can fail before the caller awaits ready. Keep the original
  // rejection observable without creating an unhandled promise rejection.
  observed.catch(() => {});
  let paused = false, closing = false, finishPromise;
  const handlers = new Set();
  const request = page.waitForRequest(value => value.url() === ownerUrl, {timeout: CONTROL_TIMEOUT_MS});
  request.catch(error => {
    record.error = String(error).slice(0, 500);
    rejectReady(error);
    if (!paused) completed();
  });
  async function runPaused(event) {
    try {
      assert.equal(closing, false, 'Owner response control is closing');
      assert.equal(paused, false, 'More than one held owner response');
      paused = true;
      assert.equal(event.request.url, ownerUrl);
      assert.equal(event.request.method, 'GET');
      assert.equal(event.responseStatusCode, 200);
      const length = event.responseHeaders.find(header => header.name.toLowerCase() === 'content-length');
      assert.match(length?.value ?? '', /^[0-9]+$/);
      assert.ok(Number(length.value) > 0 && Number(length.value) <= 4096);
      const response = await bounded('read original response', () =>
        session.send('Fetch.getResponseBody', {requestId: event.requestId}));
      const body = Buffer.from(response.body, response.base64Encoded ? 'base64' : 'utf8');
      assert.equal(body.length, Number(length.value));
      assert.deepEqual(JSON.parse(body.toString('utf8')), {
        schema: 'hepta.owner-lease-observation.v1', observation: {status: 'not_attached'},
      });
      record.requestId = observeRequest(await request);
      record.networkId = event.networkId;
      record.status = event.responseStatusCode;
      record.bodyBytes = body.length;
      record.bodySha256 = createHash('sha256').update(body).digest('hex');
      entered();
      await gate;
      try {
        // No status, header or body replacement: release the original response.
        await bounded('continue original response', () =>
          session.send('Fetch.continueResponse', {requestId: event.requestId}));
        record.continued = true;
      } catch (error) {
        if (error instanceof OwnerResponseDeadlineError) throw error;
        // The real Rust timeout/navigation may already have cancelled this id.
        // The caller must still prove the exact cancellation and rendered state.
        record.lateContinueError = String(error).slice(0, 500);
      }
    } catch (error) {
      record.error = String(error).slice(0, 500);
      rejectReady(error);
    } finally {
      completed();
    }
  }
  function onPaused(event) {
    const work = runPaused(event);
    handlers.add(work);
    work.then(() => handlers.delete(work), error => {
      handlers.delete(work);
      record.error = String(error).slice(0, 500);
      rejectReady(error);
      completed();
    });
  }
  session.on('Fetch.requestPaused', onPaused);
  async function closeSession() {
    session.off('Fetch.requestPaused', onPaused);
    try {
      await bounded('disable response interception', () => session.send('Fetch.disable'));
    } finally {
      await bounded('detach session', () => session.detach());
    }
  }
  try {
    await bounded('enable response interception', () => session.send('Fetch.enable', {
      patterns: [{urlPattern: ownerUrl, requestStage: 'Response'}],
    }));
  } catch (error) {
    record.error = String(error).slice(0, 500);
    release();
    try { await closeSession(); } catch (cleanupError) {
      record.cleanupError = String(cleanupError).slice(0, 500);
    }
    throw error;
  }
  const ready = bounded('observe held response', () => observed).catch(error => {
    record.error = String(error).slice(0, 500);
    if (!paused) completed();
    throw error;
  });
  ready.catch(() => {});
  return {
    ready,
    get requestId() { return record.requestId; },
    finish() {
      if (!finishPromise) finishPromise = (async () => {
        closing = true;
        release();
        try {
          await bounded('drain held response', () => done);
          await bounded('drain active response callbacks', () => Promise.all([...handlers]));
        } finally {
          await closeSession();
        }
        assert.equal(record.error, undefined, record.error);
        return record;
      })();
      return finishPromise;
    },
  };
}
