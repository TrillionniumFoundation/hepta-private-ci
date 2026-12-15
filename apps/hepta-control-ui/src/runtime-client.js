const STABLE_ID = /^[A-Za-z0-9._:-]{1,128}$/;
const DIGEST = /^[0-9a-f]{64}$/;
const ZERO_DIGEST = "0".repeat(64);
const STATUSES = new Set([
  "pending",
  "indeterminate",
  "succeeded",
  "failed",
  "cancelled",
  "rejected",
]);
const MAX_PENDING = 1024;
const MAX_COMPLETED = 1024;

function record(value, name) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError(`${name} must be an object`);
  }
  return value;
}

function stableId(value, name) {
  if (typeof value !== "string" || !STABLE_ID.test(value)) {
    throw new TypeError(`${name} must be a bounded stable identifier`);
  }
  return value;
}

function digest(value, name) {
  if (
    typeof value !== "string" ||
    !DIGEST.test(value) ||
    value === ZERO_DIGEST
  ) {
    throw new TypeError(`${name} must be a non-zero lowercase SHA-256 digest`);
  }
  return value;
}

function revision(value, name) {
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new TypeError(`${name} must be a positive safe integer`);
  }
  return value;
}

function frozen(value) {
  return Object.freeze({
    ...value,
    authorityGranted: false,
    directStoreWrite: false,
    terminalAuthority: false,
  });
}

export class RuntimeClient {
  #transport;
  #session = null;
  #snapshot = null;
  #pending = new Map();
  #completed = new Map();
  #connectionEpoch = 0;
  #connectingEpoch = null;

  constructor({ transport }) {
    record(transport, "transport");
    for (const method of ["connect", "request", "close"]) {
      if (typeof transport[method] !== "function") {
        throw new TypeError(`transport.${method} must be a function`);
      }
    }
    this.#transport = transport;
  }

