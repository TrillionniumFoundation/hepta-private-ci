import { spawn } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { constants } from "node:fs";
import { mkdir, open } from "node:fs/promises";
import { isAbsolute, join } from "node:path";

import { WorkerProcessOwner } from "./worker-process-owner.js";

import {
  BROWSER_OPERATION_RECEIPT_SCHEMA,
  WorkerFrameDecoder,
  buildWorkerFrame,
  encodeWorkerFrame,
  workerPayloadDigest,
} from "./worker-protocol.js";

const DIGEST = /^[0-9a-f]{64}$/;
const ZERO_DIGEST = "0".repeat(64);
const MAX_WORKER_ARTIFACT_BYTES = 512 * 1024 * 1024;
const MAX_ABANDONED_RESPONSES = 1024;

function requireRecord(value, name) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError(`${name} must be an object`);
  }
  return value;
}

function sha256(bytes) {
  return createHash("sha256").update(bytes).digest("hex");
}

function expectedDigest(value, name) {
  if (typeof value !== "string" || !DIGEST.test(value)) {
    throw new TypeError(`${name} must be a lowercase SHA-256 digest`);
  }
  return value;
}

function operationIdentity(input) {
  return Object.freeze({
    operationId: input.operationId,
    operationPayloadDigest: workerPayloadDigest(input),
  });
}

function validateOperationObservation(observed, expected) {
  const observation = requireRecord(observed, "worker operation observation");
  if (observation.operationId !== expected.operationId) {
    throw new TypeError(
      "worker operation observation crossed operation identity",
    );
  }
  if (observation.operationPayloadDigest !== expected.operationPayloadDigest) {
    throw new TypeError(
      "worker operation observation crossed payload identity",
    );
  }
  if (
    !Number.isSafeInteger(observation.observedPageGeneration) ||
    observation.observedPageGeneration < 0
  ) {
    throw new TypeError(
      "worker operation observation page generation is invalid",
    );
  }
  if (
    (observation.observedDocumentDigest !== null &&
      (typeof observation.observedDocumentDigest !== "string" ||
        !DIGEST.test(observation.observedDocumentDigest) ||
        observation.observedDocumentDigest === ZERO_DIGEST)) ||
    (observation.observedPageGeneration === 0 &&
      observation.observedDocumentDigest !== null)
  ) {
    throw new TypeError(
      "worker operation observation document digest is invalid",
    );
  }
  if (typeof observation.terminalObserved !== "boolean") {
    throw new TypeError("worker operation observation terminality is invalid");
  }
  if (
    observation.terminalObserved &&
    (!["succeeded", "failed"].includes(observation.status) ||
      typeof observation.outcomeDigest !== "string" ||
      !DIGEST.test(observation.outcomeDigest) ||
      observation.outcomeDigest === ZERO_DIGEST)
  ) {
    throw new TypeError(
      "worker operation observation terminal receipt is invalid",
    );
  }
  return observation;
}

function requestId(kind, semanticId) {
  const digest = createHash("sha256")
    .update(`${kind}\u0000${semanticId}`)
    .digest("hex");
  return `browser.${kind}.${digest.slice(0, 32)}`;
}

function abortError(message = "browser worker request aborted") {
  const error = new Error(message);
  error.name = "AbortError";
  return error;
}

export class LinuxBubblewrapLauncher {
  constructor({ bwrapPath = "/usr/bin/bwrap" } = {}) {
    if (process.platform !== "linux") {
      throw new TypeError("LinuxBubblewrapLauncher requires Linux");
    }
    if (!isAbsolute(bwrapPath))
      throw new TypeError("bwrapPath must be absolute");
    this.bwrapPath = bwrapPath;
    this.posture = Object.freeze({
      inheritedPrivateChannel: true,
      externalNetworkDenied: true,
      ambientEnvironmentDenied: true,
      userHomeHidden: true,
      hostFilesystemRestricted: true,
      parentDeathCleanup: true,
    });
  }

