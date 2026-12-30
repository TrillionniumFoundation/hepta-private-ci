import assert from "node:assert/strict";
import { createHash, generateKeyPairSync, sign } from "node:crypto";
import { mkdir, mkdtemp, readFile, rm, stat, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { PassThrough } from "node:stream";
import test from "node:test";

import { browserActionDigest } from "../src/action.js";
import {
  AgentdBrowserChannel, BrowserAgentdService, ParentFinalUseAuthority,
} from "../src/agentd-service.js";
import { FileBrowserOperationJournal, MemoryBrowserOperationJournal } from "../src/journal.js";
import {
  FilePersistedEffectReconciler, persistedEffectObservationSigningBytes,
} from "../src/persisted-reconciler.js";
import { BrowserProfileHost } from "../src/runtime.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D4 = "4".repeat(64);
const D5 = "5".repeat(64);
const W1 = "a".repeat(64);
const NOW = 1_800_000_000_100;
const SECRET = "fixture-password-not-for-recovery";
const MODE = "signed_observer_receipt_v2";
const ID = { profileId: "profile.persisted", principalId: "principal.persisted", generation: 7 };
const ACTION = { kind: "type", selector: "#password", text: SECRET };

function newHost(journal, persistedReconciler = null, clock = () => NOW) {
  const calls = [];
  const driver = {
    async start() { calls.push("start"); return { started: true, processId: "servo.persisted" }; },
    async observe() {
      calls.push("observe");
      return { pageGeneration: 3, documentDigest: D3, origin: "https://example.test" };
    },
    async dispatch() { calls.push("dispatch"); throw new Error("lost after boundary"); },
    async reconcile() { calls.push("reconcile"); return { terminalObserved: false }; },
    async stop() { calls.push("stop"); return { stopped: true }; },
  };
  const host = new BrowserProfileHost({
    driver,
    authority: {
      async withVerifiedUse(request, consumer) {
        calls.push("authority");
        return consumer({
          authorized: true, witnessDigest: W1,
          authorityEpoch: request.authorityEpoch, requestDigest: request.requestDigest,
        });
      },
    },
    journal, persistedReconciler, clock,
    setTimer: () => null, clearTimer: () => {}, driverCallTimeoutMs: 1_000,
  });
  return { host, calls };
}

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), "hepta-signed-recovery-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const receiptRoot = join(root, "receipts");
  await mkdir(receiptRoot, { mode: 0o700 });
  const journalPath = join(root, "operation.ndjson");
  const journal = new FileBrowserOperationJournal(journalPath);
  const live = newHost(journal);
  await live.host.openProfile({
    ...ID, manifestDigest: D1, grantDigest: D2, expiresAtMs: NOW + 10_000,
    allowedOrigins: ["https://example.test"],
    effectGrants: [{
      grantDigest: D5, action: "type", destinationOrigin: "https://example.test",
      finalPayloadDigest: browserActionDigest(ACTION), authorityEpoch: 7,
      expiresAtMs: NOW + 9_500,
    }],
  });
  await live.host.observePage({ ...ID, observationBudget: 2048 });
  const request = {
    ...ID, operationId: "operation.persisted", pageGeneration: 3,
    typedAction: ACTION, destinationOrigin: "https://example.test",
    finalPayloadDigest: browserActionDigest(ACTION), effectGrantDigest: D5,
    authorityEpoch: 7, deadlineMs: NOW + 9_000,
  };
  const unknown = await live.host.navigateOrAct(request);
  assert.equal(unknown.terminalObserved, false);
  assert.equal(live.calls.filter((value) => value === "dispatch").length, 1);
  const durable = await journal.getOperation(ID.profileId, ID.generation, request.operationId);
  assert.equal(JSON.stringify(durable).includes(SECRET), false);
  assert.equal(Object.hasOwn(durable, "typedAction"), false);
  const keys = generateKeyPairSync("ed25519");
  const spki = keys.publicKey.export({ format: "der", type: "spki" });
  const verifyingKeyHex = spki.subarray(spki.length - 32).toString("hex");
  const options = {
    observerId: "observer.persisted", verifyingKeyHex, minimumObserverGeneration: 3,
    minimumObservedAtUnixMs: NOW - 1_000, currentFrontierDigest: D4,
    now: () => NOW, maxFutureSkewMs: 1_000,
  };
  const observer = new FilePersistedEffectReconciler(receiptRoot, options);
  const receiptPath = join(receiptRoot, "profile.persisted.7.operation.persisted.json");
  const unsigned = {
    schema: "hepta.browser.persisted-effect-observation.v2", version: 2,
    observerId: options.observerId, observerGeneration: 3,
    observedAtUnixMs: NOW, frontierDigest: D4,
    profileId: ID.profileId, profileGeneration: ID.generation,
    operationId: request.operationId, requestDigest: durable.requestDigest,
    semanticDigest: durable.semanticDigest,
    terminalObserved: true, status: "succeeded", outcomeDigest: D1,
  };
  const writeReceipt = async (changes = {}, signed = true) => {
    const body = { ...unsigned, ...changes };
    if (signed) {
      body.signature = sign(
        null, persistedEffectObservationSigningBytes(body), keys.privateKey,
      ).toString("hex");
    }
    await writeFile(receiptPath, JSON.stringify(body), { mode: 0o600 });
    return body;
  };
  const recovery = { ...ID, operationId: request.operationId, recoveryMode: MODE };
  const recoveredJournal = new FileBrowserOperationJournal(journalPath);
  const recovered = newHost(recoveredJournal, observer);
  return {
    root, receiptRoot, journalPath, journal, durable, request, recovery,
    unsigned, writeReceipt, receiptPath, observer, options, recoveredJournal,
    recovered, live,
  };
}

