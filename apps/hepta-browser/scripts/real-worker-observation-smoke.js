#!/usr/bin/env node

import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

import {
  LinuxBubblewrapLauncher,
  SubprocessBrowserDriver,
} from "../src/worker-driver.js";
import { workerPayloadDigest } from "../src/worker-protocol.js";

if (!process.argv[2])
  throw new Error("usage: real-worker-observation-smoke.js WORKER_BINARY");
const workerPath = resolve(process.argv[2]);
const workerBytes = await readFile(workerPath);
const workerDigest = createHash("sha256").update(workerBytes).digest("hex");
const root = await mkdtemp(join(tmpdir(), "hepta-servo-observation-smoke-"));
const driver = new SubprocessBrowserDriver({
  workerPath,
  workerDigest,
  profileRoot: join(root, "profiles"),
  launcher: new LinuxBubblewrapLauncher({ bwrapPath: "/usr/bin/bwrap" }),
});
const session = {
  profileId: "profile.operation-smoke",
  principalId: "principal.operation-smoke",
  generation: 1,
};
let processId;
let result;

try {
  const started = await driver.start(
    {
      ...session,
      manifestDigest: "1".repeat(64),
      grantDigest: "1".repeat(64),
      allowedOrigins: ["https://example.test"],
    },
    { signal: AbortSignal.timeout(30_000) },
  );
  processId = started.processId;
  assert.match(processId, /^servo\.pid\./);
  // The private worker must reject the declared destination mismatch before
  // any load. This tests its real terminal wire without permitting network.
  const operation = {
    ...session,
    processId,
    operationId: "operation.rejected-navigation",
    pageGeneration: 0,
    documentDigest: null,
    destinationOrigin: "https://different.test",
    typedAction: { kind: "navigate", url: "https://example.test/" },
  };
  const dispatched = await driver.dispatch(operation, {
    signal: AbortSignal.timeout(30_000),
  });
  assert.equal(dispatched.terminalObserved, false);
  const terminal = await driver.reconcile(operation, {
    signal: AbortSignal.timeout(30_000),
  });
  assert.equal(terminal.terminalObserved, true);
  assert.equal(terminal.status, "failed");
  assert.equal(
    terminal.terminalReason,
    "destination_origin_does_not_match_navigation",
  );
  assert.equal(terminal.operationId, operation.operationId);
  assert.equal(terminal.operationPayloadDigest, workerPayloadDigest(operation));
  assert.equal(terminal.observedPageGeneration, 0);
  assert.equal(terminal.observedDocumentDigest, null);
  await driver.dispatch(operation, { signal: AbortSignal.timeout(30_000) });
  assert.deepEqual(
    await driver.reconcile(operation, {
      signal: AbortSignal.timeout(30_000),
    }),
    terminal,
  );
  await assert.rejects(
    driver.reconcile(
      { ...operation, destinationOrigin: "https://example.test" },
      { signal: AbortSignal.timeout(30_000) },
    ),
    /reconciliation payload drifted from dispatch/,
  );
  result = {
    schema: "hepta.browser.real-worker-observation-smoke.v1",
    workerSha256: workerDigest,
    originalOperationBound: true,
    originalPayloadBound: true,
    terminalReplayUnchanged: true,
    changedPayloadRejected: true,
    destinationMismatchRejectedBeforeNavigation: true,
  };
} finally {
  try {
    if (processId) {
      const stopped = await driver.stop(
        { ...session, processId },
        { signal: AbortSignal.timeout(30_000) },
      );
      assert.equal(stopped.stopped, true);
    }
  } finally {
    await rm(root, { recursive: true, force: true });
  }
}
process.stdout.write(JSON.stringify(result) + "\n");