  argv({ workerPath, profileDir }) {
    if (!isAbsolute(workerPath) || !isAbsolute(profileDir)) {
      throw new TypeError("workerPath and profileDir must be absolute");
    }
    return [
      "--unshare-all",
      "--new-session",
      "--die-with-parent",
      "--clearenv",
      // Start from an empty root and expose only the immutable runtime closure
      // needed by a dynamically linked worker. General host executables,
      // /usr/local, service data and credential roots are deliberately absent.
      "--tmpfs",
      "/",
      "--dir",
      "/usr",
      "--ro-bind-try",
      "/usr/lib",
      "/usr/lib",
      "--ro-bind-try",
      "/usr/lib64",
      "/usr/lib64",
      "--dir",
      "/usr/share",
      "--ro-bind-try",
      "/usr/share/fonts",
      "/usr/share/fonts",
      "--ro-bind-try",
      "/usr/share/fontconfig",
      "/usr/share/fontconfig",
      // GLVND needs its vendor descriptors to load the headless Mesa EGL driver.
      "--ro-bind-try",
      "/usr/share/glvnd/egl_vendor.d",
      "/usr/share/glvnd/egl_vendor.d",
      "--symlink",
      "usr/lib",
      "/lib",
      "--symlink",
      "usr/lib64",
      "/lib64",
      "--dir",
      "/etc",
      "--ro-bind-try",
      "/etc/ld.so.cache",
      "/etc/ld.so.cache",
      "--ro-bind-try",
      "/etc/fonts",
      "/etc/fonts",
      "--ro-bind-try",
      "/etc/ssl",
      "/etc/ssl",
      "--dir",
      "/var",
      "--dir",
      "/var/cache",
      "--ro-bind-try",
      "/var/cache/fontconfig",
      "/var/cache/fontconfig",
      "--tmpfs",
      "/home",
      "--tmpfs",
      "/root",
      "--tmpfs",
      "/run",
      "--tmpfs",
      "/tmp",
      "--proc",
      "/proc",
      "--dev",
      "/dev",
      "--bind",
      profileDir,
      "/hepta-profile",
      "--ro-bind",
      workerPath,
      "/hepta-worker",
      "--chdir",
      "/hepta-profile",
      "--setenv",
      "HOME",
      "/hepta-profile",
      "--setenv",
      "TMPDIR",
      "/tmp",
      "--setenv",
      "HEPTA_BROWSER_WORKER_PROTOCOL",
      "1",
      "/hepta-worker",
    ];
  }

  spawn({ workerPath, profileDir }) {
    return spawn(this.bwrapPath, this.argv({ workerPath, profileDir }), {
      stdio: ["pipe", "pipe", "pipe"],
      env: {},
      shell: false,
      windowsHide: true,
    });
  }
}

class PrivateWorkerClient {
  #child;
  #sessionId;
  #generation;
  #decoder = new WorkerFrameDecoder();
  #nextOutgoingSequence = 1;
  #lastIncomingSequence = 0;
  #pending = new Map();
  #abandoned = new Map();
  #closed = false;
  #onFailure;