test("signed persisted recovery uses the exact stored identity without replaying secret input", async (t) => {
  const observe = FilePersistedEffectReconciler.prototype.observe;
  const identities = [];
  t.mock.method(FilePersistedEffectReconciler.prototype, "observe", function (identity, context) {
    identities.push(structuredClone(identity));
    return observe.call(this, identity, context);
  });
  const f = await fixture(t);
  await f.writeReceipt();
  const terminal = await f.recovered.host.reconcilePersistedOperation(f.recovery);
  assert.equal(terminal.terminalObserved, true);
  assert.equal(terminal.status, "succeeded");
  assert.equal(terminal.outcomeDigest, D1);
  assert.equal(terminal.recoveryMode, MODE);
  assert.match(terminal.terminalEvidenceDigest, /^[0-9a-f]{64}$/);
  assert.equal(identities.length, 1);
  assert.equal(identities[0].finalPayloadDigest, browserActionDigest(ACTION));
  assert.equal(Object.hasOwn(identities[0], "typedAction"), false);
  assert.equal(JSON.stringify(identities[0]).includes(SECRET), false);
  assert.equal(terminal.networkAuthority, false);
  assert.equal(terminal.filesystemAuthority, false);
  assert.equal(terminal.credentialExportAuthority, false);
  assert.deepEqual(f.recovered.calls, []);
  const current = await f.recoveredJournal.getOperation(
    ID.profileId, ID.generation, f.request.operationId,
  );
  const mutable = new Set(["status", "outcomeDigest", "terminalObserved", "observationReason"]);
  for (const [name, value] of Object.entries(f.durable)) {
    if (!mutable.has(name)) assert.deepEqual(current[name], value);
  }
  assert.equal(Object.hasOwn(current, "terminalEvidenceDigest"), false);
  assert.equal((await readFile(f.journalPath, "utf8")).includes(SECRET), false);
  const after = await readFile(f.journalPath);
  assert.deepEqual(
    await f.recovered.host.reconcilePersistedOperation(f.recovery), terminal,
  );
  assert.deepEqual(await readFile(f.journalPath), after);
  const originalReplay = await f.recovered.host.reconcilePersistedOperation(f.request);
  assert.equal(originalReplay.terminalObserved, true);
  assert.equal(Object.hasOwn(originalReplay, "terminalEvidenceDigest"), false);
  assert.deepEqual(f.recovered.calls, []);
});

test("signed recovery rejects changed caller identity and never accepts a new dispatch", async (t) => {
  const f = await fixture(t);
  await f.writeReceipt();
  const before = await readFile(f.journalPath);
  for (const [change, pattern] of [
    [{ principalId: "principal.other" }, /principal or operation/],
    [{ operationId: "operation.missing" }, /does not exist/],
    [{ generation: 8 }, /does not exist/],
    [{ requestDigest: D1 }, /immutable identity/],
    [{ semanticDigest: D2 }, /immutable identity/],
    [{ expectedDocumentDigest: D1 }, /immutable identity/],
    [{ typedAction: ACTION }, /unknown fields/],
    [{ recoveryMode: "unregistered" }, /not registered/],
  ]) {
    await assert.rejects(
      f.recovered.host.reconcilePersistedOperation({ ...f.recovery, ...change }),
      pattern,
    );
  }
  assert.deepEqual(await readFile(f.journalPath), before);
  assert.deepEqual(f.recovered.calls, []);
  await assert.rejects(
    f.recovered.host.navigateOrAct(f.request), /profile is not open/,
  );
});

