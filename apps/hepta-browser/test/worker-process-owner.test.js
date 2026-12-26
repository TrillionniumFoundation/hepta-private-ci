import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { EventEmitter } from "node:events";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { PassThrough } from "node:stream";
import test from "node:test";

import { WorkerProcessOwner } from "../src/worker-process-owner.js";
import { SubprocessBrowserDriver } from "../src/worker-driver.js";

const posture = Object.freeze({
  inheritedPrivateChannel: true,
  externalNetworkDenied: true,
  ambientEnvironmentDenied: true,
  userHomeHidden: true,
  hostFilesystemRestricted: true,
  parentDeathCleanup: true,
});
const input = Object.freeze({ profileId: "profile.custody", generation: 1 });

function fakeChild() {
  const child = new EventEmitter();
  child.pid = 4242;
  child.stderr = new PassThrough();
  child.kill = () => true;
  return child;
}

async function profile(t) {
  const dir = await mkdtemp(join(tmpdir(), "hepta-browser-owner-"));
  const file = join(dir, "custody");
  await writeFile(file, "original profile bytes");
  t.after(() => rm(dir, { recursive: true, force: true }));
  return { dir, file };
}

test(
  "stop acknowledgement and signal delivery retain the real child and profile until exit",
  { timeout: 5000, skip: process.platform === "win32" },
  async (t) => {
    const dir = await mkdtemp(join(tmpdir(), "hepta-browser-real-owner-"));
    const worker = join(dir, "worker.mjs");
    const protocol = new URL("../src/worker-protocol.js", import.meta.url).href;
    const source = `import { WorkerFrameDecoder, buildWorkerFrame, encodeWorkerFrame } from ${JSON.stringify(protocol)};
const decoder = new WorkerFrameDecoder();
let sequence = 1;
process.on('SIGTERM', () => process.send({ kind: 'signal' }));
process.on('message', message => { if (message === 'exit') process.exit(7); });
process.stdin.on('data', bytes => {
  for (const request of decoder.push(bytes)) {
    const observation = request.kind === 'start'
      ? { started: true, operationReceiptSchema: request.payload.operationReceiptSchema }
      : { stopped: true };
    process.stdout.write(encodeWorkerFrame(buildWorkerFrame({ sessionId: request.sessionId,
      generation: request.generation, sequence: sequence++, kind: 'response', requestId: request.requestId,
      payload: { ok: true, observation } })), () => process.send({ kind: request.kind }));
  }
});
`;
    await writeFile(worker, source, { mode: 0o500 });
    const messages = [];
    const waiters = new Map();
    let child;
    let closed;
    let closedObserved = false;
    let profileDir;
    let spawnCount = 0;
    const driver = new SubprocessBrowserDriver({
      workerPath: worker,
      workerDigest: createHash("sha256").update(source).digest("hex"),
      profileRoot: join(dir, "profiles"),
      launcher: {
        // This launcher is a test process fixture, not an isolation qualification.
        posture,
        spawn({ workerPath, profileDir: owned }) {
          spawnCount += 1;
          profileDir = owned;
          child = spawn(
            process.execPath,
            ["--experimental-default-type=module", workerPath],
            {
              stdio: ["pipe", "pipe", "pipe", "ipc"],
              shell: false,
            },
          );
          closed = new Promise((resolve) =>
            child.once("close", (code, signal) => {
              closedObserved = true;
              resolve({ code, signal });
            }),
          );
          child.on("message", (message) => {
            messages.push(message.kind);
            waiters.get(message.kind)?.();
            waiters.delete(message.kind);
          });
          return child;
        },
      },
    });
    const message = (kind) =>
      messages.includes(kind)
        ? Promise.resolve()
        : new Promise((resolve) => waiters.set(kind, resolve));
    t.after(async () => {
      if (child && !closedObserved) child.kill("SIGKILL");
      if (closed) await closed;
      if (child) await driver.stop(input).catch(() => {});
      await rm(dir, { recursive: true, force: true });
    });
    const started = await driver.start(input);
    assert.equal(started.processId, `servo.pid.${child.pid}`);
    assert.equal(
      await readFile(join(profileDir, ".verified-worker"), "utf8"),
      source,
    );
    const controller = new AbortController();
    const stopping = driver.stop(
      { ...input, processId: started.processId },
      { signal: controller.signal },
    );
    const rejected = assert.rejects(stopping, { name: "AbortError" });
    await message("stop");
    await message("signal");
    assert.equal(closedObserved, false);
    assert.equal(child.exitCode, null);
    assert.equal(
      await readFile(join(profileDir, ".verified-worker"), "utf8"),
      source,
    );
    controller.abort();
    await rejected;
    await assert.rejects(driver.start(input), /owner is retained/);
    await assert.rejects(
      driver.dispatch({ ...input, operationId: "operation.after-stop" }),
      /not started/,
    );
    assert.equal(spawnCount, 1);
    child.send("exit");
    assert.deepEqual(await closed, { code: 7, signal: null });
    assert.deepEqual(await driver.stop(input), { stopped: true });
    await assert.rejects(readFile(join(profileDir, ".verified-worker")), {
      code: "ENOENT",
    });
    assert.equal(messages.filter((kind) => kind === "stop").length, 1);
  },
);