  constructor({ child, sessionId, generation, onFailure }) {
    this.#child = child;
    this.#sessionId = sessionId;
    this.#generation = generation;
    this.#onFailure = onFailure;
    child.stdout.on("data", (chunk) => this.#onBytes(chunk));
    child.stdout.on("end", () => {
      try {
        this.#decoder.end();
      } catch (error) {
        this.#failChannel(error);
      }
    });
    child.on("error", (error) => this.#failChannel(error));
    child.stdin.on("error", (error) => this.#failChannel(error));
    child.stdout.on("error", (error) => this.#failChannel(error));
    child.stderr?.on("error", (error) => this.#failChannel(error));
    child.on("exit", () => {
      // Exit may precede the final framed reply still buffered in stdout.
      this.#closed = true;
    });
    child.on("close", (code, signal) => {
      this.#closed = true;
      this.#failAll(
        new Error(
          `browser worker exited before response: code=${code} signal=${signal}`,
        ),
      );
    });
  }

  request(kind, semanticId, payload, { signal, onAdmission } = {}) {
    if (this.#closed)
      return Promise.reject(new Error("browser worker channel is closed"));
    if (signal?.aborted) return Promise.reject(abortError());
    const sequence = this.#nextOutgoingSequence++;
    const id = requestId(kind, semanticId);
    if (this.#pending.has(id) || this.#abandoned.has(id)) {
      return Promise.reject(
        new TypeError("browser worker request identity is already live"),
      );
    }
    const frame = buildWorkerFrame({
      sessionId: this.#sessionId,
      generation: this.#generation,
      sequence,
      kind,
      requestId: id,
      payload,
    });
    const encoded = encodeWorkerFrame(frame);
    return new Promise((resolve, reject) => {
      let writeStarted = false;
      const entry = {
        resolve,
        reject,
        cleanup: null,
        requestKind: kind,
        requestPayloadDigest: frame.payloadDigest,
        requestSequence: sequence,
        admissionObserved: false,
        onAdmission,
      };
      const abort = () => {
        if (!this.#pending.delete(id)) return;
        entry.cleanup?.();
        if (writeStarted) {
          this.#retainAbandoned(id, entry);
        }
        reject(abortError());
      };
      this.#pending.set(id, entry);
      if (signal) {
        signal.addEventListener("abort", abort, { once: true });
        entry.cleanup = () => signal.removeEventListener("abort", abort);
        if (signal.aborted) {
          abort();
          return;
        }
      }
      writeStarted = true;
      try {
        this.#child.stdin.write(encoded, (error) => {
          if (error) {
            if (this.#pending.delete(id)) {
              entry.cleanup?.();
              // A failed completion does not prove that no bytes entered the
              // channel. Keep the same bounded late-response identity used
              // by cancellation; reconciliation, not retry, observes outcome.
              this.#retainAbandoned(id, entry);
              reject(error);
            }
            return;
          }
          // A local write completion does not establish worker admission.
        });
      } catch (error) {
        this.#failChannel(error);
        reject(error);
      }
    });
  }

  close() {
    this.#closed = true;
    try {
      this.#child.stdin.end();
    } catch {
      /* Owner still awaits actual exit. */
    }
    this.#failAll(new Error("browser worker channel closed"));
    this.#abandoned.clear();
  }

  #retainAbandoned(id, entry) {
    if (this.#abandoned.size >= MAX_ABANDONED_RESPONSES) {
      this.#failChannel(
        new Error("browser worker abandoned-response capacity exhausted"),
      );
      return;
    }
    // Retain only immutable request bindings and acknowledgement state.
    // Late frames must not capture a new caller or authorize a redispatch.
    this.#abandoned.set(id, {
      requestKind: entry.requestKind,
      requestPayloadDigest: entry.requestPayloadDigest,
      requestSequence: entry.requestSequence,
      admissionObserved: entry.admissionObserved,
    });
  }

