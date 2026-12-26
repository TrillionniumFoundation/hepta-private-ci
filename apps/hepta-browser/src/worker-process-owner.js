import { rm } from "node:fs/promises";

// Reserve before opening a profile or spawning. An abandoned caller cannot
// evict a live or unobserved child to make room for another worker.
const MAX_RETAINED_WORKERS = 64;
const retainedWorkers = new Set();

function aborted() {
  const error = new Error("browser worker cleanup observation aborted");
  error.name = "AbortError";
  return error;
}

function exitObservation(code, signal) {
  if (Number.isSafeInteger(code) && code >= 0 && signal === null) {
    return Object.freeze({ code, signal });
  }
  if (code === null && typeof signal === "string" && signal.length > 0) {
    return Object.freeze({ code, signal });
  }
  return null;
}

export class WorkerProcessOwner {
  #child = null;
  #profileDir = null;
  #preparing = true;
  #spawnAttempted = false;
  #spawned = false;
  #spawnFailed = false;
  #exit = null;
  #closed = false;
  #terminationRequested = false;
  #cleanupRequested = false;
  #cleanupStarted = false;
  #cleanupError = null;
  #released = false;
  #waiters = new Set();

  constructor() {
    if (retainedWorkers.size >= MAX_RETAINED_WORKERS) {
      throw new Error("browser worker retained-owner capacity exhausted");
    }
    retainedWorkers.add(this);
  }

  get released() {
    return this.#released;
  }

  get processEnded() {
    return this.#exit !== null || (this.#spawnFailed && this.#closed);
  }

  ownProfile(profileDir) {
    if (!this.#preparing || this.#profileDir !== null || this.#spawnAttempted) {
      throw new TypeError("browser worker profile ownership was already bound");
    }
    this.#profileDir = profileDir;
  }

  beginSpawn() {
    if (this.#spawnAttempted || this.#cleanupRequested) {
      throw new TypeError(
        "browser worker spawn was already attempted or cancelled",
      );
    }
    this.#spawnAttempted = true;
  }

  finishPreparation() {
    this.#preparing = false;
    this.#maybeCleanup();
  }

  bindChild(child) {
    if (!this.#spawnAttempted || this.#child !== null) {
      throw new TypeError("browser worker child ownership was already bound");
    }
    // Retain even a malformed launcher result: failure to observe it is not
    // proof that the launcher did not start a process using this profile.
    this.#child = child;
    if (!child || typeof child.on !== "function") {
      throw new TypeError(
        "launcher did not return an observable child process",
      );
    }
    this.#spawned = Number.isSafeInteger(child.pid) && child.pid > 0;
    child.on("spawn", () => {
      this.#spawned = true;
      this.#spawnFailed = false;
    });
    child.on("error", () => {
      // Node distinguishes a failed spawn from kill/send failures. Only the
      // former, followed by close, proves that there is no child to retain.
      if (!this.#spawned && child.pid === undefined) this.#spawnFailed = true;
    });
    child.on("exit", (code, signal) => {
      const observed = exitObservation(code, signal);
      if (observed !== null && this.#exit === null) this.#exit = observed;
      this.#maybeCleanup();
    });
    child.on("close", (code, signal) => {
      const observed = exitObservation(code, signal);
      if (
        this.#spawnFailed ||
        (this.#exit !== null &&
          observed !== null &&
          observed.code === this.#exit.code &&
          observed.signal === this.#exit.signal)
      ) {
        this.#closed = true;
      }
      this.#maybeCleanup();
    });
    // stderr belongs to this same child; drain it so an unread diagnostics
    // pipe cannot prevent process/stdio settlement. It is never an RPC input.
    child.stderr?.resume?.();
  }

  requestTermination(signal) {
    if (this.#terminationRequested || this.processEnded || !this.#child) return;
    this.#terminationRequested = true;
    try {
      this.#child.kill?.(signal);
    } catch {
      // A signal request, including an error, supplies no exit evidence.
    }
  }

  requestCleanup() {
    this.#cleanupRequested = true;
    this.#maybeCleanup();
  }

  waitForCleanup(signal) {
    if (signal?.aborted) return Promise.reject(aborted());
    if (this.#released) return Promise.resolve();
    if (this.#cleanupError !== null) return Promise.reject(this.#cleanupError);
    return new Promise((resolve, reject) => {
      const entry = {
        resolve,
        reject,
        dispose: () => signal?.removeEventListener("abort", abort),
      };
      const abort = () => {
        this.#waiters.delete(entry);
        entry.dispose();
        reject(aborted());
      };
      this.#waiters.add(entry);
      signal?.addEventListener("abort", abort, { once: true });
      if (signal?.aborted) abort();
    });
  }

  #maybeCleanup() {
    if (this.#preparing || !this.#cleanupRequested || this.#cleanupStarted)
      return;
    const neverSpawned = !this.#spawnAttempted;
    if (!neverSpawned && !(this.processEnded && this.#closed)) return;
    this.#cleanupStarted = true;
    const cleanup =
      this.#profileDir === null
        ? Promise.resolve()
        : rm(this.#profileDir, { recursive: true, force: true });
    cleanup.then(
      () => {
        this.#released = true;
        retainedWorkers.delete(this);
        for (const waiter of this.#waiters) {
          waiter.dispose();
          waiter.resolve();
        }
        this.#waiters.clear();
      },
      (error) => {
        // Keep the exact owner and its profile on cleanup failure. A new spawn
        // must not silently take over a profile whose cleanup did not complete.
        this.#cleanupError = error;
        for (const waiter of this.#waiters) {
          waiter.dispose();
          waiter.reject(error);
        }
        this.#waiters.clear();
      },
    );
  }
}
