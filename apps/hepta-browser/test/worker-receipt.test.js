import assert from "node:assert/strict";
import test from "node:test";
import { EventEmitter } from "node:events";
import { PassThrough, Writable } from "node:stream";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { SubprocessBrowserDriver } from "../src/worker-driver.js";
import { BrowserProfileHost } from "../src/runtime.js";
import { MemoryBrowserOperationJournal } from "../src/journal.js";
import {
  BROWSER_OPERATION_RECEIPT_SCHEMA,
  WorkerFrameDecoder,
  buildWorkerFrame,
  encodeWorkerFrame,
  workerPayloadDigest,
} from "../src/worker-protocol.js";

const D1 = "1".repeat(64);
const posture = Object.freeze({
  inheritedPrivateChannel: true,
  externalNetworkDenied: true,
  ambientEnvironmentDenied: true,
  userHomeHidden: true,
  hostFilesystemRestricted: true,
  parentDeathCleanup: true,
});

function operation() {
  return {
    profileId: "profile.receipt",
    processId: "servo.pid.4242",
    profileGeneration: 1,
    operationId: "operation.receipt",
    pageGeneration: 1,
    documentDigest: D1,
    destinationOrigin: "https://example.com",
    typedAction: { kind: "click", selector: "#submit" },
  };
}