test("missing unsigned stale and misbound observer receipts leave the journal unchanged", async (t) => {
  const f = await fixture(t);
  const before = await readFile(f.journalPath);
  assert.equal((await f.recovered.host.reconcilePersistedOperation(f.recovery)).terminalObserved, false);
  const unconfigured = newHost(new FileBrowserOperationJournal(f.journalPath));
  assert.equal((await unconfigured.host.reconcilePersistedOperation(f.recovery)).terminalObserved, false);
  for (const [change, signed] of [
    [{}, false],
    [{ observerGeneration: 2 }, true],
    [{ observedAtUnixMs: NOW - 1_001 }, true],
    [{ frontierDigest: D1 }, true],
    [{ requestDigest: D2 }, true],
    [{ semanticDigest: D3 }, true],
  ]) {
    await f.writeReceipt(change, signed);
    const result = await f.recovered.host.reconcilePersistedOperation(f.recovery);
    assert.equal(result.terminalObserved, false);
    assert.equal(result.status, "indeterminate");
    assert.equal(Object.hasOwn(result, "terminalEvidenceDigest"), false);
    assert.deepEqual(await readFile(f.journalPath), before);
  }
  assert.deepEqual(f.recovered.calls, []);
  assert.deepEqual(unconfigured.calls, []);
});

test("signed recovery retains terminal monotonicity and arbitrary immutable extensions", async (t) => {
  const f = await fixture(t);
  const journal = new MemoryBrowserOperationJournal();
  const extension = { nested: { identity: ["current", "extension"] } };
  await journal.recordDispatch({ ...f.durable, extension, terminalEvidenceDigest: D2 });
  const recovered = newHost(journal, f.observer);
  await f.writeReceipt();
  const result = await recovered.host.reconcilePersistedOperation(f.recovery);
  assert.equal(result.terminalObserved, true);
  const terminal = await journal.getOperation(ID.profileId, ID.generation, f.request.operationId);
  assert.deepEqual(terminal.extension, extension);
  assert.equal(terminal.terminalEvidenceDigest, D2);
  assert.notEqual(result.terminalEvidenceDigest, terminal.terminalEvidenceDigest);
  await f.writeReceipt({ status: "failed", outcomeDigest: D5 });
  await assert.rejects(
    recovered.host.reconcilePersistedOperation(f.recovery), /conflicts with the retained terminal/,
  );
  assert.deepEqual(
    await journal.getOperation(ID.profileId, ID.generation, f.request.operationId),
    terminal,
  );
  assert.deepEqual(recovered.calls, []);
});

test("signed recovery snapshots caller identity and a timeout never rewrites the intent", async (t) => {
  const f = await fixture(t);
  await f.writeReceipt();
  const before = await readFile(f.journalPath);
  let ticks = 0;
  const timeout = newHost(
    new FileBrowserOperationJournal(f.journalPath), f.observer,
    () => NOW + 2_000 * ticks++,
  );
  const unavailable = await timeout.host.reconcilePersistedOperation(f.recovery);
  assert.equal(unavailable.terminalObserved, false);
  assert.equal(unavailable.observationReason, "persisted_reconcile_timeout");
  assert.deepEqual(await readFile(f.journalPath), before);
  assert.deepEqual(timeout.calls, []);
  const input = { ...f.recovery };
  const pending = f.recovered.host.reconcilePersistedOperation(input);
  input.operationId = "operation.mutated";
  input.principalId = "principal.mutated";
  assert.equal((await pending).operationId, f.request.operationId);
  assert.deepEqual(f.recovered.calls, []);
});

test("signed recovery cannot replace a retained live profile or discard its pending reply", async (t) => {
  const f = await fixture(t);
  await f.writeReceipt();
  const before = await readFile(f.journalPath);
  const callsBefore = [...f.live.calls];
  await assert.rejects(
    f.live.host.reconcilePersistedOperation(f.recovery), /retained profile/,
  );
  assert.deepEqual(f.live.calls, callsBefore);
  assert.deepEqual(await readFile(f.journalPath), before);
  await assert.rejects(f.live.host.closeProfile(ID), /requiring reconciliation/);
  assert.deepEqual(f.live.calls, callsBefore);
});