  #onBytes(chunk) {
    let frames;
    try {
      frames = this.#decoder.push(chunk);
    } catch (error) {
      this.#failChannel(error);
      return;
    }
    for (const frame of frames) {
      if (
        frame.sessionId !== this.#sessionId ||
        frame.generation !== this.#generation
      ) {
        this.#failChannel(
          new TypeError(
            "browser worker response crossed session or generation",
          ),
        );
        return;
      }
      if (frame.sequence !== this.#lastIncomingSequence + 1) {
        this.#failChannel(
          new TypeError("browser worker response sequence is not monotonic"),
        );
        return;
      }
      this.#lastIncomingSequence = frame.sequence;
      if (frame.kind !== "response" && frame.kind !== "dispatch_boundary") {
        this.#failChannel(
          new TypeError("browser worker emitted an unexpected frame kind"),
        );
        return;
      }
      const pending = this.#pending.get(frame.requestId);
      const retained = pending ?? this.#abandoned.get(frame.requestId);
      if (!retained) {
        this.#failChannel(
          new TypeError("browser worker response has no pending request"),
        );
        return;
      }
      let payload;
      try {
        payload = requireRecord(frame.payload, "worker response payload");
        if (frame.kind === "dispatch_boundary") {
          const expectedKeys = [
            "localDispatchCrossed",
            "requestKind",
            "requestPayloadDigest",
            "requestSequence",
          ];
          const keys = Object.keys(payload).sort();
          if (
            retained.requestKind !== "dispatch" ||
            retained.admissionObserved ||
            payload.localDispatchCrossed !== true ||
            payload.requestKind !== retained.requestKind ||
            payload.requestPayloadDigest !== retained.requestPayloadDigest ||
            payload.requestSequence !== retained.requestSequence ||
            keys.length !== expectedKeys.length ||
            keys.some((key, index) => key !== expectedKeys[index])
          ) {
            throw new TypeError(
              "browser worker dispatch admission did not bind the exact request",
            );
          }
          retained.admissionObserved = true;
          pending?.onAdmission?.();
          continue;
        }
        if (
          retained.requestKind === "dispatch" &&
          !retained.admissionObserved &&
          !(payload.ok === false && typeof payload.error === "string")
        ) {
          throw new TypeError(
            "browser worker returned dispatch result before admission boundary",
          );
        }
      } catch (error) {
        this.#failChannel(error);
        return;
      }
      if (!pending) {
        this.#abandoned.delete(frame.requestId);
        continue;
      }
      this.#pending.delete(frame.requestId);
      pending.cleanup?.();
      try {
        if (payload.ok === true) {
          pending.resolve(
            requireRecord(payload.observation, "worker observation"),
          );
        } else if (payload.ok === false && typeof payload.error === "string") {
          pending.reject(
            new Error(`browser worker rejected request: ${payload.error}`),
          );
        } else {
          pending.reject(
            new TypeError("browser worker response payload is invalid"),
          );
        }
      } catch (error) {
        pending.reject(error);
      }
    }
  }

  #failChannel(error) {
    if (this.#closed) return;
    this.#closed = true;
    this.#failAll(error);
    this.#onFailure(error);
  }

  #failAll(error) {
    for (const pending of this.#pending.values()) {
      pending.cleanup?.();
      pending.reject(error);
    }
    this.#pending.clear();
  }
}

export class SubprocessBrowserDriver {
  #workerPath;
  #workerDigest;
  #profileRoot;
  #launcher;
  #child = null;
  #client = null;
  #profileDir = null;
  #verifiedWorkerPath = null;
  #sessionId = null;
  #generation = null;
  #processId = null;
  #owner = null;
  #ready = false;
  #stopRequested = false;
  #shutdownRequested = false;

  constructor({ workerPath, workerDigest, profileRoot, launcher }) {
    if (!isAbsolute(workerPath))
      throw new TypeError("workerPath must be absolute");
    if (!isAbsolute(profileRoot))
      throw new TypeError("profileRoot must be absolute");
    requireRecord(launcher, "launcher");
    const posture = requireRecord(launcher.posture, "launcher.posture");
    for (const key of [
      "inheritedPrivateChannel",
      "externalNetworkDenied",
      "ambientEnvironmentDenied",
      "userHomeHidden",
      "hostFilesystemRestricted",
      "parentDeathCleanup",
    ]) {
      if (posture[key] !== true)
        throw new TypeError(`launcher posture does not enforce ${key}`);
    }
    if (typeof launcher.spawn !== "function")
      throw new TypeError("launcher.spawn must be a function");
    this.#workerPath = workerPath;
    this.#workerDigest = expectedDigest(workerDigest, "workerDigest");
    this.#profileRoot = profileRoot;
    this.#launcher = launcher;
  }

