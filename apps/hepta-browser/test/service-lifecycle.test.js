import assert from "node:assert/strict";
import test from "node:test";
import { EventEmitter } from "node:events";
import { PassThrough, Writable } from "node:stream";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import {
  AgentdBrowserChannel,
  BrowserAgentdService,
  ParentFinalUseAuthority,
} from "../src/agentd-service.js";
import { browserActionDigest } from "../src/action.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";
import { BrowserProfileHost } from "../src/runtime.js";
import { runOwnedBrowserService } from "../src/service-lifecycle.js";
import { SubprocessBrowserDriver } from "../src/worker-driver.js";
import {
  BROWSER_OPERATION_RECEIPT_SCHEMA,
  WorkerFrameDecoder,
  buildWorkerFrame,
  encodeWorkerFrame,
} from "../src/worker-protocol.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const W1 = "a".repeat(64);
const ACTION = Object.freeze({ kind: "click", selector: "#submit" });
const PAYLOAD = browserActionDigest(ACTION);
const OWNER = Object.freeze({
  profileId: "profile.cleanup",
  principalId: "principal.1",
  generation: 1,
});
const OPEN = {
  ...OWNER,
  manifestDigest: D1,
  grantDigest: D2,
  expiresAtMs: 10000,
  allowedOrigins: ["https://example.com"],
  effectGrants: [
    {
      grantDigest: D3,
      action: "click",
      destinationOrigin: "https://example.com",
      finalPayloadDigest: PAYLOAD,
      authorityEpoch: 7,
      expiresAtMs: 9500,
    },
  ],
};
const OPERATION = {
  ...OWNER,
  operationId: "operation.1",
  pageGeneration: 1,
  typedAction: ACTION,
  destinationOrigin: "https://example.com",
  finalPayloadDigest: PAYLOAD,
  effectGrantDigest: D3,
  authorityEpoch: 7,
  deadlineMs: 9000,
};