test("the existing Agentd persisted route reaches the configured signed observer", async (t) => {
  const f = await fixture(t);
  await f.writeReceipt();
  const toChild = new PassThrough();
  const toParent = new PassThrough();
  const parent = new AgentdBrowserChannel({ input: toParent, output: toChild });
  const child = new AgentdBrowserChannel({ input: toChild, output: toParent });
  const service = new BrowserAgentdService({
    host: f.recovered.host, channel: child, authority: new ParentFinalUseAuthority(child),
  });
  const running = service.run();
  try {
    await parent.send("request", "request.recovery", {
      method: "reconcile_persisted_operation", input: f.recovery,
    });
    const response = await parent.nextFrame();
    assert.equal(response.kind, "response");
    assert.equal(response.payload.ok, true);
    assert.equal(response.payload.result.terminalObserved, true);
    assert.match(response.payload.result.terminalEvidenceDigest, /^[0-9a-f]{64}$/);
    assert.deepEqual(f.recovered.calls, []);
  } finally {
    toChild.end();
    toParent.end();
    await running;
  }
});

test("service main configures signed recovery without starting a worker or exporting authority", async (t) => {
  const f = await fixture(t);
  await f.writeReceipt({ observedAtUnixMs: Date.now() });
  const workerPath = join(f.root, "unused-worker");
  const workerBytes = Buffer.from("not executed by recovery");
  await writeFile(workerPath, workerBytes, { mode: 0o500 });
  const profileRoot = join(f.root, "profiles");
  const child = spawn(
    process.execPath,
    [fileURLToPath(new URL("../src/agentd-service-main.js", import.meta.url))],
    {
      env: {
        PATH: process.env.PATH, LANG: "C.UTF-8", TMPDIR: tmpdir(),
        HEPTA_BROWSER_WORKER_PATH: workerPath,
        HEPTA_BROWSER_WORKER_SHA256: createHash("sha256").update(workerBytes).digest("hex"),
        HEPTA_BROWSER_PROFILE_ROOT: profileRoot,
        HEPTA_BROWSER_JOURNAL_PATH: f.journalPath,
        HEPTA_BROWSER_RECONCILIATION_ROOT: f.receiptRoot,
        HEPTA_BROWSER_RECONCILIATION_OBSERVER_ID: f.options.observerId,
        HEPTA_BROWSER_RECONCILIATION_VERIFYING_KEY: f.options.verifyingKeyHex,
        HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVER_GENERATION: "3",
        HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVED_AT_UNIX_MS: "1000",
        HEPTA_BROWSER_RECONCILIATION_CURRENT_FRONTIER_DIGEST: D4,
      },
    },
  );
  let stderr = "";
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const exited = new Promise((resolve, reject) => {
    child.once("error", reject);
    child.once("close", (code, signal) => resolve({ code, signal }));
  });
  const channel = new AgentdBrowserChannel({ input: child.stdout, output: child.stdin });
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error("service recovery fixture timed out")), 5_000);
  });
  let completed = false;
  try {
    await channel.send("request", "request.service-recovery", {
      method: "reconcile_persisted_operation", input: f.recovery,
    });
    const response = await Promise.race([channel.nextFrame(), timeout]);
    assert.equal(response.kind, "response");
    assert.equal(response.payload.ok, true, JSON.stringify(response.payload));
    assert.equal(response.payload.result.terminalObserved, true);
    assert.equal(response.payload.result.networkAuthority, false);
    assert.equal(response.payload.result.credentialExportAuthority, false);
    // EOF follows the response: closing the parent channel first correctly
    // fences the service and cannot be used as a successful-response fixture.
    child.stdin.end();
    const outcome = await Promise.race([exited, timeout]);
    assert.equal(outcome.code, 0, stderr);
    assert.equal(outcome.signal, null);
    completed = true;
  } finally {
    clearTimeout(timer);
    if (!completed && child.exitCode === null) child.kill("SIGKILL");
    await exited;
  }
  await assert.rejects(stat(profileRoot), { code: "ENOENT" });
  assert.equal((await readFile(f.journalPath, "utf8")).includes(SECRET), false);
});