  async start(input, { signal } = {}) {
    if (signal?.aborted) throw abortError();
    if (this.#shutdownRequested)
      throw new TypeError("browser worker owner is shut down");
    if (this.#owner && !this.#owner.released) {
      throw new TypeError(
        "browser worker is already started or its owner is retained",
      );
    }
    // Synchronous reservation also excludes two starts racing before their
    // first await. Only this owner's own exit/close may release the slot.
    const owner = new WorkerProcessOwner();
    this.#owner = owner;
    this.#child = null;
    this.#client = null;
    this.#ready = false;
    this.#stopRequested = false;
    this.#sessionId = input.profileId;
    this.#generation = input.generation;
    this.#processId = null;
    try {
      const verifiedWorkerBytes = await this.#readVerifiedWorkerArtifact();
      if (signal?.aborted) throw abortError();
      await mkdir(this.#profileRoot, { recursive: true, mode: 0o700 });
      this.#profileDir = join(
        this.#profileRoot,
        `${input.profileId}.${input.generation}.${randomUUID()}`,
      );
      await mkdir(this.#profileDir, { mode: 0o700 });
      owner.ownProfile(this.#profileDir);
      this.#verifiedWorkerPath = join(this.#profileDir, ".verified-worker");
      await this.#writePrivateVerifiedWorker(verifiedWorkerBytes);
      if (signal?.aborted) throw abortError();
      owner.beginSpawn();
      this.#child = this.#launcher.spawn({
        workerPath: this.#verifiedWorkerPath,
        profileDir: this.#profileDir,
      });
      owner.bindChild(this.#child);
      if (!this.#child?.stdin || !this.#child?.stdout) {
        throw new TypeError(
          "launcher did not return a pipe-connected child process",
        );
      }
      this.#processId = `servo.pid.${this.#child.pid}`;
      this.#client = new PrivateWorkerClient({
        child: this.#child,
        sessionId: this.#sessionId,
        generation: this.#generation,
        onFailure: () => {
          if (this.#owner === owner) {
            this.#ready = false;
            this.#stopRequested = true;
          }
          owner.requestCleanup();
          owner.requestTermination("SIGKILL");
        },
      });
      const observed = await this.#client.request(
        "start",
        `${input.profileId}.${input.generation}`,
        { ...input, operationReceiptSchema: BROWSER_OPERATION_RECEIPT_SCHEMA },
        { signal },
      );
      if (observed.started !== true)
        throw new TypeError("worker did not acknowledge start");
      if (
        observed.operationReceiptSchema !== BROWSER_OPERATION_RECEIPT_SCHEMA
      ) {
        throw new TypeError(
          "worker did not confirm the bound operation receipt contract",
        );
      }
      if (signal?.aborted) throw abortError();
      if (this.#stopRequested || owner.processEnded) {
        throw new TypeError("browser worker ended or was fenced during start");
      }
      this.#ready = true;
      return { started: true, processId: this.#processId };
    } catch (error) {
      this.#ready = false;
      this.#stopRequested = true;
      this.#client?.close();
      owner.requestCleanup();
      owner.requestTermination("SIGKILL");
      throw error;
    } finally {
      owner.finishPreparation();
    }
  }