function latch() {
  let resolve;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function beforeCompletion(progress, completion, message) {
  return Promise.race([
    progress,
    completion.then(() => {
      throw new Error(message);
    }),
  ]);
}

function controlledOwnerDeadline(t) {
  // This suite observes ownership, not filesystem latency. Keep the real
  // artifact read, private copy and sync, but advance the existing 200 ms
  // deadline only after the fixture has observed the actual stop request.
  t.mock.timers.enable({ apis: ["setTimeout"] });
  return async (running) => {
    let settled = false;
    const settlement = running.then(
      () => {
        settled = true;
      },
      () => {
        settled = true;
      },
    );
    t.mock.timers.tick(199);
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(settled, false, "same-owner cleanup must retain its deadline");
    t.mock.timers.tick(1);
    await settlement;
  };
}

function serviceOwner(
  t,
  driver,
  journal = new MemoryBrowserOperationJournal(),
) {
  const parentToChild = new PassThrough();
  const childToParent = new PassThrough();
  const parent = new AgentdBrowserChannel({
    input: childToParent,
    output: parentToChild,
  });
  const channel = new AgentdBrowserChannel({
    input: parentToChild,
    output: childToParent,
  });
  const authority = new ParentFinalUseAuthority(channel);
  const host = new BrowserProfileHost({
    driver,
    journal,
    authority,
    clock: () => 1000,
    setTimer: () => ({}),
    clearTimer() {},
    driverCallTimeoutMs: 200,
  });
  const service = new BrowserAgentdService({ host, channel, authority });
  const running = runOwnedBrowserService({
    service,
    channel,
    host,
    driver,
    timeoutMs: 200,
    clock: () => 1000,
  });
  running.catch(() => {});
  t.after(() => {
    parentToChild.end();
    childToParent.end();
  });
  let sequence = 0;
  return {
    parent,
    channel,
    host,
    service,
    running,
    end() {
      parentToChild.end();
    },
    fail(error) {
      parentToChild.destroy(error);
    },
    async request(method, input) {
      const id = `request.${++sequence}`;
      await parent.send("request", id, { method, input });
      return id;
    },
    async read(method, input) {
      const id = await this.request(method, input);
      const response = await parent.nextFrame();
      assert.equal(response.requestId, id);
      assert.equal(response.payload.ok, true, JSON.stringify(response.payload));
      return response.payload.result;
    },
  };
}

async function worker(t, { holdStart = false } = {}) {
  const root = await mkdtemp(join(tmpdir(), "hepta-service-cleanup-"));
  const workerPath = join(root, "worker");
  const bytes = Buffer.from("controlled service cleanup protocol");
  await writeFile(workerPath, bytes, { mode: 0o500 });
  const controls = {
    child: null,
    profileDir: null,
    kinds: [],
    kills: 0,
    start: latch(),
    ack: latch(),
  };
  const launcher = {
    posture: {
      inheritedPrivateChannel: true,
      externalNetworkDenied: true,
      ambientEnvironmentDenied: true,
      userHomeHidden: true,
      hostFilesystemRestricted: true,
      parentDeathCleanup: true,
    },
    spawn({ profileDir }) {
      controls.profileDir = profileDir;
      const child = new EventEmitter();
      child.pid = 4242;
      child.exitCode = null;
      child.signalCode = null;
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      child.kill = () => {
        controls.kills += 1;
        return true;
      };
      controls.child = child;
      const decoder = new WorkerFrameDecoder();
      let sequence = 1;
      child.stdin = new Writable({
        write(chunk, _encoding, callback) {
          for (const request of decoder.push(chunk)) {
            controls.kinds.push(request.kind);
            const reply = (observation) =>
              child.stdout.write(
                encodeWorkerFrame(
                  buildWorkerFrame({
                    sessionId: request.sessionId,
                    generation: request.generation,
                    sequence: sequence++,
                    kind: "response",
                    requestId: request.requestId,
                    payload: { ok: true, observation },
                  }),
                ),
              );
            if (request.kind === "start") {
              assert.equal(
                request.payload.operationReceiptSchema,
                BROWSER_OPERATION_RECEIPT_SCHEMA,
              );
              controls.start.resolve();
              if (!holdStart)
                reply({
                  started: true,
                  operationReceiptSchema: BROWSER_OPERATION_RECEIPT_SCHEMA,
                });
            } else if (request.kind === "stop") {
              reply({ stopped: true });
              controls.ack.resolve();
            } else {
              throw new Error("fixture does not execute browser effects");
            }
          }
          callback();
        },
      });
      return child;
    },
  };
  const driver = new SubprocessBrowserDriver({
    workerPath,
    workerDigest: createHash("sha256").update(bytes).digest("hex"),
    profileRoot: join(root, "profiles"),
    launcher,
  });
  const finish = () => {
    const child = controls.child;
    if (!child) return;
    child.exitCode = 0;
    child.emit("exit", 0, null);
    child.stdout.end();
    child.stderr.end();
    child.emit("close", 0, null);
  };
  t.after(async () => {
    finish();
    await driver.shutdown();
    await rm(root, { recursive: true, force: true });
  });
  return { driver, controls, bytes, finish };
}

test(
  "actual service EOF fences a blocked durable write and retains its original pending identity",
  { timeout: 3000 },
  async (t) => {
    const entered = latch();
    const release = latch();
    const stopped = latch();
    class HeldJournal extends MemoryBrowserOperationJournal {
      async recordDispatch(record) {
        await super.recordDispatch(record);
        entered.resolve();
        await release.promise;
      }
    }
    const journal = new HeldJournal();
    let dispatches = 0;
    let shutdowns = 0;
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
        return { terminalObserved: false };
      },
      async reconcile() {
        return { terminalObserved: false };
      },
      async stop() {
        return { stopped: true };
      },
      async shutdown() {
        shutdowns += 1;
        stopped.resolve();
        return this.stop();
      },
    };
    const f = serviceOwner(t, driver, journal);
    await f.read("open_profile", OPEN);
    await f.read("observe_page", { ...OWNER, observationBudget: 2048 });
    const requestId = await f.request("navigate_or_act", OPERATION);
    const challenge = await f.parent.nextFrame();
    assert.equal(challenge.kind, "authority_challenge");
    await f.parent.send("authority_enter", requestId, {
      authorized: true,
      requestDigest: challenge.payload.requestDigest,
      authorityEpoch: 7,
      witnessDigest: W1,
    });
    await entered.promise;
    const original = await journal.getOperation(
      OWNER.profileId,
      1,
      OPERATION.operationId,
    );
    f.end();
    await stopped.promise;
    assert.equal(dispatches, 0);
    release.resolve();
    await assert.rejects(f.running, /closed/);
    const retained = await journal.getOperation(
      OWNER.profileId,
      1,
      OPERATION.operationId,
    );
    assert.equal(retained.requestDigest, original.requestDigest);
    assert.equal(retained.semanticDigest, original.semanticDigest);
    assert.equal(
      retained.verifiedUseTokenWitnessDigest,
      original.verifiedUseTokenWitnessDigest,
    );
    assert.equal(retained.terminalObserved, false);
    assert.equal(retained.outcomeDigest, null);
    assert.equal(
      (await f.host.navigateOrAct(OPERATION)).terminalObserved,
      false,
    );
    await assert.rejects(
      f.host.navigateOrAct({ ...OPERATION, operationId: "operation.new" }),
      /fenced/,
    );
    await assert.rejects(f.host.closeProfile(OWNER), /indeterminate/);
    assert.equal(dispatches, 0);
    assert.equal(shutdowns, 1);
  },
);

