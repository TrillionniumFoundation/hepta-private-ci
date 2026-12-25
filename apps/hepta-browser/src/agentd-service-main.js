#!/usr/bin/env node

import { isAbsolute } from "node:path";

import {
  AgentdBrowserChannel,
  BrowserAgentdService,
  ParentFinalUseAuthority,
} from "./agentd-service.js";
import { FileBrowserOperationJournal } from "./journal.js";
import { FilePersistedEffectReconciler } from "./persisted-reconciler.js";
import { runOwnedBrowserService } from "./service-lifecycle.js";
import { BrowserProfileHost } from "./runtime.js";
import {
  LinuxBubblewrapLauncher,
  SubprocessBrowserDriver,
} from "./worker-driver.js";

function required(name) {
  const value = process.env[name];
  if (typeof value !== "string" || value.length === 0) {
    throw new TypeError(`${name} is required`);
  }
  return value;
}

function requiredAbsolutePath(name) {
  const value = required(name);
  if (!isAbsolute(value)) throw new TypeError(`${name} must be absolute`);
  return value;
}

function requiredDigest(name) {
  const value = required(name);
  if (!/^[0-9a-f]{64}$/.test(value)) {
    throw new TypeError(`${name} must be a lowercase SHA-256 digest`);
  }
  return value;
}

function optionalPositiveInteger(name, fallback) {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new TypeError(`${name} must be a positive safe integer`);
  }
  return value;
}

function requiredPositiveInteger(name) {
  const value = Number(required(name));
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new TypeError(`${name} must be a positive safe integer`);
  }
  return value;
}

if (process.platform !== "linux") {
  throw new TypeError(
    "current Agentd Browser service requires the qualified Linux launcher",
  );
}

const channel = new AgentdBrowserChannel({
  input: process.stdin,
  output: process.stdout,
});
const authority = new ParentFinalUseAuthority(channel);
const driver = new SubprocessBrowserDriver({
  workerPath: requiredAbsolutePath("HEPTA_BROWSER_WORKER_PATH"),
  workerDigest: requiredDigest("HEPTA_BROWSER_WORKER_SHA256"),
  profileRoot: requiredAbsolutePath("HEPTA_BROWSER_PROFILE_ROOT"),
  launcher: new LinuxBubblewrapLauncher({
    bwrapPath: process.env.HEPTA_BROWSER_BWRAP_PATH ?? "/usr/bin/bwrap",
  }),
});
const journal = new FileBrowserOperationJournal(
  requiredAbsolutePath("HEPTA_BROWSER_JOURNAL_PATH"),
);
const driverCallTimeoutMs = optionalPositiveInteger(
  "HEPTA_BROWSER_DRIVER_TIMEOUT_MS",
  30_000,
);
const reconciliationRoot = process.env.HEPTA_BROWSER_RECONCILIATION_ROOT;
const persistedReconciler = reconciliationRoot === undefined
  ? null
  : new FilePersistedEffectReconciler(
      requiredAbsolutePath("HEPTA_BROWSER_RECONCILIATION_ROOT"),
      {
        observerId: required("HEPTA_BROWSER_RECONCILIATION_OBSERVER_ID"),
        verifyingKeyHex: requiredDigest("HEPTA_BROWSER_RECONCILIATION_VERIFYING_KEY"),
        minimumObserverGeneration: requiredPositiveInteger(
          "HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVER_GENERATION",
        ),
        minimumObservedAtUnixMs: requiredPositiveInteger(
          "HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVED_AT_UNIX_MS",
        ),
        currentFrontierDigest: requiredDigest(
          "HEPTA_BROWSER_RECONCILIATION_CURRENT_FRONTIER_DIGEST",
        ),
        maxFutureSkewMs: optionalPositiveInteger(
          "HEPTA_BROWSER_RECONCILIATION_MAX_FUTURE_SKEW_MS", 60_000,
        ),
      },
    );
const host = new BrowserProfileHost({
  driver,
  authority,
  journal,
  persistedReconciler,
  driverCallTimeoutMs,
});
const service = new BrowserAgentdService({ host, channel, authority });

try {
  await runOwnedBrowserService({
    service,
    channel,
    host,
    driver,
    timeoutMs: driverCallTimeoutMs,
  });
} catch (error) {
  process.stderr.write(
    `hepta-browser Agentd service failed: ${String(error?.message ?? error)}\n`,
  );
  process.exitCode = 1;
}
