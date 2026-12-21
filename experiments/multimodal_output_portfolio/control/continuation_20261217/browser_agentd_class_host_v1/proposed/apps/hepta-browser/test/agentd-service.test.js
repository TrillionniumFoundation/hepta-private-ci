import assert from "node:assert/strict";
import test from "node:test";
import { PassThrough } from "node:stream";

import {
  AgentdBrowserChannel,
  BrowserAgentdService,
  ParentFinalUseAuthority,
} from "../src/agentd-service.js";
import {
  buildAgentdBrowserFrame,
  encodeAgentdBrowserFrame,
  normalizeAgentdBrowserFrame,
} from "../src/agentd-protocol.js";

import { browserActionDigest } from "../src/action.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";
import { BrowserProfileHost } from "../src/runtime.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D5 = "5".repeat(64);
const W1 = "a".repeat(64);

function fakeHost(authority, events) {
  return {
    async openProfile(input) {
      return { kind: "opened", profileId: input.profileId };
    },
    async admitEffectGrant(input) {
      return { kind: "grant", profileId: input.profileId };
    },
    async observePage(input) {
      return { kind: "page", profileId: input.profileId };
    },
    async navigateOrAct(input) {
      events.push("host_admitted");
      return authority.withVerifiedUse(
        {
          requestDigest: D1,
          authorityEpoch: 7,
          operationId: input.operationId,
        },
        async (witness) => {
          events.push("inside_fence");
          assert.equal(witness.witnessDigest, W1);
          // This resolves at the durable/local-dispatch boundary. Remote page
          // terminality is deliberately not part of the authority callback.
          return {
            kind: "BrowserEffectObservationV1",
            status: "indeterminate",
            terminalObserved: false,
          };
        },
      );
    },
    async reconcileOperation(input) {
      return { kind: "reconciled", operationId: input.operationId };
    },
    async reconcilePersistedOperation(input) {
      return { kind: "persisted", operationId: input.operationId };
    },
    async closeProfile(input) {
      return { kind: "closed", profileId: input.profileId };
    },
  };
}

function pairedChannels() {
  const parentToChild = new PassThrough();
  const childToParent = new PassThrough();
  return {
    parent: new AgentdBrowserChannel({
      input: childToParent,
      output: parentToChild,
    }),
    child: new AgentdBrowserChannel({
      input: parentToChild,
      output: childToParent,
    }),
    close() {
      parentToChild.end();
      childToParent.end();
    },
  };
}

test("navigate request challenges Agentd before local dispatch and reports the boundary before response", async () => {
  const channels = pairedChannels();
  const events = [];
  const authority = new ParentFinalUseAuthority(channels.child);
  const service = new BrowserAgentdService({
    host: fakeHost(authority, events),
    channel: channels.child,
    authority,
  });
  const running = service.run();

  await channels.parent.send("request", "request.1", {
    method: "navigate_or_act",
    input: { operationId: "operation.1" },
  });

  const challenge = await channels.parent.nextFrame();
  assert.equal(challenge.kind, "authority_challenge");
  assert.equal(challenge.requestId, "request.1");
  assert.equal(challenge.payload.requestDigest, D1);
  assert.equal(challenge.payload.authorityEpoch, 7);
  assert.deepEqual(events, ["host_admitted"]);

  await channels.parent.send("authority_enter", "request.1", {
    authorized: true,
    witnessDigest: W1,
    authorityEpoch: 7,
    requestDigest: D1,
  });

  const boundary = await channels.parent.nextFrame();
  assert.equal(boundary.kind, "dispatch_boundary");
  assert.equal(boundary.payload.localDispatchCrossed, true);
  assert.equal(boundary.payload.requestDigest, D1);
  assert.deepEqual(events, ["host_admitted", "inside_fence"]);

  const response = await channels.parent.nextFrame();
  assert.equal(response.kind, "response");
  assert.equal(response.payload.ok, true);
  assert.equal(response.payload.result.status, "indeterminate");

  channels.close();
  await running;
});

test("authority witness drift fails closed without a dispatch-boundary acknowledgement", async () => {
  const channels = pairedChannels();
  const events = [];
  const authority = new ParentFinalUseAuthority(channels.child);
  const service = new BrowserAgentdService({
    host: fakeHost(authority, events),
    channel: channels.child,
    authority,
  });
  const running = service.run();

  await channels.parent.send("request", "request.2", {
    method: "navigate_or_act",
    input: { operationId: "operation.2" },
  });
  const challenge = await channels.parent.nextFrame();
  assert.equal(challenge.kind, "authority_challenge");

  await channels.parent.send("authority_enter", "request.2", {
    authorized: true,
    witnessDigest: W1,
    authorityEpoch: 8,
    requestDigest: D1,
  });
  const response = await channels.parent.nextFrame();
  assert.equal(response.kind, "response");
  assert.equal(response.payload.ok, false);
  assert.match(response.payload.error, /does not bind/);
  assert.deepEqual(events, ["host_admitted"]);

  channels.close();
  await running;
});

