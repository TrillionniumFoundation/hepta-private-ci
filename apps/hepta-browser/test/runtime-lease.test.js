import assert from "node:assert/strict";
import test from "node:test";

import { browserActionDigest } from "../src/action.js";
import { BrowserProfileHost } from "../src/runtime.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D5 = "5".repeat(64);
const W1 = "a".repeat(64);

function navigationAction(url = "https://example.com/path") {
  return Object.freeze({
    kind: "navigate",
    url,
    policyDigest: D1,
    expectedRevision: 7,
  });
}

const NAV = navigationAction();
const NAV_DIGEST = browserActionDigest(NAV);

function effectGrant(overrides = {}) {
  return {
    grantDigest: D5,
    action: "navigate",
    destinationOrigin: "https://example.com",
    finalPayloadDigest: NAV_DIGEST,
    authorityEpoch: 7,
    expiresAtMs: 9_500,
    ...overrides,
  };
}

function input(overrides = {}) {
  return {
    profileId: "profile.1",
    principalId: "principal.1",
    manifestDigest: D1,
    grantDigest: D2,
    generation: 1,
    expiresAtMs: 10_000,
    allowedOrigins: ["https://example.com"],
    effectGrants: [effectGrant()],
    ...overrides,
  };
}

function authority({ authorized = true, witnessDigest = W1, delay = 0 } = {}) {
  let calls = 0;
  return {
    get calls() {
      return calls;
    },
    async withVerifiedUse(request, consumer) {
      calls += 1;
      if (delay) await new Promise((resolve) => setTimeout(resolve, delay));
      if (!authorized) throw new TypeError("final-use authority was denied");
      return consumer({
        authorized: true,
        witnessDigest,
        authorityEpoch: request.authorityEpoch,
        requestDigest: request.requestDigest,
      });
    },
  };
}

function driver({ terminalOnReconcile = true, dispatchImpl } = {}) {
  let dispatchCalls = 0;
  let stopCalls = 0;
  return {
    get actCalls() {
      return dispatchCalls;
    },
    get dispatchCalls() {
      return dispatchCalls;
    },
    get stopCalls() {
      return stopCalls;
    },
    async start() {
      return { started: true, processId: "servo.process.1" };
    },
    async observe() {
      return {
        pageGeneration: 1,
        documentDigest: D3,
        origin: "https://example.com",
      };
    },
    async dispatch(semantics, context) {
      dispatchCalls += 1;
      if (dispatchImpl) return dispatchImpl(semantics, context);
      return { terminalObserved: false };
    },
    async reconcile() {
      return terminalOnReconcile
        ? { terminalObserved: true, status: "succeeded", outcomeDigest: D1 }
        : { terminalObserved: false };
    },
    async stop() {
      stopCalls += 1;
      return { stopped: true };
    },
  };
}

function operation(overrides = {}) {
  return {
    profileId: "profile.1",
    principalId: "principal.1",
    generation: 1,
    operationId: "operation.1",
    pageGeneration: 1,
    typedAction: NAV,
    destinationOrigin: "https://example.com",
    finalPayloadDigest: NAV_DIGEST,
    effectGrantDigest: D5,
    authorityEpoch: 7,
    deadlineMs: 9_000,
    ...overrides,
  };
}

function controlledLeaseHost({
  fakeDriver = driver(),
  journal,
  finalAuthority = authority(),
} = {}) {
  let now = 1_000;
  let scheduled = null;
  const host = new BrowserProfileHost({
    driver: fakeDriver,
    authority: finalAuthority,
    journal: journal ?? new MemoryBrowserOperationJournal(),
    clock: () => now,
    setTimer(callback, delayMs) {
      scheduled = { callback, delayMs };
      return scheduled;
    },
    clearTimer(handle) {
      if (scheduled === handle) scheduled = null;
    },
    driverCallTimeoutMs: 50,
  });
  return {
    host,
    fakeDriver,
    finalAuthority,
    advance(value) {
      now = value;
    },
    fire() {
      assert.notEqual(scheduled, null);
      const timer = scheduled;
      scheduled = null;
      timer.callback();
    },
  };
}

test("expired exact identities replay without reopening new-effect admission", async () => {
  const fixture = controlledLeaseHost();
  const { host, fakeDriver, finalAuthority } = fixture;
  await host.openProfile(input());
  await host.observePage({
    profileId: "profile.1",
    principalId: "principal.1",
    generation: 1,
    observationBudget: 2048,
  });
  const first = await host.navigateOrAct(operation());
  fixture.advance(9_500);
  assert.deepEqual(await host.navigateOrAct(operation()), first);
  await assert.rejects(
    host.navigateOrAct(operation({ operationId: "operation.new" })),
    /effect grant has expired|deadlineMs has expired/,
  );
  fixture.advance(10_000);
  fixture.fire();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(fakeDriver.stopCalls, 1);
  assert.deepEqual(await host.navigateOrAct(operation()), first);
  await assert.rejects(
    host.navigateOrAct(operation({ operationId: "operation.new" })),
    /profile grant has expired|execution is fenced/,
  );
  await assert.rejects(
    host.navigateOrAct(operation({ deadlineMs: 8_999 })),
    /changed semantics/,
  );
  assert.equal(finalAuthority.calls, 1);
  assert.equal(fakeDriver.dispatchCalls, 1);
});