async function fixture(t, options = {}) {
  const root = await mkdtemp(join(tmpdir(), "hepta-bound-worker-receipt-"));
  const workerPath = join(root, "worker");
  const bytes = Buffer.from("receipt protocol fixture");
  await writeFile(workerPath, bytes, { mode: 0o500 });
  const controls = { kinds: [], release: null, child: null, profileDir: null };
  const launcher = {
    posture,
    spawn({ profileDir }) {
      controls.profileDir = profileDir;
      const child = new EventEmitter();
      child.pid = 4242;
      child.exitCode = null;
      child.signalCode = null;
      child.stdout = new PassThrough();
      child.stderr = new PassThrough();
      child.kill = () => true;
      controls.child = child;
      const decoder = new WorkerFrameDecoder();
      let sequence = 1;
      child.stdin = new Writable({
        write(chunk, _encoding, callback) {
          for (const request of decoder.push(chunk)) {
            controls.kinds.push(request.kind);
            let observation;
            if (request.kind === "start") {
              assert.equal(
                request.payload.operationReceiptSchema,
                BROWSER_OPERATION_RECEIPT_SCHEMA,
              );
              observation = {
                started: true,
                operationReceiptSchema: BROWSER_OPERATION_RECEIPT_SCHEMA,
              };
              if (options.startObservation)
                observation = options.startObservation;
            } else if (request.kind === "stop") {
              observation = { stopped: true };
            } else {
              observation = {
                terminalObserved: request.kind === "reconcile",
                operationId: request.payload.operationId,
                operationPayloadDigest: workerPayloadDigest(request.payload),
                observedPageGeneration: 1,
                observedDocumentDigest: D1,
              };
              if (request.kind === "reconcile") {
                observation.status = "succeeded";
                observation.outcomeDigest = D1;
                observation =
                  options.reconcileObservation?.(observation) ?? observation;
              } else if (options.malformedDispatch) {
                observation = null;
              }
            }
            let admission = null;
            if (
              request.kind === "dispatch" &&
              !options.omitAdmission &&
              !options.rejectBeforeAdmission
            ) {
              const payload = {
                localDispatchCrossed: true,
                requestKind: request.kind,
                requestPayloadDigest: request.payloadDigest,
                requestSequence: request.sequence,
              };
              const fields = {
                sessionId: request.sessionId,
                generation: request.generation,
                sequence: sequence++,
                kind: "dispatch_boundary",
                requestId: request.requestId,
                payload: options.admissionPayload?.(payload) ?? payload,
              };
              admission = encodeWorkerFrame(
                buildWorkerFrame(options.admissionFrame?.(fields) ?? fields),
              );
              if (options.duplicateAdmission) {
                admission = Buffer.concat([
                  admission,
                  encodeWorkerFrame(
                    buildWorkerFrame({ ...fields, sequence: sequence++ }),
                  ),
                ]);
              }
            }
            const sendAdmission = () => {
              if (admission === null) return;
              const bytes = admission;
              admission = null;
              child.stdout.write(bytes);
            };
            if (request.kind === "dispatch") {
              controls.releaseAdmission = sendAdmission;
              if (
                !options.holdAdmission &&
                (!options.failDispatchCompletion ||
                  options.ackBeforeFailedCompletion)
              )
                sendAdmission();
            }
            const response = encodeWorkerFrame(
              buildWorkerFrame({
                sessionId: request.sessionId,
                generation: request.generation,
                sequence: sequence++,
                kind: "response",
                requestId: request.requestId,
                payload:
                  request.kind === "dispatch" && options.rejectBeforeAdmission
                    ? { ok: false, error: "controlled worker admission rejection" }
                    : { ok: true, observation },
              }),
            );
            const reply = () => {
              if (request.kind === "dispatch") sendAdmission();
              if (
                request.kind === "reconcile" &&
                options.exitBeforeReconcileReply
              ) {
                child.exitCode = 0;
                child.emit("exit", 0, null);
              }
              child.stdout.write(response);
              if (
                request.kind === "reconcile" &&
                options.exitBeforeReconcileReply
              ) {
                child.stdout.end();
                child.stderr.end();
                child.emit("close", 0, null);
              }
            };
            if (
              (request.kind === "dispatch" && options.holdDispatch) ||
              (request.kind === "reconcile" && options.holdReconcile)
            )
              controls.release = reply;
            else reply();
            if (request.kind === "stop" && !options.holdStopExit)
              queueMicrotask(() => {
                child.exitCode = 0;
                child.emit("exit", 0, null);
                child.stdout.end();
                child.stderr.end();
                child.emit("close", 0, null);
              });
          }
          // The matching response deliberately arrives before this callback.
          callback();
        },
      });
      if (options.failDispatchCompletion) {
        const write = child.stdin.write.bind(child.stdin);
        child.stdin.write = (chunk, callback) => {
          const requests = new WorkerFrameDecoder().push(chunk);
          const dispatch = requests.some(
            (request) => request.kind === "dispatch",
          );
          return write(chunk, (error) => {
            // Controlled completion error after the in-memory peer accepted
            // the frame. This fixture does not reproduce an OS pipe fault.
            callback(
              dispatch
                ? new Error("controlled dispatch write completion failure")
                : error,
            );
          });
        };
      }
      return child;
    },
  };
  const driver = new SubprocessBrowserDriver({
    workerPath,
    workerDigest: createHash("sha256").update(bytes).digest("hex"),
    profileRoot: join(root, "profiles"),
    launcher,
  });
  t.after(async () => {
    if (controls.child?.exitCode === null) {
      controls.child.exitCode = 0;
      controls.child.emit("exit", 0, null);
      controls.child.emit("close", 0, null);
    }
    if (controls.child)
      await driver.stop({ profileId: "profile.receipt", generation: 1 });
    await rm(root, { recursive: true, force: true });
  });
  const start = () =>
    driver.start({
      profileId: "profile.receipt",
      generation: 1,
      allowedOrigins: ["https://example.com"],
    });
  return { driver, controls, start };
}

test("an unconfirmed receipt contract cannot admit a worker effect", async (t) => {
  for (const startObservation of [
    { started: true },
    { started: true, operationReceiptSchema: "other" },
  ]) {
    const { driver, controls, start } = await fixture(t, { startObservation });
    await assert.rejects(start(), /did not confirm/);
    await assert.rejects(driver.dispatch(operation()), /not started/);
    assert.deepEqual(controls.kinds, ["start"]);
  }
});

