import assert from "node:assert/strict";
import test from "node:test";

import { browserActionDigest } from "../src/action.js";
import { buildNavigationIntent } from "../src/browser.js";
import { buildNavigationEffectRequest } from "../src/bridge.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";
import { BrowserProfileHost } from "../src/runtime.js";
import { normalizePageObservation } from "../src/semantic-observation.js";
import { canonicalWorkerJson, workerPayloadDigest } from "../src/worker-protocol.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D5 = "5".repeat(64);
const W1 = "a".repeat(64);
const SCHEMA = "hepta.browser.observation-snapshot.v1";
const SEMANTIC = {
  controls: [],
  forms: [],
  links: [],
  schema: "hepta.browser.semantic-observation.v1",
  title: "Example",
  truncated: false,
  viewport: { height: 720, width: 1280 },
  visibleText: "hello",
};
const NAV = {
  kind: "navigate",
  url: "https://example.test/path",
  policyDigest: D1,
  expectedRevision: 7,
};
const IDENTITY = {
  profileId: "profile.semantic",
  principalId: "principal.semantic",
  generation: 1,
};
const OBSERVE = { ...IDENTITY, observationBudget: 2048 };

function snapshot(overrides = {}) {
  const value = {
    origin: "https://example.test",
    pageGeneration: 3,
    physicalDocumentDigest: D1,
    observationRevision: 1,
    semanticObservation: structuredClone(SEMANTIC),
    ...overrides,
  };
  value.semanticDigest = workerPayloadDigest(value.semanticObservation);
  value.documentDigest = workerPayloadDigest({
    schema: SCHEMA,
    origin: value.origin,
    pageGeneration: value.pageGeneration,
    physicalDocumentDigest: value.physicalDocumentDigest,
    observationRevision: value.observationRevision,
    semanticDigest: value.semanticDigest,
  });
  return value;
}

function operation(page, overrides = {}) {
  return {
    ...IDENTITY,
    operationId: "operation.semantic",
    pageGeneration: page.pageGeneration,
    expectedDocumentDigest: page.documentDigest,
    typedAction: NAV,
    destinationOrigin: "https://example.test",
    finalPayloadDigest: browserActionDigest(NAV),
    effectGrantDigest: D5,
    authorityEpoch: 7,
    deadlineMs: 9_000,
    ...overrides,
  };
}

async function prepared(observations, journal = new MemoryBrowserOperationJournal()) {
  const calls = { authority: 0, dispatch: [], observe: 0 };
  const host = new BrowserProfileHost({
    driver: {
      async start() { return { started: true, processId: "servo.semantic" }; },
      async observe() {
        const result = observations[calls.observe];
        calls.observe += 1;
        return result;
      },
      async dispatch(semantics) {
        calls.dispatch.push(semantics);
        return { terminalObserved: true, status: "succeeded", outcomeDigest: D2 };
      },
      async reconcile() {
        return { terminalObserved: true, status: "succeeded", outcomeDigest: D2 };
      },
      async stop() { return { stopped: true }; },
    },
    authority: {
      async withVerifiedUse(request, consumer) {
        calls.authority += 1;
        return consumer({
          authorized: true,
          witnessDigest: W1,
          authorityEpoch: request.authorityEpoch,
          requestDigest: request.requestDigest,
        });
      },
    },
    journal,
    clock: () => 1_000,
    setTimer: () => null,
    clearTimer: () => {},
  });
  const session = await host.openProfile({
    ...IDENTITY,
    manifestDigest: D1,
    grantDigest: D2,
    expiresAtMs: 10_000,
    allowedOrigins: ["https://example.test"],
    effectGrants: [{
      grantDigest: D5,
      action: "navigate",
      destinationOrigin: "https://example.test",
      finalPayloadDigest: browserActionDigest(NAV),
      authorityEpoch: 7,
      expiresAtMs: 9_500,
    }],
  });
  return { host, calls, session, journal };
}

test("observation snapshot canonical bytes match the independent Rust vector", () => {
  const value = {
    schema: SCHEMA,
    origin: "https://example.test",
    pageGeneration: 3,
    physicalDocumentDigest: D1,
    observationRevision: 1,
    semanticDigest: D2,
  };
  assert.equal(
    canonicalWorkerJson(value),
    '{"observationRevision":1,"origin":"https://example.test","pageGeneration":3,"physicalDocumentDigest":"' +
      D1 + '","schema":"hepta.browser.observation-snapshot.v1","semanticDigest":"' + D2 + '"}',
  );
  assert.equal(
    workerPayloadDigest(value),
    "19ad22d11c36b045d54d761c4b3c195b96dd29b6095c203be9590404b3d9755c",
  );
});