test("expired durable tombstone replay binds the original page instead of the current page", async () => {
  const fakeDriver = driver({
    dispatchImpl: async () => ({
      terminalObserved: true,
      status: "succeeded",
      outcomeDigest: D1,
    }),
  });
  let pageGeneration = 0;
  fakeDriver.observe = async () => ({
    pageGeneration: ++pageGeneration,
    documentDigest: pageGeneration === 1 ? D3 : D2,
    origin: "https://example.com",
  });
  const fixture = controlledLeaseHost({ fakeDriver });
  const { host, finalAuthority } = fixture;
  await host.openProfile(input());
  const observe = () =>
    host.observePage({
      profileId: "profile.1",
      principalId: "principal.1",
      generation: 1,
      observationBudget: 2048,
    });
  await observe();
  let first;
  for (let index = 0; index < 257; index += 1) {
    const receipt = await host.navigateOrAct(
      operation({ operationId: `operation.${index}` }),
    );
    if (index === 0) first = receipt;
  }
  await observe();
  fixture.advance(10_000);
  fixture.fire();
  await new Promise((resolve) => setImmediate(resolve));
  const replay = await host.navigateOrAct(
    operation({ operationId: "operation.0" }),
  );
  assert.deepEqual(replay, first);
  await assert.rejects(
    host.navigateOrAct(
      operation({ operationId: "operation.0", pageGeneration: 2 }),
    ),
    /stale page generation|changed semantics|semantic digest mismatch/,
  );
  await assert.rejects(
    host.navigateOrAct(
      operation({ operationId: "operation.0", deadlineMs: 8_999 }),
    ),
    /changed semantics/,
  );
  assert.equal(finalAuthority.calls, 257);
  assert.equal(fakeDriver.dispatchCalls, 257);
  assert.equal(fakeDriver.stopCalls, 1);
});

test("physical profile lease fences and stops the worker at expiry", async () => {
  let now = 1_000;
  let scheduled = null;
  const fakeDriver = driver();
  const host = new BrowserProfileHost({
    driver: fakeDriver,
    authority: authority(),
    journal: new MemoryBrowserOperationJournal(),
    clock: () => now,
    setTimer(callback, delayMs) {
      scheduled = { callback, delayMs };
      return scheduled;
    },
    clearTimer(handle) {
      if (scheduled === handle) scheduled = null;
    },
    driverCallTimeoutMs: 50,
  });
  await host.openProfile(input());
  assert.equal(scheduled.delayMs, 9_000);
  now = 10_000;
  const callback = scheduled.callback;
  callback();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(fakeDriver.stopCalls, 1);
  await assert.rejects(
    host.admitEffectGrant({
      profileId: "profile.1",
      principalId: "principal.1",
      generation: 1,
      effectGrant: effectGrant({ grantDigest: "6".repeat(64) }),
    }),
    /expired|fenced/,
  );
  const result = await host.closeProfile({
    profileId: "profile.1",
    principalId: "principal.1",
    generation: 1,
  });
  assert.equal(result.executionStopped, true);
  assert.equal(result.retired, true);
  assert.equal(fakeDriver.stopCalls, 1);
});

test("lease expiry stops while durable dispatch is blocked and fences its later continuation", async () => {
  const journal = new MemoryBrowserOperationJournal();
  const recordDispatch = journal.recordDispatch.bind(journal);
  let reached;
  let release;
  const entered = new Promise((resolve) => {
    reached = resolve;
  });
  const pending = new Promise((resolve) => {
    release = resolve;
  });
  journal.recordDispatch = async (record) => {
    reached();
    await pending;
    return recordDispatch(record);
  };
  const fixture = controlledLeaseHost({ journal });
  const { host, fakeDriver, finalAuthority } = fixture;
  await host.openProfile(input());
  await host.observePage({
    profileId: "profile.1",
    principalId: "principal.1",
    generation: 1,
    observationBudget: 2048,
  });
  const effect = host.navigateOrAct(operation());
  await entered;
  fixture.advance(10_000);
  fixture.fire();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(fakeDriver.stopCalls, 1);
  assert.equal(fakeDriver.dispatchCalls, 0);
  release();
  const result = await effect;
  assert.equal(result.terminalObserved, false);
  assert.equal(result.status, "indeterminate");
  assert.deepEqual(await host.navigateOrAct(operation()), result);
  const durable = await journal.getOperation("profile.1", 1, "operation.1");
  assert.equal(durable.terminalObserved, false);
  assert.equal(fakeDriver.dispatchCalls, 0);
  assert.equal(finalAuthority.calls, 1);
  await assert.rejects(
    host.closeProfile({
      profileId: "profile.1",
      principalId: "principal.1",
      generation: 1,
    }),
    /requiring reconciliation/,
  );
});

test("failed or unconfirmed lease stop keeps the same profile fenced until confirmed cleanup", async () => {
  const fakeDriver = driver();
  let stopCalls = 0;
  fakeDriver.stop = async () => {
    stopCalls += 1;
    if (stopCalls === 1) throw new Error("controlled stop observation failure");
    return { stopped: stopCalls === 3 };
  };
  const fixture = controlledLeaseHost({ fakeDriver });
  const { host } = fixture;
  await host.openProfile(input());
  fixture.advance(10_000);
  fixture.fire();
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(stopCalls, 1);
  await assert.rejects(
    host.openProfile(input({ expiresAtMs: 20_000, effectGrants: [] })),
    /already open/,
  );
  await assert.rejects(
    host.navigateOrAct(operation({ operationId: "operation.new" })),
    /expired|fenced/,
  );
  const close = () =>
    host.closeProfile({
      profileId: "profile.1",
      principalId: "principal.1",
      generation: 1,
    });
  await assert.rejects(close(), /did not observe profile stop/);
  assert.equal(stopCalls, 2);
  await assert.rejects(
    host.openProfile(input({ expiresAtMs: 20_000, effectGrants: [] })),
    /already open/,
  );
  const result = await close();
  assert.equal(result.executionStopped, true);
  assert.equal(result.retired, true);
  assert.equal(stopCalls, 3);
});