test("failed start keeps the exact child profile when a kill request supplies no exit", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    startObservation: { started: true },
  });
  await assert.rejects(start(), /did not confirm/);
  assert.equal(controls.child.exitCode, null);
  assert.equal(
    await readFile(join(controls.profileDir, ".verified-worker"), "utf8"),
    "receipt protocol fixture",
  );
  await assert.rejects(start(), /owner is retained/);
  assert.deepEqual(controls.kinds, ["start"]);
});

test("the framed consumer rejects mismatched payload and invalid terminal observation data", async (t) => {
  const variants = [
    [
      (value) => ({ ...value, operationPayloadDigest: "2".repeat(64) }),
      /payload identity/,
    ],
    [(value) => ({ ...value, observedPageGeneration: -1 }), /page generation/],
    [
      (value) => ({ ...value, observedDocumentDigest: "0".repeat(64) }),
      /document digest/,
    ],
    [(value) => ({ ...value, observedPageGeneration: 0 }), /document digest/],
    [(value) => ({ ...value, terminalObserved: "true" }), /terminality/],
    [
      (value) => ({ ...value, outcomeDigest: "0".repeat(64) }),
      /terminal receipt/,
    ],
  ];
  for (const [reconcileObservation, expected] of variants) {
    const { driver, controls, start } = await fixture(t, {
      reconcileObservation,
    });
    await start();
    await driver.dispatch(operation());
    await assert.rejects(driver.reconcile(operation()), expected);
    assert.equal(
      controls.kinds.filter((kind) => kind === "dispatch").length,
      1,
    );
  }
});

test("receipt identity is captured before awaiting the response", async (t) => {
  const { driver, controls, start } = await fixture(t, { holdReconcile: true });
  await start();
  await driver.dispatch(operation());
  const input = operation();
  const pending = driver.reconcile(input);
  assert.equal(typeof controls.release, "function");
  input.operationId = "operation.changed-after-send";
  input.typedAction.selector = "#changed-after-send";
  controls.release();
  const receipt = await pending;
  assert.equal(receipt.operationId, "operation.receipt");
  assert.equal(receipt.terminalObserved, true);
});

test("a malformed matching response after admission and before write acknowledgement is still post-dispatch", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    malformedDispatch: true,
  });
  await start();
  assert.deepEqual(await driver.dispatch(operation()), {
    terminalObserved: false,
  });
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.terminalObserved, true);
  assert.equal(controls.kinds.filter((kind) => kind === "dispatch").length, 1);
});

test("a cancelled delivery still accepts later reconciliation of the same operation", async (t) => {
  const { driver, controls, start } = await fixture(t, { holdDispatch: true });
  await start();
  const controller = new AbortController();
  assert.deepEqual(
    await driver.dispatch(operation(), { signal: controller.signal }),
    { terminalObserved: false },
  );
  controller.abort();
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.operationId, "operation.receipt");
  assert.equal(receipt.terminalObserved, true);
  assert.equal(controls.kinds.filter((kind) => kind === "dispatch").length, 1);
});

test("a final bound response buffered after process exit is still observed before close", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    exitBeforeReconcileReply: true,
  });
  await start();
  await driver.dispatch(operation());
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.terminalObserved, true);
  assert.equal(receipt.operationId, "operation.receipt");
  assert.equal(receipt.status, "succeeded");
  assert.equal(controls.child.exitCode, 0);
});

test("write completion error retains the original reply route without redispatch", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdDispatch: true,
    failDispatchCompletion: true,
  });
  await start();
  const signals = [];
  controls.child.kill = (signal) => {
    signals.push(signal);
    return true;
  };
  const input = operation();
  await assert.rejects(
    driver.dispatch(input),
    /controlled dispatch write completion failure/,
  );
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
  assert.equal(typeof controls.release, "function");

  // A failed local completion does not prove non-entry. Consume the matching
  // late frame without submitting the effect again, then reconcile the same
  // immutable operation through the existing observation API.
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(input);
  assert.equal(receipt.operationId, input.operationId);
  assert.equal(receipt.operationPayloadDigest, workerPayloadDigest(input));
  assert.equal(receipt.terminalObserved, true);
  assert.equal(receipt.status, "succeeded");
  assert.deepEqual(controls.kinds, ["start", "dispatch", "reconcile"]);
  assert.deepEqual(signals, []);
});