test("same physical page can publish a newer immutable semantic snapshot", async () => {
  const first = snapshot();
  const next = snapshot({ observationRevision: 2 });
  const { host } = await prepared([first, next]);
  const page = await host.observePage(OBSERVE);
  assert.equal(page.semanticDigest, first.semanticDigest);
  assert.deepEqual(page.semanticObservation, SEMANTIC);
  assert.equal(page.physicalDocumentDigest, D1);
  assert.equal(page.observationRevision, 1);
  assert.equal(page.pageGeneration, 3);
  assert.ok(Object.isFrozen(page.semanticObservation.viewport));
  first.semanticObservation.visibleText = "mutated after observation";
  assert.equal(page.semanticObservation.visibleText, "hello");
  const newer = await host.observePage(OBSERVE);
  assert.equal(newer.pageGeneration, page.pageGeneration);
  assert.equal(newer.observationRevision, 2);
  assert.notEqual(newer.documentDigest, page.documentDigest);
  assert.equal(newer.semanticDigest, page.semanticDigest);
});

test("semantic observation digest and budget fail closed", async () => {
  const good = snapshot();
  const { host } = await prepared([
    { ...good, semanticDigest: D1 },
    good,
    good,
  ]);
  await assert.rejects(host.observePage(OBSERVE), /semantic observation digest mismatch/);
  await assert.rejects(
    host.observePage({ ...OBSERVE, observationBudget: 8 }),
    /semanticObservation exceeds the admitted observation budget/,
  );
  const page = await host.observePage(OBSERVE);
  assert.deepEqual(page.semanticObservation, SEMANTIC);
  assert.equal(page.observationRevision, 1);
});

test("snapshot validation rejects missing identity, regressions, mismatched hashes and downgrade", () => {
  const state = { pageGeneration: 3, observationRevision: 1, physicalDocumentDigest: D1 };
  const next = snapshot({ observationRevision: 2 });
  for (const [value, reason] of [
    [{ ...next, observationRevision: 0 }, /positive safe integer/],
    [snapshot(), /revision did not advance/],
    [{ ...next, observationRevision: Number.MAX_SAFE_INTEGER + 1 }, /positive safe integer/],
    [snapshot({ observationRevision: 2, pageGeneration: 2 }), /page generation regressed/],
    [snapshot({ observationRevision: 2, physicalDocumentDigest: D2 }), /physical document changed/],
    [{ ...next, physicalDocumentDigest: undefined }, /physicalDocumentDigest/],
    [{ ...next, semanticObservation: undefined }, /semanticObservation/],
    [{ ...next, documentDigest: D2 }, /snapshot document digest mismatch/],
    [{ ...next, origin: "https://example.test/" }, /origin must be canonical/],
    [{ pageGeneration: 4, documentDigest: D3, origin: "https://example.test" }, /cannot downgrade/],
  ]) {
    assert.throws(() => normalizePageObservation(value, state, 2048), reason);
  }
  const advanced = snapshot({ observationRevision: 2, pageGeneration: 4, physicalDocumentDigest: D2 });
  assert.deepEqual(normalizePageObservation(advanced, state, 2048), advanced);
});

test("new semantic admission requires the caller snapshot and keeps request semantics unchanged", async () => {
  const first = snapshot();
  const next = snapshot({ observationRevision: 2 });
  const { host, calls } = await prepared([first, next]);
  await host.observePage(OBSERVE);
  await host.observePage(OBSERVE);
  await assert.rejects(
    host.navigateOrAct(operation(first, { expectedDocumentDigest: undefined })),
    /expectedDocumentDigest is required/,
  );
  await assert.rejects(host.navigateOrAct(operation(first)), /stale observed document digest/);
  assert.deepEqual(calls.dispatch, []);
  assert.equal(calls.authority, 0);
  const receipt = await host.navigateOrAct(operation(next));
  assert.equal(receipt.status, "succeeded");
  assert.equal(calls.authority, 1);
  assert.deepEqual(calls.dispatch, [{
    profileId: IDENTITY.profileId,
    principalId: IDENTITY.principalId,
    processId: "servo.semantic",
    profileGeneration: 1,
    pageGeneration: 3,
    documentDigest: next.documentDigest,
    operationId: "operation.semantic",
    action: "navigate",
    typedAction: NAV,
    destinationOrigin: "https://example.test",
    finalPayloadDigest: browserActionDigest(NAV),
    profileGrantDigest: D2,
    effectGrantDigest: D5,
    authorityEpoch: 7,
    deadlineMs: 9_000,
    verifiedUseTokenWitnessDigest: W1,
  }]);
});