for (const closure of ["EOF", "error"]) {
  test(
    `actual service ${closure} retains the same child and profile after ACK until exit and matching close`,
    { timeout: 3000 },
    async (t) => {
      const expireCleanup = controlledOwnerDeadline(t);
      const { driver, controls, bytes } = await worker(t);
      const f = serviceOwner(t, driver);
      await f.read("open_profile", OPEN);
      const originalError = new Error("controlled Agentd channel failure");
      if (closure === "EOF") f.end();
      else f.fail(originalError);
      await beforeCompletion(
        controls.ack.promise,
        f.running,
        "service completed before the same worker acknowledged stop",
      );
      assert.deepEqual(
        await readFile(join(controls.profileDir, ".verified-worker")),
        bytes,
      );
      await expireCleanup(f.running);
      await assert.rejects(f.running, (error) => {
        if (closure === "error") {
          assert(error instanceof AggregateError);
          assert.equal(error.errors[0], originalError);
          assert.equal(error.cause, originalError);
          assert.match(error.errors[1].message, /timed out|aborted/);
        } else assert.match(error.message, /timed out|aborted/);
        return true;
      });
      await assert.rejects(
        driver.start({ profileId: "replacement", generation: 2 }),
        /shut down/,
      );
      await assert.rejects(
        f.host.openProfile({ ...OPEN, profileId: "replacement" }),
        /fenced/,
      );
      assert.deepEqual(
        await readFile(join(controls.profileDir, ".verified-worker")),
        bytes,
      );
      controls.child.exitCode = 0;
      controls.child.emit("exit", 0, null);
      controls.child.emit("close", 1, null);
      await new Promise((resolve) => setImmediate(resolve));
      assert.deepEqual(
        await readFile(join(controls.profileDir, ".verified-worker")),
        bytes,
      );
      controls.child.emit("close", 0, null);
      assert.deepEqual(await driver.shutdown(), { stopped: true });
      await assert.rejects(
        readFile(join(controls.profileDir, ".verified-worker")),
        { code: "ENOENT" },
      );
      assert.equal(controls.kinds.filter((kind) => kind === "stop").length, 1);
      assert.equal(controls.kills, 1);
    },
  );
}

test(
  "EOF cleanup reaches the preparing owner before a successful start can enter the host Map",
  { timeout: 3000 },
  async (t) => {
    const expireCleanup = controlledOwnerDeadline(t);
    const { driver, controls, bytes, finish } = await worker(t, {
      holdStart: true,
    });
    const f = serviceOwner(t, driver);
    const opening = f.read("open_profile", OPEN);
    await beforeCompletion(
      controls.start.promise,
      opening,
      "held worker start completed before the fixture observed its request",
    );
    const pendingAdmission = f.host.navigateOrAct(OPERATION);
    pendingAdmission.catch(() => {});
    f.end();
    await beforeCompletion(
      controls.ack.promise,
      f.running,
      "service completed before the preparing worker acknowledged stop",
    );
    await expireCleanup(f.running);
    await assert.rejects(f.running, AggregateError);
    await assert.rejects(pendingAdmission, /not open/);
    assert.deepEqual(
      await readFile(join(controls.profileDir, ".verified-worker")),
      bytes,
    );
    await assert.rejects(
      driver.start({ profileId: "replacement", generation: 2 }),
      /shut down/,
    );
    finish();
    assert.deepEqual(await driver.shutdown(), { stopped: true });
    await assert.rejects(
      readFile(join(controls.profileDir, ".verified-worker")),
      { code: "ENOENT" },
    );
    assert.deepEqual(controls.kinds, ["start", "stop"]);
  },
);

test(
  "owner shutdown before preparation prevents a new worker from being allocated",
  { timeout: 3000 },
  async (t) => {
    const { driver, controls } = await worker(t);
    assert.deepEqual(await driver.shutdown(), { stopped: true });
    await assert.rejects(
      driver.start({ profileId: "profile.cleanup", generation: 1 }),
      /shut down/,
    );
    assert.equal(controls.child, null);
    assert.equal(controls.profileDir, null);
  },
);

test(
  "shutdown during the original artifact read waits for the reserved owner without creating a child",
  { timeout: 3000 },
  async (t) => {
    const { driver, controls } = await worker(t);
    const starting = driver.start(OWNER);
    starting.catch(() => {});
    const stopping = driver.shutdown();
    assert.equal(controls.child, null);
    await assert.rejects(starting, /cancelled/);
    assert.deepEqual(await stopping, { stopped: true });
    assert.equal(controls.child, null);
    assert.equal(controls.profileDir, null);
    assert.deepEqual(controls.kinds, []);
    assert.equal(controls.kills, 0);
    await assert.rejects(
      driver.start({ profileId: "replacement", generation: 2 }),
      /shut down/,
    );
  },
);

test(
  "an unconfirmed cleanup value leaves service execution fenced and cannot complete shutdown",
  { timeout: 3000 },
  async (t) => {
    let shutdowns = 0;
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
        throw new Error("must not dispatch");
      },
      async reconcile() {
        return { terminalObserved: false };
      },
      async stop() {
        return { stopped: false };
      },
      async shutdown() {
        shutdowns += 1;
        return { stopped: false };
      },
    };
    const f = serviceOwner(t, driver);
    await f.read("open_profile", OPEN);
    f.end();
    await assert.rejects(f.running, /cleanup was not confirmed/);
    await assert.rejects(
      f.host.openProfile({ ...OPEN, profileId: "replacement" }),
      /fenced/,
    );
    assert.equal(shutdowns, 1);
  },
);
