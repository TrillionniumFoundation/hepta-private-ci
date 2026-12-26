import assert from "node:assert/strict";
import test from "node:test";
import { PassThrough } from "node:stream";

import { browserActionDigest } from "../src/action.js";
import {
  AgentdBrowserChannel,
  BrowserAgentdService,
  ParentFinalUseAuthority,
} from "../src/agentd-service.js";
import { BrowserProfileHost } from "../src/runtime.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D5 = "5".repeat(64);
const W1 = "a".repeat(64);
const ACTION = Object.freeze({ kind: "click", selector: "#submit" });
const PAYLOAD = browserActionDigest(ACTION);

function fixture(t, { terminal = false } = {}) {
  const parentToChild = new PassThrough();
  const childToParent = new PassThrough();
  const parent = new AgentdBrowserChannel({
    input: childToParent,
    output: parentToChild,
  });
  const child = new AgentdBrowserChannel({
    input: parentToChild,
    output: childToParent,
  });
  const authority = new ParentFinalUseAuthority(child);
  const journal = new MemoryBrowserOperationJournal();
  let now = 1000;
  let dispatches = 0;
  let reconciles = 0;
  let challenges = 0;
  let requests = 0;
  const driver = {
    async start() {
      return { started: true, processId: "process.1" };
    },
    async observe() {
      return {
        pageGeneration: 1,
        documentDigest: D3,
        origin: "https://example.com",
      };
    },
    async dispatch() {
      dispatches += 1;
      return terminal
        ? { terminalObserved: true, status: "succeeded", outcomeDigest: D1 }
        : { terminalObserved: false };
    },
    async reconcile() {
      reconciles += 1;
      return { terminalObserved: true, status: "failed", outcomeDigest: D2 };
    },
    async stop() {
      return { stopped: true };
    },
  };
  const host = new BrowserProfileHost({
    driver,
    authority,
    journal,
    clock: () => now,
    setTimer: () => ({}),
    clearTimer() {},
    driverCallTimeoutMs: 1000,
  });
  const service = new BrowserAgentdService({ host, channel: child, authority });
  const running = service.run();
  t.after(async () => {
    parentToChild.end();
    await running;
    childToParent.end();
  });
  return {
    host,
    authority,
    journal,
    parent,
    get counts() {
      return { dispatches, reconciles, challenges };
    },
    advance(value) {
      now = value;
    },
    async call(method, input) {
      const requestId = `request.${++requests}`;
      await parent.send("request", requestId, { method, input });
      const first = await parent.nextFrame();
      assert.equal(first.requestId, requestId);
      if (first.kind !== "authority_challenge") return first;
      challenges += 1;
      assert.equal(method, "navigate_or_act");
      await parent.send("authority_enter", requestId, {
        authorized: true,
        requestDigest: first.payload.requestDigest,
        authorityEpoch: first.payload.authorityEpoch,
        witnessDigest: W1,
      });
      const boundary = await parent.nextFrame();
      assert.equal(boundary.kind, "dispatch_boundary");
      assert.equal(boundary.requestId, requestId);
      assert.equal(boundary.payload.localDispatchCrossed, true);
      const response = await parent.nextFrame();
      assert.equal(response.requestId, requestId);
      return response;
    },
  };
}

const owner = () => ({
  profileId: "profile.1",
  principalId: "principal.1",
  generation: 1,
});
const operation = (overrides = {}) => ({
  ...owner(),
  operationId: "operation.0",
  pageGeneration: 1,
  typedAction: ACTION,
  destinationOrigin: "https://example.com",
  finalPayloadDigest: PAYLOAD,
  effectGrantDigest: D5,
  authorityEpoch: 7,
  deadlineMs: 9000,
  ...overrides,
});

async function open(f) {
  const result = await f.call("open_profile", {
    ...owner(),
    manifestDigest: D1,
    grantDigest: D2,
    expiresAtMs: 10000,
    allowedOrigins: ["https://example.com"],
    effectGrants: [
      {
        grantDigest: D5,
        action: "click",
        destinationOrigin: "https://example.com",
        finalPayloadDigest: PAYLOAD,
        authorityEpoch: 7,
        expiresAtMs: 9500,
      },
    ],
  });
  assert.equal(result.payload.ok, true);
  assert.equal(
    (await f.call("observe_page", { ...owner(), observationBudget: 2048 }))
      .payload.ok,
    true,
  );
}

function assertStored(replay, durable, receipt) {
  assert.equal(replay.kind, "operation_replay");
  assert.deepEqual(replay.payload.result, receipt);
  assert.deepEqual(replay.payload.record, {
    kind: "BrowserStoredOperationV1",
    profileId: durable.profileId,
    principalId: durable.principalId,
    profileGeneration: durable.generation,
    operationId: durable.operationId,
    requestDigest: durable.requestDigest,
    finalPayloadDigest: durable.finalPayloadDigest,
    semanticDigest: durable.semanticDigest,
    authorityEpoch: durable.authorityEpoch,
    verifiedUseTokenWitnessDigest: durable.verifiedUseTokenWitnessDigest,
  });
}