test("original snapshot replay survives a newer observation and durable rehydration", async () => {
  const first = snapshot();
  const next = snapshot({ observationRevision: 2 });
  const { host, calls, journal } = await prepared([first, next]);
  await host.observePage(OBSERVE);
  const request = operation(first);
  const original = await host.navigateOrAct(request);
  await host.observePage(OBSERVE);
  assert.deepEqual(await host.navigateOrAct(request), original);
  const legacyRequest = { ...request };
  delete legacyRequest.expectedDocumentDigest;
  assert.deepEqual(await host.navigateOrAct(legacyRequest), original);
  await assert.rejects(
    host.navigateOrAct({ ...request, expectedDocumentDigest: next.documentDigest }),
    /replay changed the observed document digest/,
  );
  assert.equal(calls.dispatch.length, 1);
  assert.equal(calls.authority, 1);
  const recovered = await prepared([snapshot({ observationRevision: 3 })], journal);
  await recovered.host.observePage(OBSERVE);
  assert.deepEqual(await recovered.host.navigateOrAct(legacyRequest), original);
  assert.deepEqual(await recovered.host.navigateOrAct(request), original);
  assert.deepEqual(await recovered.host.reconcilePersistedOperation(request), original);
  await assert.rejects(
    recovered.host.reconcilePersistedOperation({
      ...request, expectedDocumentDigest: next.documentDigest,
    }),
    /stale observed document digest/,
  );
  assert.deepEqual(recovered.calls.dispatch, []);
  assert.equal(recovered.calls.authority, 0);
});

test("navigation bridge carries the exact semantic snapshot into real host admission", async () => {
  const observed = snapshot();
  const { host, session, calls } = await prepared([observed]);
  const page = await host.observePage(OBSERVE);
  const request = buildNavigationEffectRequest({
    session,
    page,
    intent: buildNavigationIntent({
      navigationId: "navigation.semantic",
      tabId: "tab.semantic",
      url: NAV.url,
      policyDigest: D1,
      expectedRevision: 7,
    }),
    effectGrantDigest: D5,
    authorityEpoch: 7,
    deadlineMs: 9_000,
  });
  assert.equal(request.expectedDocumentDigest, page.documentDigest);
  assert.equal((await host.navigateOrAct(request)).status, "succeeded");
  assert.equal(calls.dispatch[0].documentDigest, page.documentDigest);
});

test("legacy observation and request contract remain available before semantic mode", async () => {
  const legacy = { pageGeneration: 3, documentDigest: D3, origin: "https://example.test" };
  const semantic = snapshot();
  const { host, calls } = await prepared([legacy, legacy, semantic, { ...legacy, pageGeneration: 4 }]);
  const page = await host.observePage(OBSERVE);
  assert.deepEqual(page, {
    kind: "PageObservationV1",
    profileId: IDENTITY.profileId,
    processId: "servo.semantic",
    profileGeneration: 1,
    pageGeneration: 3,
    documentDigest: D3,
    origin: "https://example.test",
    originAllowed: true,
    quarantined: false,
    terminalObserved: true,
    networkAuthority: false,
    filesystemAuthority: false,
    credentialExportAuthority: false,
  });
  const request = operation(legacy);
  delete request.expectedDocumentDigest;
  assert.equal((await host.navigateOrAct(request)).status, "succeeded");
  await assert.rejects(host.observePage(OBSERVE), /page generation did not advance/);
  assert.equal((await host.observePage(OBSERVE)).observationRevision, 1);
  await assert.rejects(host.observePage(OBSERVE), /cannot downgrade/);
  assert.equal(calls.dispatch.length, 1);
});

test("semantic snapshot bytes stay bounded and quarantine never grants an effect", async () => {
  const oversized = snapshot({ semanticObservation: { text: "x".repeat(262_144) } });
  assert.throws(
    () => normalizePageObservation(
      oversized,
      { pageGeneration: 0, observationRevision: 0, physicalDocumentDigest: null },
      1_000_000,
    ),
    /semanticObservation exceeds/,
  );
  const foreign = snapshot({ origin: "https://other.test" });
  const { host, calls } = await prepared([foreign]);
  const page = await host.observePage(OBSERVE);
  assert.equal(page.originAllowed, false);
  assert.equal(page.quarantined, true);
  await assert.rejects(host.navigateOrAct(operation(foreign)), /stale page generation/);
  assert.equal(calls.authority, 0);
  assert.deepEqual(calls.dispatch, []);
});