test("lease stop acknowledgement retains the exact child profile until matching exit and close", async (t) => {
  const { driver, controls } = await fixture(t, { holdStopExit: true });
  let now = 1_000;
  let expire;
  const host = new BrowserProfileHost({
    driver,
    authority: {
      async withVerifiedUse() {
        throw new Error("no effect requested");
      },
    },
    journal: new MemoryBrowserOperationJournal(),
    clock: () => now,
    setTimer(callback) {
      expire = callback;
      return callback;
    },
    clearTimer() {},
    driverCallTimeoutMs: 1_000,
  });
  const identity = {
    profileId: "profile.receipt",
    principalId: "principal.1",
    generation: 1,
  };
  await host.openProfile({
    ...identity,
    manifestDigest: D1,
    grantDigest: D1,
    expiresAtMs: 10_000,
    allowedOrigins: ["https://example.com"],
    effectGrants: [],
  });
  const child = controls.child;
  const profileDir = controls.profileDir;
  now = 10_000;
  expire();
  await new Promise((resolve) => setImmediate(resolve));
  assert.deepEqual(controls.kinds, ["start", "stop"]);
  assert.equal(child.exitCode, null);
  assert.equal(
    await readFile(join(profileDir, ".verified-worker"), "utf8"),
    "receipt protocol fixture",
  );
  await assert.rejects(
    driver.start({
      profileId: "profile.receipt",
      generation: 1,
      allowedOrigins: ["https://example.com"],
    }),
    /owner is retained/,
  );
  let closed = null;
  const closing = host.closeProfile(identity).then((value) => {
    closed = value;
  });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(closed, null);
  assert.strictEqual(controls.child, child);
  assert.equal(controls.profileDir, profileDir);
  child.exitCode = 0;
  child.emit("exit", 0, null);
  child.emit("close", 1, null);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(closed, null);
  assert.equal(
    await readFile(join(profileDir, ".verified-worker"), "utf8"),
    "receipt protocol fixture",
  );
  child.stdout.end();
  child.stderr.end();
  child.emit("close", 0, null);
  await closing;
  assert.equal(closed.executionStopped, true);
  assert.equal(closed.retired, true);
  assert.deepEqual(controls.kinds, ["start", "stop"]);
  await assert.rejects(readFile(join(profileDir, ".verified-worker")), {
    code: "ENOENT",
  });
});

test("pipe completion alone cannot release the worker admission boundary", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdAdmission: true,
    holdDispatch: true,
  });
  await start();
  let result = null;
  const pending = driver.dispatch(operation()).then((value) => {
    result = value;
    return value;
  });
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(result, null);
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
  controls.releaseAdmission();
  assert.deepEqual(await pending, { terminalObserved: false });
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.terminalObserved, true);
  assert.equal(controls.kinds.filter((kind) => kind === "dispatch").length, 1);
});

test("admission rejects crossed identities, altered bindings, and unknown fields", async (t) => {
  const variants = [
    { admissionPayload: (value) => ({ ...value, localDispatchCrossed: false }) },
    { admissionPayload: (value) => ({ ...value, requestKind: "reconcile" }) },
    { admissionPayload: (value) => ({ ...value, requestPayloadDigest: "2".repeat(64) }) },
    { admissionPayload: (value) => ({ ...value, requestSequence: value.requestSequence + 1 }) },
    { admissionPayload: (value) => ({ ...value, unexpected: true }) },
    { admissionPayload: ({ requestSequence: _sequence, ...value }) => value },
    { admissionFrame: (value) => ({ ...value, requestId: "request.crossed" }) },
    { admissionFrame: (value) => ({ ...value, generation: value.generation + 1 }) },
    { admissionFrame: (value) => ({ ...value, sessionId: "session.crossed" }) },
    { admissionFrame: (value) => ({ ...value, sequence: value.sequence + 1 }) },
  ];
  for (const options of variants) {
    const { driver, controls, start } = await fixture(t, options);
    await start();
    const child = controls.child;
    await assert.rejects(
      driver.dispatch(operation()),
      /admission|session|sequence|pending|generation/,
    );
    assert.strictEqual(controls.child, child);
    assert.equal(child.exitCode, null);
    await assert.rejects(start(), /owner is retained/);
    assert.deepEqual(controls.kinds, ["start", "dispatch"]);
  }
});

