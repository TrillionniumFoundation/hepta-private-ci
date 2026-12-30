import assert from "node:assert/strict";
import { generateKeyPairSync, sign } from "node:crypto";
import { chmod, link, mkdir, mkdtemp, readFile, rm, symlink, unlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import {
  FilePersistedEffectReconciler, persistedEffectObservationSigningBytes,
} from "../src/persisted-reconciler.js";

const D1 = "1".repeat(64);
const D2 = "2".repeat(64);
const D3 = "3".repeat(64);
const D4 = "4".repeat(64);

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), "hepta-signed-reader-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const pair = generateKeyPairSync("ed25519");
  const spki = pair.publicKey.export({ format: "der", type: "spki" });
  const options = {
    observerId: "observer.1", verifyingKeyHex: spki.subarray(spki.length - 32).toString("hex"),
    minimumObserverGeneration: 1, minimumObservedAtUnixMs: 1,
    currentFrontierDigest: D4, now: () => 1000, maxFutureSkewMs: 0,
  };
  const input = {
    profileId: "profile.1", profileGeneration: 7, operationId: "operation.1",
    requestDigest: D1, semanticDigest: D2,
  };
  const body = {
    schema: "hepta.browser.persisted-effect-observation.v2", version: 2,
    observerId: options.observerId, observerGeneration: 1,
    observedAtUnixMs: 1000, frontierDigest: D4,
    ...input, terminalObserved: true, status: "succeeded", outcomeDigest: D3,
  };
  body.signature = sign(
    null, persistedEffectObservationSigningBytes(body), pair.privateKey,
  ).toString("hex");
  const path = join(root, "profile.1.7.operation.1.json");
  await writeFile(path, JSON.stringify(body), { mode: 0o600 });
  return { root, path, input, body, options, reader: new FilePersistedEffectReconciler(root, options) };
}

test("signed reader snapshots identity before its first filesystem await", async (t) => {
  const f = await fixture(t);
  const input = { ...f.input };
  const pending = f.reader.observe(input);
  input.profileId = "profile.changed";
  input.operationId = "operation.changed";
  input.requestDigest = D3;
  const observed = await pending;
  assert.equal(observed.terminalObserved, true);
  assert.equal(observed.operationId, f.input.operationId);
  assert.equal(observed.requestDigest, D1);
  assert.equal(observed.semanticDigest, D2);
  assert.ok(Object.isFrozen(observed));
});

test("signed reader rejects oversized files links directories and public permission modes", async (t) => {
  const f = await fixture(t);
  const original = await readFile(f.path);
  await writeFile(f.path, Buffer.alloc(65_537, 0x20));
  await assert.rejects(f.reader.observe(f.input), /bounded regular file/);
  await unlink(f.path);
  await mkdir(f.path, { mode: 0o700 });
  await assert.rejects(f.reader.observe(f.input), /wrong file type/);
  await rm(f.path, { recursive: true });
  const target = join(f.root, "actual.json");
  await writeFile(target, original, { mode: 0o600 });
  await link(target, f.path);
  await assert.rejects(f.reader.observe(f.input), /one link/);
  await unlink(f.path);
  if (process.platform !== "win32") {
    await symlink(target, f.path);
    await assert.rejects(f.reader.observe(f.input), /wrong file type/);
    await unlink(f.path);
    await writeFile(f.path, original, { mode: 0o600 });
    await chmod(f.path, 0o644);
    await assert.rejects(f.reader.observe(f.input), /permissions are too broad/);
    await chmod(f.path, 0o600);
    await chmod(f.root, 0o755);
    await assert.rejects(f.reader.observe(f.input), /permissions are too broad/);
    await chmod(f.root, 0o700);
    const rootLink = f.root + "-link";
    await symlink(f.root, rootLink);
    try {
      const alias = new FilePersistedEffectReconciler(rootLink, f.options);
      await assert.rejects(alias.observe(f.input), /wrong file type|symlink/);
    } finally {
      await unlink(rootLink);
    }
  } else {
    await writeFile(f.path, original, { mode: 0o600 });
  }
  assert.equal((await f.reader.observe(f.input)).terminalObserved, true);
});

test("signed reader cancellation settles without mutating receipt bytes and rejects invalid UTF8", async (t) => {
  const f = await fixture(t);
  const original = await readFile(f.path);
  const cancelled = new AbortController();
  const reason = new Error("cancelled observer read");
  cancelled.abort(reason);
  await assert.rejects(f.reader.observe(f.input, { signal: cancelled.signal }), reason);
  const during = new AbortController();
  const pending = f.reader.observe(f.input, { signal: during.signal });
  during.abort(reason);
  await assert.rejects(pending, reason);
  assert.deepEqual(await readFile(f.path), original);
  await writeFile(f.path, Buffer.from([0x7b, 0xff, 0x7d]));
  await assert.rejects(f.reader.observe(f.input), /encoded data|encoding/i);
});