test("Agentd service protocol rejects payload digest drift", () => {
  const frame = buildAgentdBrowserFrame({
    sequence: 1,
    kind: "request",
    requestId: "request.3",
    payload: { method: "observe_page", input: { profileId: "profile.1" } },
  });
  assert.throws(
    () => normalizeAgentdBrowserFrame({ ...frame, payloadDigest: D1 }),
    /payload digest mismatch/,
  );
  const encoded = encodeAgentdBrowserFrame(frame);
  assert.equal(encoded.readUInt32BE(0), encoded.length - 4);
});

const REAL_NAVIGATION = Object.freeze({
  kind: "navigate",
  url: "https://example.com/path",
  policyDigest: D1,
  expectedRevision: 7,
});
const REAL_NAVIGATION_DIGEST = browserActionDigest(REAL_NAVIGATION);
const NO_AUTHORITY = Object.freeze({
  networkAuthority: false,
  filesystemAuthority: false,
  credentialExportAuthority: false,
});

function realProfileInput(effectGrants = []) {
  return {
    profileId: "profile.real",
    principalId: "principal.real",
    manifestDigest: D1,
    grantDigest: D2,
    generation: 1,
    expiresAtMs: 10_000,
    allowedOrigins: ["https://example.com"],
    effectGrants,
  };
}

function realHost(channels) {
  const calls = [];
  const journal = new MemoryBrowserOperationJournal();
  const authority = new ParentFinalUseAuthority(channels.child);
  const driver = {
    async start() {
      calls.push("start");
      return { started: true, processId: "process.real" };
    },
    async observe() {
      calls.push("observe");
      return {
        pageGeneration: 1,
        documentDigest: D3,
        origin: "https://example.com",
      };
    },
    async dispatch() {
      calls.push("dispatch");
      return { terminalObserved: false };
    },
    async reconcile() {
      calls.push("reconcile");
      return {
        terminalObserved: true,
        status: "succeeded",
        outcomeDigest: D1,
      };
    },
    async stop() {
      calls.push("stop");
      return { stopped: true };
    },
  };
  const host = new BrowserProfileHost({
    driver,
    authority,
    journal,
    clock: () => 1_000,
  });
  return { host, authority, journal, calls };
}

async function serviceResponse(channel, requestId, method, input) {
  await channel.send("request", requestId, { method, input });
  const frame = await channel.nextFrame();
  assert.equal(frame?.kind, "response");
  assert.equal(frame.requestId, requestId);
  return frame.payload;
}

test("real BrowserProfileHost serves open, observe, and close through Agentd", async () => {
  const channels = pairedChannels();
  let running;
  try {
    const { host, authority, calls } = realHost(channels);
    const service = new BrowserAgentdService({
      host,
      channel: channels.child,
      authority,
    });
    running = service.run();
    const profile = realProfileInput();

    assert.deepEqual(
      await serviceResponse(channels.parent, "real.open", "open_profile", profile),
      {
        ok: true,
        result: {
          kind: "BrowserSessionV1",
          profileId: profile.profileId,
          principalId: profile.principalId,
          processId: "process.real",
          generation: 1,
          manifestDigest: D1,
          grantDigest: D2,
          expiresAtMs: 10_000,
          effectGrantCount: 0,
          ...NO_AUTHORITY,
        },
      },
    );
    assert.deepEqual(
      await serviceResponse(channels.parent, "real.observe", "observe_page", {
        profileId: profile.profileId,
        principalId: profile.principalId,
        generation: 1,
        observationBudget: 128,
      }),
      {
        ok: true,
        result: {
          kind: "PageObservationV1",
          profileId: profile.profileId,
          processId: "process.real",
          profileGeneration: 1,
          pageGeneration: 1,
          documentDigest: D3,
          origin: "https://example.com",
          originAllowed: true,
          quarantined: false,
          terminalObserved: true,
          ...NO_AUTHORITY,
        },
      },
    );
    assert.deepEqual(
      await serviceResponse(channels.parent, "real.close", "close_profile", {
        profileId: profile.profileId,
        principalId: profile.principalId,
        generation: 1,
      }),
      {
        ok: true,
        result: {
          kind: "BrowserProfileClosedV1",
          profileId: profile.profileId,
          processId: "process.real",
          generation: 1,
          terminalObserved: true,
          ...NO_AUTHORITY,
        },
      },
    );
    assert.deepEqual(calls, ["start", "observe", "stop"]);
  } finally {
    channels.close();
    if (running) await running;
  }
});