  async observe(input, { signal } = {}) {
    this.#requireSession(input);
    return this.#client.request("observe", `page.${input.profileId}`, input, {
      signal,
    });
  }

  async dispatch(input, { signal } = {}) {
    this.#requireSession(input);
    const expected = operationIdentity(input);
    let crossed = false;
    let resolveBoundary;
    const boundary = new Promise((resolve) => {
      resolveBoundary = resolve;
    });
    const response = this.#client
      .request("dispatch", input.operationId, input, {
        signal,
        onAdmission: () => {
          if (crossed) return;
          crossed = true;
          resolveBoundary();
        },
      })
      .then((observed) => validateOperationObservation(observed, expected));
    let earlyError = null;
    const settled = response.then(
      () => "resolved",
      (error) => {
        earlyError = error;
        return "rejected";
      },
    );
    const first = await Promise.race([
      boundary.then(() => "boundary"),
      settled,
    ]);
    if (first === "rejected" && !crossed) throw earlyError;
    if (!crossed) {
      throw new TypeError("browser worker dispatch settled without admission");
    }
    // Keep the private response handler alive so a late worker reply cannot
    // become an unhandled rejection or poison the framed channel. External
    // terminality is intentionally obtained through reconcile().
    response.catch(() => {});
    return { terminalObserved: false };
  }

  async reconcile(input, { signal } = {}) {
    this.#requireSession(input);
    const expected = operationIdentity(input);
    const observed = await this.#client.request(
      "reconcile",
      input.operationId,
      input,
      {
        signal,
      },
    );
    return validateOperationObservation(observed, expected);
  }

  async shutdown({ signal } = {}) {
    // The service owner supplies no external PID or replacement identity.
    // start reserves these fields and the exact owner before its first await.
    this.#shutdownRequested = true;
    this.#ready = false;
    if (!this.#owner) return { stopped: true };
    if (this.#client === null) {
      // Preparation has reserved the owner but may still be reading the
      // verified artifact. Cancellation prevents beginSpawn; retain the same
      // owner until preparation and its profile cleanup actually settle.
      this.#stopRequested = true;
      this.#owner.requestCleanup();
      await this.#owner.waitForCleanup(signal);
      return { stopped: true };
    }
    return this.stop(
      { profileId: this.#sessionId, generation: this.#generation },
      { signal },
    );
  }

  async stop(input, { signal } = {}) {
    this.#requireIdentity(input);
    if (signal?.aborted) throw abortError();
    const owner = this.#owner;
    const client = this.#client;
    if (!this.#stopRequested) {
      this.#stopRequested = true;
      this.#ready = false;
      try {
        if (!owner.processEnded) {
          const observed = await client.request(
            "stop",
            `${input.profileId}.${input.generation}`,
            input,
            { signal },
          );
          if (observed.stopped !== true)
            throw new TypeError("worker did not acknowledge stop");
        }
      } finally {
        client?.close();
        owner.requestCleanup();
        owner.requestTermination("SIGTERM");
      }
    }
    // The acknowledgement is only a protocol response. Actual same-child
    // exit and closed stdio, then profile cleanup, establish stopped=true.
    // Cancelling this wait leaves the owner and its event observers retained.
    await owner.waitForCleanup(signal);
    return { stopped: true };
  }

  async #readVerifiedWorkerArtifact() {
    const noFollow = constants.O_NOFOLLOW ?? 0;
    const handle = await open(this.#workerPath, constants.O_RDONLY | noFollow);
    try {
      const info = await handle.stat();
      if (
        !info.isFile() ||
        info.size < 1 ||
        info.size > MAX_WORKER_ARTIFACT_BYTES
      ) {
        throw new TypeError(
          "browser worker artifact must be a bounded regular file",
        );
      }
      const bytes = await handle.readFile();
      if (sha256(bytes) !== this.#workerDigest) {
        throw new TypeError("browser worker artifact digest mismatch");
      }
      return bytes;
    } finally {
      await handle.close();
    }
  }

  async #writePrivateVerifiedWorker(bytes) {
    const noFollow = constants.O_NOFOLLOW ?? 0;
    const flags =
      constants.O_WRONLY | constants.O_CREAT | constants.O_EXCL | noFollow;
    const handle = await open(this.#verifiedWorkerPath, flags, 0o500);
    try {
      await handle.writeFile(bytes);
      await handle.sync();
      const info = await handle.stat();
      if (!info.isFile() || info.size !== bytes.length) {
        throw new TypeError(
          "verified browser worker copy is not a regular exact-length file",
        );
      }
    } finally {
      await handle.close();
    }
  }

  #requireSession(input) {
    if (
      !this.#ready ||
      !this.#child ||
      !this.#client ||
      this.#owner.processEnded
    )
      throw new TypeError("browser worker is not started");
    this.#requireIdentity(input);
  }

  #requireIdentity(input) {
    if (!this.#owner) throw new TypeError("browser worker is not started");
    const generation = input.generation ?? input.profileGeneration;
    if (
      input.profileId !== this.#sessionId ||
      generation !== this.#generation
    ) {
      throw new TypeError("browser worker session or generation mismatch");
    }
    if (input.processId !== undefined && input.processId !== this.#processId) {
      throw new TypeError("browser worker process identity mismatch");
    }
  }
}
