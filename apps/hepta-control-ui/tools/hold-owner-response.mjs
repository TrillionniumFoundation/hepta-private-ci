// Test control for the current Page.Route path. Only the existing owner route
// is held; the caller keeps its real response checks and lifecycle assertions.
// A deadline bounds our wait. It does not cancel a Playwright operation.
const CONTROL_TIMEOUT_MS = 5000;
const DEADLINE_CODE = 'HEPTA_OWNER_RESPONSE_CONTROL_TIMEOUT';

export async function holdOwnerResponse(page, pattern, observeRequest, name, {
  verifyResponse,
  onRecord = () => {},
} = {}) {
  if (typeof verifyResponse !== 'function') throw new TypeError('Owner response verifier is required');
  const record = {
    name, mode: 'hold actual gateway response bytes', lateFulfillReturned: false,
    stages: [], stageOverflow: 0,
  };
  onRecord(record);
  let failure;
  function fail(error) {
    failure ??= error instanceof Error ? error : new Error(String(error));
    record.error = String(failure).slice(0, 500);
  }
  async function step(phase, operation) {
    const stage = {phase, state: 'pending', operationSettled: false};
    if (record.stages.length < 32) record.stages.push(stage);
    else record.stageOverflow++;
    let timer;
    const running = Promise.resolve().then(operation);
    running.then(
      () => { stage.operationSettled = true; stage.operationOutcome = 'completed'; },
      error => {
        stage.operationSettled = true;
        stage.operationOutcome = 'failed';
        stage.operationError = String(error).slice(0, 500);
      },
    );
    try {
      const value = await Promise.race([
        running,
        new Promise((_, reject) => {
          timer = setTimeout(() => {
            const error = new Error('Owner response control deadline: ' + phase);
            error.code = DEADLINE_CODE;
            reject(error);
          }, CONTROL_TIMEOUT_MS);
        }),
      ]);
      stage.state = 'completed';
      return value;
    } catch (error) {
      stage.state = error?.code === DEADLINE_CODE ? 'deadline' : 'failed';
      stage.error = String(error).slice(0, 500);
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  let release, entered, rejectReady, completed;
  const gate = new Promise(resolve => { release = resolve; });
  const readySignal = new Promise((resolve, reject) => { entered = resolve; rejectReady = reject; });
  const done = new Promise(resolve => { completed = resolve; });
  let claimed = false, closing = false, closed = false, finishPromise;
  const handlers = new Set();
  const ready = step('owner-response.ready', () => readySignal);
  // Keep the original rejection observable to the caller and finish().
  ready.catch(error => { fail(error); if (!claimed) completed(); });

  async function abort(route) {
    try { await step('route.abort', () => route.abort()); }
    catch (error) { fail(error); }
  }
  async function runRoute(route) {
    if (claimed || closing || closed || failure) {
      const error = failure ?? new Error('More than one held owner request or owner control already closing');
      fail(error);
      rejectReady(error);
      await abort(route);
      return;
    }
    claimed = true;
    try {
      record.requestId = observeRequest(route.request());
      const response = await step('route.fetch', () => route.fetch({timeout: 5000}));
      await step('owner-response.verify', () => verifyResponse(response));
      // A ready deadline must not turn a late response into a new ready signal.
      if (failure || closed) throw failure ?? new Error('Owner response control is closed');
      entered();
      await gate;
      if (failure || closed) throw failure ?? new Error('Owner response control is closed');
      try {
        // Preserve the fetched response object; never synthesize a success body.
        await step('route.fulfill', () => route.fulfill({response}));
        record.lateFulfillReturned = true;
      } catch (error) {
        // Preserve the current cancellation behavior. The product test still
        // requires the exact failed request, rendered state and finished null.
        record.lateFulfillError = String(error).slice(0, 500);
        if (error?.code === DEADLINE_CODE) throw error;
      }
    } catch (error) {
      fail(error);
      rejectReady(error);
      await abort(route);
    } finally {
      completed();
    }
  }
  function handler(route) {
    const work = runRoute(route);
    handlers.add(work);
    work.then(() => handlers.delete(work), error => {
      handlers.delete(work);
      fail(error);
    });
    return work;
  }
  function finish() {
    if (!finishPromise) finishPromise = (async () => {
      closing = true;
      release();
      try { await step('owner-response.settle', () => done); }
      catch (error) { fail(error); }
      closed = true;
      try { await step('route.unroute', () => page.unroute(pattern, handler)); }
      catch (error) { fail(error); }
      // Also observe callbacks which were already running when unroute began.
      try { await step('owner-response.handlers', () => Promise.allSettled([...handlers])); }
      catch (error) { fail(error); }
      if (failure) throw failure;
      return record;
    })();
    return finishPromise;
  }

  const installing = Promise.resolve().then(() => page.route(pattern, handler));
  try {
    await step('route.install', () => installing);
  } catch (error) {
    fail(error);
    rejectReady(error);
    if (!claimed) completed();
    // A timed-out registration may still finish later. Remove this exact
    // handler again then, and retain the actual outcome in the same record.
    installing.then(() => step('route.unroute-late', () => page.unroute(pattern, handler)))
      .catch(lateError => { fail(lateError); });
    await finish().catch(() => {});
    throw error;
  }
  return {ready, get requestId() { return record.requestId; }, finish};
}