test("a successful response cannot manufacture a missing admission acknowledgement", async (t) => {
  const { driver, controls, start } = await fixture(t, { omitAdmission: true });
  await start();
  await assert.rejects(
    driver.dispatch(operation()),
    /before admission boundary/,
  );
  await assert.rejects(start(), /owner is retained/);
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
});

test("a worker rejection before acknowledgement does not release admission", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    rejectBeforeAdmission: true,
  });
  await start();
  await assert.rejects(
    driver.dispatch(operation()),
    /controlled worker admission rejection/,
  );
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
  assert.equal(controls.child.exitCode, null);
});

test("cancel before acknowledgement retains both late acknowledgement and original response", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdAdmission: true,
    holdDispatch: true,
  });
  await start();
  const child = controls.child;
  const controller = new AbortController();
  const pending = driver.dispatch(operation(), { signal: controller.signal });
  controller.abort();
  await assert.rejects(pending, { name: "AbortError" });
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.operationId, operation().operationId);
  assert.equal(receipt.operationPayloadDigest, workerPayloadDigest(operation()));
  assert.equal(receipt.terminalObserved, true);
  assert.strictEqual(controls.child, child);
  assert.deepEqual(controls.kinds, ["start", "dispatch", "reconcile"]);
});

test("late admission still verifies the abandoned request bindings", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdAdmission: true,
    holdDispatch: true,
    admissionPayload: (value) => ({
      ...value,
      requestPayloadDigest: "2".repeat(64),
    }),
  });
  await start();
  const controller = new AbortController();
  const pending = driver.dispatch(operation(), { signal: controller.signal });
  controller.abort();
  await assert.rejects(pending, { name: "AbortError" });
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  await assert.rejects(driver.reconcile(operation()), /not started|fenced/);
  await assert.rejects(start(), /owner is retained/);
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
});

test("acknowledged admission remains post-admission after a local write completion error", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdDispatch: true,
    failDispatchCompletion: true,
    ackBeforeFailedCompletion: true,
  });
  await start();
  assert.deepEqual(await driver.dispatch(operation()), { terminalObserved: false });
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.terminalObserved, true);
  assert.deepEqual(controls.kinds, ["start", "dispatch", "reconcile"]);
});

test("duplicate acknowledgement fences the channel without erasing an observed admission", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    duplicateAdmission: true,
  });
  await start();
  assert.deepEqual(await driver.dispatch(operation()), { terminalObserved: false });
  await assert.rejects(driver.reconcile(operation()), /not started|fenced/);
  await assert.rejects(start(), /owner is retained/);
  assert.deepEqual(controls.kinds, ["start", "dispatch"]);
});

test("admission bindings are captured before mutable caller input can change", async (t) => {
  const { driver, controls, start } = await fixture(t, {
    holdAdmission: true,
    holdDispatch: true,
  });
  await start();
  const input = operation();
  const pending = driver.dispatch(input);
  input.operationId = "operation.changed-after-send";
  input.typedAction.selector = "#changed-after-send";
  controls.releaseAdmission();
  assert.deepEqual(await pending, { terminalObserved: false });
  controls.release();
  await new Promise((resolve) => setImmediate(resolve));
  const receipt = await driver.reconcile(operation());
  assert.equal(receipt.operationId, operation().operationId);
  assert.equal(receipt.operationPayloadDigest, workerPayloadDigest(operation()));
  assert.deepEqual(controls.kinds, ["start", "dispatch", "reconcile"]);
});