  async connect(endpointManifest) {
    if (this.#session || this.#connectingEpoch !== null) {
      throw new TypeError("runtime client is already connected or connecting");
    }
    record(endpointManifest, "endpointManifest");
    const endpointId = stableId(endpointManifest.endpointId, "endpointId");
    const protocolVersion = revision(
      endpointManifest.protocolVersion,
      "protocolVersion",
    );
    const manifestDigest = digest(
      endpointManifest.manifestDigest,
      "manifestDigest",
    );
    const epoch = ++this.#connectionEpoch;
    this.#connectingEpoch = epoch;
    let observed;
    try {
      observed = record(
        await this.#transport.connect({
          endpointId,
          protocolVersion,
          manifestDigest,
        }),
        "connection observation",
      );
      if (observed.authenticated !== true) {
        throw new TypeError("runtime connection is not authenticated");
      }
      if (observed.protocolVersion !== protocolVersion) {
        throw new TypeError("runtime protocol version mismatch");
      }
      const session = {
        endpointId,
        protocolVersion,
        manifestDigest,
        sessionId: stableId(observed.sessionId, "sessionId"),
        connectionGeneration: revision(
          observed.connectionGeneration,
          "connectionGeneration",
        ),
      };
      if (epoch !== this.#connectionEpoch) {
        throw new TypeError("runtime connection was closed before adoption");
      }
      this.#session = session;
      this.#snapshot = null;
      return frozen({ kind: "RuntimeSessionV1", ...session });
    } catch (error) {
      if (typeof observed?.sessionId === "string" && STABLE_ID.test(observed.sessionId)) {
        try {
          await this.#transport.close({ sessionId: observed.sessionId });
        } catch {
          // An unadopted session must not restore local connection state.
        }
      }
      throw error;
    } finally {
      if (this.#connectingEpoch === epoch) this.#connectingEpoch = null;
    }
  }

  applySnapshot(snapshot) {
    this.#requireSession();
    record(snapshot, "snapshot");
    const generation = revision(snapshot.generation, "generation");
    const snapshotRevision = revision(snapshot.revision, "revision");
    const snapshotDigest = digest(snapshot.digest, "digest");
    if (snapshot.sessionId !== this.#session.sessionId) {
      throw new TypeError("snapshot session identity mismatch");
    }
    if (snapshot.connectionGeneration !== this.#session.connectionGeneration) {
      throw new TypeError("snapshot connection generation mismatch");
    }
    if (this.#snapshot) {
      if (generation < this.#snapshot.generation) {
        throw new TypeError("snapshot generation regressed");
      }
      if (
        generation === this.#snapshot.generation &&
        snapshotRevision <= this.#snapshot.revision
      ) {
        throw new TypeError("snapshot revision did not advance");
      }
    }
    this.#snapshot = {
      generation,
      revision: snapshotRevision,
      digest: snapshotDigest,
      modules: Object.freeze([...(snapshot.modules ?? [])]),
    };
    return this.readView();
  }

  readView() {
    this.#requireSession();
    if (!this.#snapshot) {
      return frozen({
        kind: "RuntimeViewV1",
        sessionId: this.#session.sessionId,
        stale: true,
        generation: null,
        revision: null,
        digest: null,
        modules: Object.freeze([]),
        pending: this.#pending.size,
      });
    }
    return frozen({
      kind: "RuntimeViewV1",
      sessionId: this.#session.sessionId,
      stale: false,
      ...this.#snapshot,
      pending: this.#pending.size,
    });
  }

  async submitRequest(input) {
    return this.#submit("operation/request", input);
  }

  async requestStop(input) {
    return this.#submit("runtime/stop", input);
  }

  reconcile(observation) {
    this.#requireSession();
    record(observation, "observation");
    const operationId = stableId(observation.operationId, "operationId");
    const pending = this.#pending.get(operationId) ?? this.#completed.get(operationId);
    if (!pending) {
      throw new TypeError("observation does not match a pending operation");
    }
    if (observation.semanticDigest !== pending.semanticDigest) {
      throw new TypeError("observation semantic digest mismatch");
    }
    if (!STATUSES.has(observation.status)) {
      throw new TypeError("operation status is not registered");
    }
    const terminal = ["succeeded", "failed", "cancelled", "rejected"].includes(
      observation.status,
    );
    if (terminal && observation.terminalObserved !== true) {
      throw new TypeError("terminal status requires terminal observation");
    }
    const result = frozen({
      kind: "OperationDispositionV1",
      operationId,
      status: observation.status,
      semanticDigest: pending.semanticDigest,
      terminalObserved: observation.terminalObserved === true,
      outcomeDigest:
        observation.outcomeDigest == null
          ? null
          : digest(observation.outcomeDigest, "outcomeDigest"),
    });
    if (pending.terminal) {
      if (
        !terminal ||
        result.status !== pending.acknowledgement.status ||
        result.outcomeDigest !== pending.acknowledgement.outcomeDigest
      ) {
        throw new TypeError("terminal operation observation changed");
      }
      return pending.acknowledgement;
    }
    pending.acknowledgement = result;
    if (terminal) {
      pending.terminal = true;
      this.#pending.delete(operationId);
      this.#completed.set(operationId, pending);
      if (this.#completed.size > MAX_COMPLETED) {
        this.#completed.delete(this.#completed.keys().next().value);
      }
    }
    return result;
  }

  async close() {
    const session = this.#session;
    ++this.#connectionEpoch;
    this.#session = null;
    this.#snapshot = null;
    if (session) {
      await this.#transport.close({ sessionId: session.sessionId });
    }
  }

  async #submit(method, input) {
    this.#requireSession();
    if (!this.#snapshot) {
      throw new TypeError(
        "mutating request requires a coherent runtime snapshot",
      );
    }
    record(input, "input");
    const operationId = stableId(input.operationId, "operationId");
    const semanticDigest = digest(input.semanticDigest, "semanticDigest");
    const displayedRevision = revision(
      input.displayedRevision,
      "displayedRevision",
    );
    if (displayedRevision !== this.#snapshot.revision) {
      throw new TypeError("displayed revision is stale");
    }
    const session = this.#session;
    const snapshot = this.#snapshot;
    const request = Object.freeze({
      sessionId: session.sessionId,
      connectionGeneration: session.connectionGeneration,
      runtimeGeneration: snapshot.generation,
      displayedRevision,
      operationId,
      semanticDigest,
    });
    const prior = this.#pending.get(operationId) ?? this.#completed.get(operationId);
    if (prior) {
      if (
        prior.method !== method ||
        prior.semanticDigest !== semanticDigest ||
        Object.keys(request).some((key) => prior.request[key] !== request[key])
      ) {
        throw new TypeError(
          "operation identity was reused with changed semantics",
        );
      }
      return prior.terminal ? prior.acknowledgement : prior.promise;
    }
    if (this.#pending.size >= MAX_PENDING) {
      throw new TypeError("pending operation capacity is exhausted");
    }
    const entry = {
      method,
      semanticDigest,
      request,
      acknowledgement: null,
      terminal: false,
      promise: null,
    };
    // Reserve before transport dispatch so concurrent callers share one attempt.
    this.#pending.set(operationId, entry);
    entry.promise = Promise.resolve().then(async () => {
      let dispatched = false;
      try {
        if (entry.terminal) return entry.acknowledgement;
        if (this.#session !== session || this.#snapshot !== snapshot) {
          throw new TypeError("runtime view changed before request dispatch");
        }
        dispatched = true;
        const response = record(
          await this.#transport.request(method, request),
          "request acknowledgement",
        );
        if (entry.terminal) return entry.acknowledgement;
        if (this.#session !== session) {
          throw new TypeError("runtime session changed during request");
        }
        if (response.accepted !== true) {
          throw new TypeError("backend rejected the request");
        }
        if (
          response.operationId !== operationId ||
          response.semanticDigest !== semanticDigest
        ) {
          throw new TypeError("backend acknowledgement identity mismatch");
        }
        if (entry.acknowledgement?.status === "indeterminate") {
          return entry.acknowledgement;
        }
        entry.acknowledgement = frozen({
          kind: "OperationAcknowledgementV1",
          method,
          operationId,
          semanticDigest,
          status: "pending",
          accepted: true,
        });
        return entry.acknowledgement;
      } catch (error) {
        if (entry.terminal) return entry.acknowledgement;
        if (!dispatched) {
          this.#pending.delete(operationId);
          throw error;
        }
        // A missing or invalid response does not prove that no effect occurred.
        entry.acknowledgement = frozen({
          kind: "OperationAcknowledgementV1",
          method,
          operationId,
          semanticDigest,
          status: "indeterminate",
          accepted: null,
        });
        throw error;
      }
    });
    return entry.promise;
  }

  #requireSession() {
    if (!this.#session) {
      throw new TypeError("runtime client is not connected");
    }
  }
}