test("real host service reconciles an indeterminate effect before closing", async () => {
  const channels = pairedChannels();
  let running;
  try {
    const { host, authority, journal, calls } = realHost(channels);
    const service = new BrowserAgentdService({
      host,
      channel: channels.child,
      authority,
    });
    running = service.run();
    const profile = realProfileInput([
      {
        grantDigest: D5,
        action: "navigate",
        destinationOrigin: "https://example.com",
        finalPayloadDigest: REAL_NAVIGATION_DIGEST,
        authorityEpoch: 7,
        expiresAtMs: 9_500,
      },
    ]);
    assert.equal(
      (await serviceResponse(channels.parent, "effect.open", "open_profile", profile)).ok,
      true,
    );
    assert.equal(
      (await serviceResponse(channels.parent, "effect.observe", "observe_page", {
        profileId: profile.profileId,
        principalId: profile.principalId,
        generation: 1,
        observationBudget: 128,
      })).ok,
      true,
    );
    const operation = {
      profileId: profile.profileId,
      principalId: profile.principalId,
      generation: 1,
      operationId: "operation.real",
      pageGeneration: 1,
      typedAction: REAL_NAVIGATION,
      destinationOrigin: "https://example.com",
      finalPayloadDigest: REAL_NAVIGATION_DIGEST,
      effectGrantDigest: D5,
      authorityEpoch: 7,
      deadlineMs: 9_000,
    };
    await channels.parent.send("request", "effect.navigate", {
      method: "navigate_or_act",
      input: operation,
    });
    const challenge = await channels.parent.nextFrame();
    assert.equal(challenge.kind, "authority_challenge");
    assert.equal(challenge.requestId, "effect.navigate");
    assert.equal(challenge.payload.authorityEpoch, 7);
    assert.equal(
      challenge.payload.request.requestDigest,
      challenge.payload.requestDigest,
    );
    assert.deepEqual(calls, ["start", "observe"]);

    await channels.parent.send("authority_enter", "effect.navigate", {
      authorized: true,
      witnessDigest: W1,
      authorityEpoch: 7,
      requestDigest: challenge.payload.requestDigest,
    });
    const boundary = await channels.parent.nextFrame();
    assert.equal(boundary.kind, "dispatch_boundary");
    assert.equal(boundary.requestId, "effect.navigate");
    assert.deepEqual(boundary.payload, {
      requestDigest: challenge.payload.requestDigest,
      witnessDigest: W1,
      localDispatchCrossed: true,
    });
    const response = await channels.parent.nextFrame();
    assert.equal(response.kind, "response");
    assert.equal(response.requestId, "effect.navigate");
    assert.equal(response.payload.ok, true);
    const effect = response.payload.result;
    assert.equal(effect.status, "indeterminate");
    assert.equal(effect.terminalObserved, false);
    const pending = await journal.getOperation(
      profile.profileId,
      profile.generation,
      operation.operationId,
    );
    assert.equal(pending.terminalObserved, false);
    assert.equal(pending.semanticDigest, effect.semanticDigest);

    const closeInput = {
      profileId: profile.profileId,
      principalId: profile.principalId,
      generation: 1,
    };
    assert.deepEqual(
      await serviceResponse(channels.parent, "effect.pending-close", "close_profile", closeInput),
      {
        ok: false,
        error: "profile has indeterminate browser effects requiring reconciliation",
      },
    );
    assert.deepEqual(calls, ["start", "observe", "dispatch"]);
    assert.deepEqual(
      await serviceResponse(channels.parent, "effect.reconcile", "reconcile_operation", operation),
      {
        ok: true,
        result: {
          kind: "BrowserEffectObservationV1",
          profileId: profile.profileId,
          operationId: operation.operationId,
          semanticDigest: effect.semanticDigest,
          status: "succeeded",
          outcomeDigest: D1,
          terminalObserved: true,
          observationReason: "terminal_observed",
          ...NO_AUTHORITY,
        },
      },
    );
    const terminal = await journal.getOperation(
      profile.profileId,
      profile.generation,
      operation.operationId,
    );
    assert.equal(terminal.status, "succeeded");
    assert.equal(terminal.terminalObserved, true);
    assert.equal(terminal.semanticDigest, effect.semanticDigest);
    assert.equal(
      (await serviceResponse(channels.parent, "effect.close", "close_profile", closeInput)).ok,
      true,
    );
    assert.deepEqual(calls, ["start", "observe", "dispatch", "reconcile", "stop"]);
  } finally {
    channels.close();
    if (running) await running;
  }
});