test("exit alone or kill errors cannot discard a profile with unclosed child pipes", async (t) => {
  const { dir, file } = await profile(t);
  const owner = new WorkerProcessOwner();
  const child = fakeChild();
  let killCount = 0;
  child.kill = () => {
    killCount += 1;
    throw new Error("injected signal failure");
  };
  owner.ownProfile(dir);
  owner.beginSpawn();
  owner.bindChild(child);
  owner.finishPreparation();
  owner.requestCleanup();
  owner.requestTermination("SIGTERM");
  owner.requestTermination("SIGKILL");
  child.emit("error", new Error("the same live child could not be killed"));
  child.emit("close", null, null);
  assert.equal(owner.processEnded, false);
  assert.equal(owner.released, false);
  assert.equal(killCount, 1);
  assert.equal(await readFile(file, "utf8"), "original profile bytes");
  child.emit("exit", 9, null);
  assert.equal(owner.processEnded, true);
  assert.equal(owner.released, false);
  assert.equal(await readFile(file, "utf8"), "original profile bytes");
  child.emit("close", 8, null);
  assert.equal(owner.released, false);
  child.emit("close", 9, null);
  await owner.waitForCleanup();
  assert.equal(owner.released, true);
  await assert.rejects(readFile(file), { code: "ENOENT" });
});

test("a cancelled preparer retains its new profile until preparation actually finishes", async (t) => {
  const { dir, file } = await profile(t);
  const owner = new WorkerProcessOwner();
  owner.requestCleanup();
  owner.ownProfile(dir);
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(owner.released, false);
  assert.equal(await readFile(file, "utf8"), "original profile bytes");
  assert.throws(() => owner.beginSpawn(), /cancelled/);
  owner.finishPreparation();
  await owner.waitForCleanup();
  assert.equal(owner.released, true);
});

test("failed-spawn evidence releases only after Node has closed the failed child", async (t) => {
  const { dir, file } = await profile(t);
  const owner = new WorkerProcessOwner();
  const child = spawn(join(dir, "missing-worker"), [], {
    stdio: ["pipe", "pipe", "pipe"],
  });
  owner.ownProfile(dir);
  owner.beginSpawn();
  owner.bindChild(child);
  owner.finishPreparation();
  owner.requestCleanup();
  const error = await new Promise((resolve) => child.once("error", resolve));
  assert.equal(error.code, "ENOENT");
  await owner.waitForCleanup();
  assert.equal(owner.released, true);
  await assert.rejects(readFile(file), { code: "ENOENT" });
});

test("retained-owner capacity refuses new work without evicting an unknown child", async () => {
  const owners = Array.from({ length: 64 }, () => new WorkerProcessOwner());
  const retained = owners[0];
  const child = fakeChild();
  retained.beginSpawn();
  retained.bindChild(child);
  retained.finishPreparation();
  retained.requestCleanup();
  assert.throws(() => new WorkerProcessOwner(), /capacity exhausted/);
  assert.equal(retained.released, false);
  for (const owner of owners.slice(1)) {
    owner.requestCleanup();
    owner.finishPreparation();
    await owner.waitForCleanup();
  }
  assert.equal(retained.released, false);
  child.emit("exit", null, "SIGTERM");
  child.emit("close", null, "SIGTERM");
  await retained.waitForCleanup();
  const next = new WorkerProcessOwner();
  next.requestCleanup();
  next.finishPreparation();
  await next.waitForCleanup();
});