test(
  "actual service replays expired pending and later terminal records without another challenge",
  { timeout: 2000 },
  async (t) => {
    const f = fixture(t);
    await open(f);
    const first = await f.call("navigate_or_act", operation());
    assert.equal(first.kind, "response");
    assert.equal(first.payload.result.status, "indeterminate");
    const durable = await f.journal.getOperation("profile.1", 1, "operation.0");
    f.advance(10001);
    assertStored(
      await f.call("navigate_or_act", operation()),
      durable,
      first.payload.result,
    );
    assert.deepEqual(f.counts, { dispatches: 1, reconciles: 0, challenges: 1 });
    const observed = await f.call("reconcile_operation", operation());
    assert.equal(observed.kind, "response");
    assert.equal(observed.payload.result.status, "failed");
    const terminal = await f.journal.getOperation(
      "profile.1",
      1,
      "operation.0",
    );
    assertStored(
      await f.call("navigate_or_act", operation()),
      terminal,
      observed.payload.result,
    );
    assert.deepEqual(f.counts, { dispatches: 1, reconciles: 1, challenges: 1 });
  },
);

test(
  "service replay evidence comes from the durable tombstone after terminal cache eviction",
  { timeout: 5000 },
  async (t) => {
    const f = fixture(t, { terminal: true });
    await open(f);
    let first;
    for (let index = 0; index < 257; index += 1) {
      const response = await f.call(
        "navigate_or_act",
        operation({ operationId: `operation.${index}` }),
      );
      assert.equal(response.kind, "response");
      assert.equal(response.payload.result.terminalObserved, true);
      if (index === 0) first = response.payload.result;
    }
    const durable = await f.journal.getOperation("profile.1", 1, "operation.0");
    f.advance(10001);
    assertStored(await f.call("navigate_or_act", operation()), durable, first);
    assert.deepEqual(f.counts, {
      dispatches: 257,
      reconciles: 0,
      challenges: 257,
    });
  },
);

test(
  "actual matched-record path rejects changed identity, payload or lifetime without replaying or redispatching",
  { timeout: 2000 },
  async (t) => {
    const f = fixture(t);
    await open(f);
    const first = await f.call("navigate_or_act", operation());
    f.advance(10001);
    const changed = { kind: "click", selector: "#other" };
    for (const delta of [
      { operationId: "operation.new" },
      { principalId: "principal.other" },
      { generation: 2 },
      { deadlineMs: 8999 },
      {
        typedAction: changed,
        finalPayloadDigest: browserActionDigest(changed),
      },
    ]) {
      const rejected = await f.call("navigate_or_act", operation(delta));
      assert.equal(rejected.kind, "response");
      assert.equal(rejected.payload.ok, false);
    }
    const durable = await f.journal.getOperation("profile.1", 1, "operation.0");
    assertStored(
      await f.call("navigate_or_act", operation()),
      durable,
      first.payload.result,
    );
    assert.deepEqual(f.counts, { dispatches: 1, reconciles: 0, challenges: 1 });
  },
);

test(
  "ParentFinalUseAuthority cannot turn a challenged request into a stored replay or reenter after replay",
  { timeout: 2000 },
  async (t) => {
    const f = fixture(t);
    await open(f);
    const first = await f.call("navigate_or_act", operation());
    const durable = await f.journal.getOperation("profile.1", 1, "operation.0");
    const stored = {
      kind: "BrowserStoredOperationV1",
      profileId: durable.profileId,
      principalId: durable.principalId,
      profileGeneration: durable.generation,
      operationId: durable.operationId,
      requestDigest: durable.requestDigest,
      finalPayloadDigest: durable.finalPayloadDigest,
      semanticDigest: durable.semanticDigest,
      authorityEpoch: durable.authorityEpoch,
      verifiedUseTokenWitnessDigest: durable.verifiedUseTokenWitnessDigest,
      receipt: first.payload.result,
    };
    const isolatedInput = new PassThrough();
    const isolatedOutput = new PassThrough();
    const child = new AgentdBrowserChannel({
      input: isolatedInput,
      output: isolatedOutput,
    });
    const parent = new AgentdBrowserChannel({
      input: isolatedOutput,
      output: isolatedInput,
    });
    const authority = new ParentFinalUseAuthority(child);
    await authority.withRequest("isolated.replay", async () => {
      assert.equal(
        authority.retainedObservation(stored).receipt,
        stored.receipt,
      );
      assert.throws(
        () => authority.retainedObservation(stored),
        /cannot follow/,
      );
      await assert.rejects(
        authority.withVerifiedUse(
          { requestDigest: durable.requestDigest, authorityEpoch: 7 },
          () => {
            throw new Error("must not enter");
          },
        ),
        /more than once/,
      );
    });
    const challenged = authority.withRequest("isolated.challenge", async () => {
      await assert.rejects(
        authority.withVerifiedUse(
          { requestDigest: durable.requestDigest, authorityEpoch: 7 },
          () => {
            throw new Error("must not enter");
          },
        ),
        /denied/,
      );
      assert.throws(
        () => authority.retainedObservation(stored),
        /cannot follow/,
      );
    });
    const challenge = await parent.nextFrame();
    assert.equal(challenge.kind, "authority_challenge");
    await parent.send("authority_enter", "isolated.challenge", {
      authorized: false,
    });
    await challenged;
    assert.throws(() => authority.retainedObservation(stored), /cannot follow/);
    isolatedInput.end();
    isolatedOutput.end();
    assert.deepEqual(f.counts, { dispatches: 1, reconciles: 0, challenges: 1 });
  },
);
