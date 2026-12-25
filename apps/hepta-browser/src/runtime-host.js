import {
  DEFAULT_DRIVER_CALL_TIMEOUT_MS,
  MAX_EFFECT_GRANTS,
  MAX_ORIGINS,
  MAX_OUTSTANDING_OPERATIONS,
  MAX_RETAINED_TERMINAL_OPERATIONS,
  admitNewOperation,
  canonicalDigest,
  canonicalOrigin,
  digest,
  freezeResult,
  futureDeadline,
  indeterminateReceipt,
  parseEffectGrant,
  positiveInteger,
  reconciliationRequestDigest,
  requireRecord,
  stableId,
} from "./runtime-contract.js";
import { callWithDeadline, exclusive } from "./runtime-boundary.js";
import { normalizePageObservation } from "./semantic-observation.js";
import { FilePersistedEffectReconciler } from "./persisted-reconciler.js";

const SIGNED_PERSISTED_RECOVERY = "signed_observer_receipt_v2";

export class BrowserProfileHost {
  #driver;
  #authority;
  #journal;
  #persistedReconciler;
  #clock;
  #setTimer;
  #clearTimer;
  #driverCallTimeoutMs;
  #profiles = new Map();
  #openingProfiles = new Set();
  #locks = new Map();
  #executionFenced = false;

  constructor({
    driver,
    authority,
    journal,
    persistedReconciler = null,
    clock = () => Date.now(),
    setTimer = (callback, delayMs) => {
      const handle = setTimeout(callback, delayMs);
      handle.unref?.();
      return handle;
    },
    clearTimer = (handle) => clearTimeout(handle),
    driverCallTimeoutMs = DEFAULT_DRIVER_CALL_TIMEOUT_MS,
  }) {
    requireRecord(driver, "driver");
    for (const method of [
      "start",
      "observe",
      "dispatch",
      "reconcile",
      "stop",
    ]) {
      if (typeof driver[method] !== "function") {
        throw new TypeError(`driver.${method} must be a function`);
      }
    }
    requireRecord(authority, "authority");
    if (typeof authority.withVerifiedUse !== "function") {
      throw new TypeError("authority.withVerifiedUse must be a function");
    }
    requireRecord(journal, "journal");
    for (const method of [
      "recordDispatch",
      "recordObservation",
      "getOperation",
      "listOperations",
    ]) {
      if (typeof journal[method] !== "function") {
        throw new TypeError(`journal.${method} must be a function`);
      }
    }
    if (persistedReconciler !== null &&
        !(persistedReconciler instanceof FilePersistedEffectReconciler)) {
      throw new TypeError("persistedReconciler must be a configured file observer");
    }
    if (typeof clock !== "function")
      throw new TypeError("clock must be a function");
    if (typeof setTimer !== "function" || typeof clearTimer !== "function") {
      throw new TypeError(
        "profile lease scheduler must provide setTimer and clearTimer",
      );
    }
    positiveInteger(driverCallTimeoutMs, "driverCallTimeoutMs");
    this.#driver = driver;
    this.#authority = authority;
    this.#journal = journal;
    this.#persistedReconciler = persistedReconciler;
    this.#clock = clock;
    this.#setTimer = setTimer;
    this.#clearTimer = clearTimer;
    this.#driverCallTimeoutMs = driverCallTimeoutMs;
  }

  fenceExecution() {
    this.#executionFenced = true;
    for (const state of this.#profiles.values()) {
      state.fenced = true;
      state.stopReason ??= "service_shutdown";
      if (state.leaseTimer !== null) {
        this.#clearTimer(state.leaseTimer);
        state.leaseTimer = null;
      }
    }
  }

  async openProfile(input) {
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      if (this.#executionFenced)
        throw new TypeError("Browser service execution is fenced");
      if (
        this.#profiles.has(profileId) ||
        this.#openingProfiles.has(profileId)
      ) {
        throw new TypeError("profile is already open or opening");
      }
      this.#openingProfiles.add(profileId);
      try {
        const principalId = stableId(input.principalId, "principalId");
        const manifestDigest = digest(input.manifestDigest, "manifestDigest");
        const grantDigest = digest(input.grantDigest, "grantDigest");
        const generation = positiveInteger(input.generation, "generation");
        const expiresAtMs = futureDeadline(
          input.expiresAtMs,
          this.#clock(),
          "expiresAtMs",
        );
        if (
          !Array.isArray(input.allowedOrigins) ||
          input.allowedOrigins.length > MAX_ORIGINS
        ) {
          throw new TypeError("allowedOrigins is not a bounded array");
        }
        const allowedOrigins = new Set(
          input.allowedOrigins.map(canonicalOrigin),
        );
        if (allowedOrigins.size !== input.allowedOrigins.length) {
          throw new TypeError("allowedOrigins contains duplicates");
        }
        if (
          !Array.isArray(input.effectGrants) ||
          input.effectGrants.length > MAX_EFFECT_GRANTS
        ) {
          throw new TypeError("effectGrants must be a bounded array");
        }
        const effectGrants = new Map();
        for (const rawGrant of input.effectGrants) {
          const grant = parseEffectGrant(
            rawGrant,
            this.#clock(),
            allowedOrigins,
          );
          if (effectGrants.has(grant.grantDigest)) {
            throw new TypeError("effectGrants contains duplicate grantDigest");
          }
          effectGrants.set(grant.grantDigest, grant);
        }
        const observed = requireRecord(
          await this.#callDriver(
            "start",
            {
              profileId,
              principalId,
              manifestDigest,
              grantDigest,
              generation,
              allowedOrigins: [...allowedOrigins],
            },
            expiresAtMs,
          ),
          "driver start observation",
        );
        if (observed.started !== true)
          throw new TypeError("driver did not observe profile start");
        const processId = stableId(observed.processId, "processId");
        const state = {
          profileId,
          principalId,
          manifestDigest,
          grantDigest,
          generation,
          expiresAtMs,
          processId,
          pageGeneration: 0,
          documentDigest: null,
          observationRevision: 0,
          physicalDocumentDigest: null,
          allowedOrigins,
          effectGrants,
          operations: new Map(),
          fenced: false,
          stopped: false,
          stopReason: null,
          stopError: null,
          stopPromise: null,
          leaseTimer: null,
        };
        this.#profiles.set(profileId, state);
        if (this.#executionFenced) {
          state.fenced = true;
          state.stopReason = "service_shutdown";
          throw new TypeError(
            "Browser service execution was fenced during start",
          );
        }
        this.#scheduleLease(state);
        return freezeResult({
          kind: "BrowserSessionV1",
          profileId,
          principalId,
          processId,
          generation,
          manifestDigest,
          grantDigest,
          expiresAtMs,
          effectGrantCount: effectGrants.size,
        });
      } finally {
        this.#openingProfiles.delete(profileId);
      }
    });
  }

  async admitEffectGrant(input) {
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      const state = this.#profile(input, true);
      const grant = parseEffectGrant(
        input.effectGrant,
        this.#clock(),
        state.allowedOrigins,
      );
      const prior = state.effectGrants.get(grant.grantDigest);
      if (prior && canonicalDigest(prior) !== canonicalDigest(grant)) {
        throw new TypeError(
          "effect grant identity was reused with changed semantics",
        );
      }
      if (!prior && state.effectGrants.size >= MAX_EFFECT_GRANTS) {
        throw new TypeError("profile effect grant capacity is exhausted");
      }
      state.effectGrants.set(grant.grantDigest, grant);
      return freezeResult({
        kind: "BrowserEffectGrantAdmittedV1",
        profileId: state.profileId,
        generation: state.generation,
        effectGrantDigest: grant.grantDigest,
        effectGrantCount: state.effectGrants.size,
      });
    });
  }

  async observePage(input) {
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      const state = this.#profile(input, true);
      const observationBudget = positiveInteger(
        input.observationBudget,
        "observationBudget",
      );
      if (observationBudget > 1_000_000) {
        throw new TypeError("observationBudget exceeds profile limit");
      }
      const observed = requireRecord(
        await this.#callDriver(
          "observe",
          {
            profileId: state.profileId,
            processId: state.processId,
            generation: state.generation,
            observationBudget,
          },
          state.expiresAtMs,
        ),
        "driver page observation",
      );
      const snapshot = normalizePageObservation(observed, state, observationBudget);
      const { pageGeneration, documentDigest, origin } = snapshot;
      const semanticFields = snapshot.observationRevision === undefined
        ? {}
        : {
            physicalDocumentDigest: snapshot.physicalDocumentDigest,
            observationRevision: snapshot.observationRevision,
            semanticDigest: snapshot.semanticDigest,
            semanticObservation: snapshot.semanticObservation,
          };
      const originAllowed = state.allowedOrigins.has(origin);
      state.pageGeneration = pageGeneration;
      state.documentDigest = originAllowed ? documentDigest : null;
      if (snapshot.observationRevision !== undefined) {
        state.observationRevision = snapshot.observationRevision;
        state.physicalDocumentDigest = snapshot.physicalDocumentDigest;
      }
      return freezeResult({
        kind: "PageObservationV1",
        profileId: state.profileId,
        processId: state.processId,
        profileGeneration: state.generation,
        pageGeneration,
        documentDigest,
        ...semanticFields,
        origin,
        originAllowed,
        quarantined: !originAllowed,
        terminalObserved: true,
      });
    });
  }

  async navigateOrAct(input, { onRetainedObservation } = {}) {
    if (
      onRetainedObservation !== undefined &&
      typeof onRetainedObservation !== "function"
    ) {
      throw new TypeError("retained-operation observer must be a function");
    }
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      const state = this.#profile(input, false);
      const operationId = stableId(input.operationId, "operationId");
      let prior = state.operations.get(operationId);
      if (!prior) {
        const durable = await this.#journal.getOperation(
          state.profileId,
          state.generation,
          operationId,
        );
        if (durable) {
          prior = this.#entryFromDurable(
            durable,
            this.#requestSemanticsFromDurableInput(state, input, durable),
          );
        }
      }
      if (prior) {
        if (
          prior.requestDigest !==
          reconciliationRequestDigest(state, input, prior.semantics)
        ) {
          throw new TypeError(
            "operation identity was reused with changed semantics",
          );
        }
        if (
          !state.operations.has(operationId) &&
          !prior.receipt.terminalObserved
        ) {
          state.operations.set(operationId, prior);
        }
        // Only this existing, fully matched entry can produce replay evidence.
        // It is observation of the original dispatch, not a new authority use.
        onRetainedObservation?.(
          Object.freeze({
            kind: "BrowserStoredOperationV1",
            profileId: state.profileId,
            principalId: state.principalId,
            profileGeneration: state.generation,
            operationId,
            requestDigest: prior.requestDigest,
            finalPayloadDigest: prior.semantics.finalPayloadDigest,
            semanticDigest: prior.semanticDigest,
            authorityEpoch: prior.semantics.authorityEpoch,
            verifiedUseTokenWitnessDigest:
              prior.semantics.verifiedUseTokenWitnessDigest,
            receipt: prior.receipt,
          }),
        );
        return prior.receipt;
      }
      this.#assertNewEffectAllowed(state);
      const { requestSemantics, requestDigest } = admitNewOperation(
        state,
        input,
        this.#clock(),
      );
      if (this.#activeOperationCount(state) >= MAX_OUTSTANDING_OPERATIONS) {
        throw new TypeError("profile operation capacity is exhausted");
      }

      let entry = null;
      try {
        const observed = requireRecord(
          await this.#withVerifiedUse(
            Object.freeze({ ...requestSemantics, requestDigest }),
            requestSemantics.deadlineMs,
            async (verified) => {
              this.#assertNewEffectAllowed(state);
              futureDeadline(requestSemantics.deadlineMs, this.#clock());
              requireRecord(verified, "verified-use witness");
              if (verified.authorized !== true) {
                throw new TypeError("final-use authority was denied");
              }
              const witnessDigest = digest(
                verified.witnessDigest,
                "verifiedUseTokenWitnessDigest",
              );
              if (
                digest(verified.requestDigest, "verified requestDigest") !==
                requestDigest
              ) {
                throw new TypeError(
                  "final-use authority did not bind the admitted request",
                );
              }
              if (
                positiveInteger(
                  verified.authorityEpoch,
                  "verified authorityEpoch",
                ) !== requestSemantics.authorityEpoch
              ) {
                throw new TypeError(
                  "final-use authority epoch changed before dispatch",
                );
              }
              const semantics = Object.freeze({
                ...requestSemantics,
                verifiedUseTokenWitnessDigest: witnessDigest,
              });
              const semanticDigest = canonicalDigest(semantics);
              entry = {
                requestDigest,
                semanticDigest,
                semantics,
                phase: "dispatching",
                receipt: indeterminateReceipt(
                  state.profileId,
                  operationId,
                  semanticDigest,
                  "dispatching",
                ),
              };
              // This fsync and the local worker dispatch execute inside the
              // final-use fence. A successful revocation update therefore
              // cannot slip between final validation and effect dispatch.
              await this.#journal.recordDispatch(
                this.#durableRecord(state, entry),
              );
              state.operations.set(operationId, entry);
              // Lease expiry may stop the worker while the durable write is
              // pending. Preserve that intent, but never dispatch its late
              // continuation into a fenced or expired profile.
              this.#assertNewEffectAllowed(state);
              futureDeadline(requestSemantics.deadlineMs, this.#clock());
              return this.#callDriver(
                "dispatch",
                semantics,
                requestSemantics.deadlineMs,
              );
            },
          ),
          "driver dispatch observation",
        );
        entry.receipt = this.#effectReceipt(
          state.profileId,
          operationId,
          entry.semanticDigest,
          observed,
        );
        entry.phase = entry.receipt.terminalObserved
          ? "terminal"
          : "indeterminate";
      } catch (error) {
        if (!entry) throw error;
        entry.phase = "indeterminate";
        entry.receipt = indeterminateReceipt(
          state.profileId,
          operationId,
          entry.semanticDigest,
          error?.name === "BrowserDriverTimeoutError"
            ? "driver_timeout"
            : "driver_error_after_dispatch_boundary",
        );
      }
      await this.#persistReceipt(state, entry);
      this.#pruneTerminalOperations(state);
      return entry.receipt;
    });
  }

  async reconcileOperation(input) {
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      const state = this.#profile(input, false);
      const operationId = stableId(input.operationId, "operationId");
      let prior = state.operations.get(operationId);
      if (!prior) {
        const durable = await this.#journal.getOperation(
          state.profileId,
          state.generation,
          operationId,
        );
        if (!durable) {
          throw new TypeError(
            "operation has not crossed the browser effect boundary",
          );
        }
        prior = this.#entryFromDurable(
          durable,
          this.#requestSemanticsFromDurableInput(state, input, durable),
        );
        if (!prior.receipt.terminalObserved)
          state.operations.set(operationId, prior);
      }
      if (
        prior.requestDigest !==
        reconciliationRequestDigest(state, input, prior.semantics)
      ) {
        throw new TypeError(
          "operation reconciliation changed immutable semantics",
        );
      }
      if (prior.receipt.terminalObserved) return prior.receipt;
      try {
        const observed = requireRecord(
          await this.#callDriver(
            "reconcile",
            prior.semantics,
            this.#clock() + this.#driverCallTimeoutMs,
          ),
          "driver reconciliation observation",
        );
        prior.receipt = this.#effectReceipt(
          state.profileId,
          operationId,
          prior.semanticDigest,
          observed,
        );
        prior.phase = prior.receipt.terminalObserved
          ? "terminal"
          : "indeterminate";
      } catch (error) {
        prior.phase = "indeterminate";
        prior.receipt = indeterminateReceipt(
          state.profileId,
          operationId,
          prior.semanticDigest,
          error?.name === "BrowserDriverTimeoutError"
            ? "reconcile_timeout"
            : "reconcile_error",
        );
      }
      await this.#persistReceipt(state, prior);
      this.#pruneTerminalOperations(state);
      return prior.receipt;
    });
  }

  async reconcilePersistedOperation(input) {
    requireRecord(input, "input");
    if (input.recoveryMode !== undefined) {
      if (input.recoveryMode !== SIGNED_PERSISTED_RECOVERY) {
        throw new TypeError("persisted recovery mode is not registered");
      }
      return this.#reconcileSignedPersistedOperation(input);
    }
    const profileId = stableId(input.profileId, "profileId");
    const generation = positiveInteger(input.generation, "generation");
    const operationId = stableId(input.operationId, "operationId");
    return exclusive(this.#locks, `${profileId}:${generation}`, async () => {
      const durable = await this.#journal.getOperation(
        profileId,
        generation,
        operationId,
      );
      if (!durable) throw new TypeError("persisted operation does not exist");
      if (input.principalId !== durable.principalId) {
        throw new TypeError("principal does not own persisted operation");
      }
      const pseudoState = {
        profileId: durable.profileId,
        principalId: durable.principalId,
        processId: durable.processId,
        generation: durable.generation,
        grantDigest: durable.profileGrantDigest,
      };
      const semantics = this.#requestSemanticsFromDurableInput(
        pseudoState,
        input,
        durable,
      );
      const requestDigest = canonicalDigest(semantics);
      if (requestDigest !== durable.requestDigest) {
        throw new TypeError(
          "persisted reconciliation changed immutable semantics",
        );
      }
      if (durable.terminalObserved === true)
        return this.#receiptFromDurable(durable);
      const effectSemantics = Object.freeze({
        ...semantics,
        verifiedUseTokenWitnessDigest: durable.verifiedUseTokenWitnessDigest,
      });
      if (canonicalDigest(effectSemantics) !== durable.semanticDigest) {
        throw new TypeError("persisted semantic digest mismatch");
      }
      let receipt;
      try {
        const observed = requireRecord(
          await this.#callDriver(
            "reconcile",
            effectSemantics,
            this.#clock() + this.#driverCallTimeoutMs,
          ),
          "driver reconciliation observation",
        );
        receipt = this.#effectReceipt(
          profileId,
          operationId,
          durable.semanticDigest,
          observed,
        );
      } catch (error) {
        receipt = indeterminateReceipt(
          profileId,
          operationId,
          durable.semanticDigest,
          error?.name === "BrowserDriverTimeoutError"
            ? "reconcile_timeout"
            : "reconcile_error",
        );
      }
      // Retain every immutable extension while keeping receipt metadata out
      // of new lines. Standard fields come from the canonical constructor.
      const durableOperation = Object.fromEntries(
        Object.entries(durable).filter(
          ([name]) =>
            ![
              "kind",
              "networkAuthority",
              "filesystemAuthority",
              "credentialExportAuthority",
            ].includes(name),
        ),
      );
      await this.#journal.recordObservation({
        ...durableOperation,
        ...this.#durableRecord(pseudoState, {
          semantics: effectSemantics,
          requestDigest: durable.requestDigest,
          semanticDigest: durable.semanticDigest,
          receipt,
        }),
      });
      return receipt;
    });
  }

  async #reconcileSignedPersistedOperation(input) {
    const allowed = new Set([
      "recoveryMode", "profileId", "principalId", "generation", "operationId",
      "requestDigest", "semanticDigest", "expectedDocumentDigest",
    ]);
    if (Object.keys(input).some((name) => !allowed.has(name))) {
      throw new TypeError("signed persisted recovery contains unknown fields");
    }
    const recovery = {
      profileId: stableId(input.profileId, "profileId"),
      principalId: stableId(input.principalId, "principalId"),
      generation: positiveInteger(input.generation, "generation"),
      operationId: stableId(input.operationId, "operationId"),
    };
    for (const name of ["requestDigest", "semanticDigest", "expectedDocumentDigest"]) {
      if (input[name] !== undefined) recovery[name] = digest(input[name], name);
    }
    Object.freeze(recovery);
    return exclusive(this.#locks, recovery.profileId, async () => {
      // This is an explicit post-host-loss observation path. A retained live
      // profile must continue through its original owner and reply route.
      if (this.#profiles.has(recovery.profileId) ||
          this.#openingProfiles.has(recovery.profileId)) {
        throw new TypeError("signed persisted recovery cannot replace a retained profile");
      }
      const durable = await this.#journal.getOperation(
        recovery.profileId, recovery.generation, recovery.operationId,
      );
      if (!durable) throw new TypeError("persisted operation does not exist");
      if (durable.profileId !== recovery.profileId ||
          durable.generation !== recovery.generation ||
          durable.operationId !== recovery.operationId ||
          durable.principalId !== recovery.principalId) {
        throw new TypeError("principal or operation does not match persisted identity");
      }
      const identity = Object.freeze({
        profileId: recovery.profileId,
        profileGeneration: recovery.generation,
        operationId: recovery.operationId,
        requestDigest: digest(durable.requestDigest, "durable requestDigest"),
        semanticDigest: digest(durable.semanticDigest, "durable semanticDigest"),
        finalPayloadDigest: digest(durable.finalPayloadDigest, "durable finalPayloadDigest"),
      });
      for (const [name, value] of [
        ["requestDigest", identity.requestDigest],
        ["semanticDigest", identity.semanticDigest],
        ["expectedDocumentDigest", durable.documentDigest],
      ]) {
        if (recovery[name] !== undefined && recovery[name] !== value) {
          throw new TypeError("signed persisted recovery changed immutable identity");
        }
      }
      const unavailable = (reason) => indeterminateReceipt(
        recovery.profileId, recovery.operationId, identity.semanticDigest, reason,
      );
      if (this.#persistedReconciler === null) {
        return unavailable("authenticated_persisted_receipt_unavailable");
      }
      let observed;
      try {
        observed = await callWithDeadline({
          call: (value, context) =>
            FilePersistedEffectReconciler.prototype.observe.call(
              this.#persistedReconciler, value, context,
            ),
          payload: identity,
          now: this.#clock,
          deadlineMs: this.#clock() + this.#driverCallTimeoutMs,
          timeoutCapMs: this.#driverCallTimeoutMs,
          abortable: true,
          timeoutName: "persisted observer",
        });
      } catch (error) {
        // Invalid or unavailable external proof never rewrites durable state.
        return unavailable(
          (error?.name === "BrowserDriverTimeoutError" ||
           error?.name === "BrowserAuthorityTimeoutError")
            ? "persisted_reconcile_timeout"
            : "persisted_reconcile_error",
        );
      }
      if (observed.terminalObserved !== true) {
        return unavailable("authenticated_persisted_receipt_unavailable");
      }
      if (observed.operationId !== identity.operationId ||
          observed.requestDigest !== identity.requestDigest ||
          observed.semanticDigest !== identity.semanticDigest) {
        throw new TypeError("signed observer returned a different operation");
      }
      if (durable.terminalObserved === true &&
          (durable.status !== observed.status ||
           durable.outcomeDigest !== observed.outcomeDigest)) {
        throw new TypeError("signed observer conflicts with the retained terminal result");
      }
      const receipt = this.#effectReceipt(
        recovery.profileId, recovery.operationId, identity.semanticDigest, observed,
      );
      // Preserve all V1 immutable extensions. The signed proof stays in its
      // original receipt file; it is not a new mutable journal field.
      const record = Object.fromEntries(
        Object.entries(durable).filter(([name]) => ![
          "kind", "networkAuthority", "filesystemAuthority", "credentialExportAuthority",
        ].includes(name)),
      );
      if (durable.terminalObserved !== true) {
        record.status = receipt.status;
        record.outcomeDigest = receipt.outcomeDigest;
        record.terminalObserved = receipt.terminalObserved;
        record.observationReason = receipt.observationReason;
      }
      // For an existing terminal this is an exact idempotent observation.
      // The journal rechecks the complete identity and terminal monotonicity.
      await this.#journal.recordObservation(record);
      return freezeResult({
        ...this.#receiptFromDurable(record),
        recoveryMode: SIGNED_PERSISTED_RECOVERY,
        terminalEvidenceDigest: observed.evidenceDigest,
        observerId: observed.observerId,
        observerGeneration: observed.observerGeneration,
        observedAtUnixMs: observed.observedAtUnixMs,
        frontierDigest: observed.frontierDigest,
      });
    });
  }

  async closeProfile(input) {
    requireRecord(input, "input");
    const profileId = stableId(input.profileId, "profileId");
    return exclusive(this.#locks, profileId, async () => {
      const state = this.#profile(input, false);
      const durable = await this.#journal.listOperations(
        state.profileId,
        state.generation,
      );
      if (
        durable.some((entry) => entry.terminalObserved !== true) ||
        [...state.operations.values()].some(
          (entry) => !entry.receipt.terminalObserved,
        )
      ) {
        throw new TypeError(
          "profile has indeterminate browser effects requiring reconciliation",
        );
      }
      await this.#stopState(state, "explicit_close");
      this.#profiles.delete(state.profileId);
      return freezeResult({
        kind: "BrowserProfileClosedV1",
        profileId: state.profileId,
        processId: state.processId,
        generation: state.generation,
        terminalObserved: true,
        executionStopped: true,
        retired: true,
        unresolvedOperationCount: 0,
        stopReason: state.stopReason,
      });
    });
  }

  #profile(input, requireLiveGrant) {
    const profileId = stableId(input.profileId, "profileId");
    const state = this.#profiles.get(profileId);
    if (!state) throw new TypeError("profile is not open");
    if (input.principalId !== state.principalId) {
      throw new TypeError("principal does not own the profile");
    }
    if (input.generation !== state.generation) {
      throw new TypeError("profile generation mismatch");
    }
    if (requireLiveGrant) this.#assertNewEffectAllowed(state);
    return state;
  }

  #assertNewEffectAllowed(state) {
    if (
      this.#executionFenced ||
      this.#clock() >= state.expiresAtMs ||
      state.fenced ||
      state.stopped
    ) {
      throw new TypeError("profile grant has expired or execution is fenced");
    }
  }

  #scheduleLease(state) {
    if (state.leaseTimer !== null || state.fenced || state.stopped) return;
    const remaining = Math.max(0, state.expiresAtMs - this.#clock());
    const delayMs = Math.min(remaining, 2_147_483_647);
    state.leaseTimer = this.#setTimer(() => {
      state.leaseTimer = null;
      if (this.#profiles.get(state.profileId) !== state || state.stopped)
        return;
      if (this.#clock() < state.expiresAtMs) {
        this.#scheduleLease(state);
        return;
      }
      // Stop is owner cleanup, not a new effect. Do not queue it behind a
      // blocked journal/authority await. Only fencing/stop state changes here;
      // all operation identities stay in their existing serialization domain.
      void this.#stopState(state, "profile_expired").catch(() => {});
    }, delayMs);
  }

  async #stopState(state, reason) {
    state.fenced = true;
    state.stopReason ??= reason;
    if (state.leaseTimer !== null) {
      this.#clearTimer(state.leaseTimer);
      state.leaseTimer = null;
    }
    if (state.stopped) return;
    if (state.stopPromise !== null) return state.stopPromise;
    const stopping = this.#callDriver(
      "stop",
      {
        profileId: state.profileId,
        processId: state.processId,
        generation: state.generation,
      },
      this.#clock() + this.#driverCallTimeoutMs,
    ).then((value) => {
      const observed = requireRecord(value, "driver stop observation");
      if (observed.stopped !== true)
        throw new TypeError("driver did not observe profile stop");
      state.stopped = true;
      state.stopError = null;
    });
    state.stopPromise = stopping;
    try {
      await stopping;
    } catch (error) {
      // Unknown exit retains the profile and the driver's exact child owner.
      // A later explicit close may observe that owner again; no timer retries.
      state.stopError = String(error?.message ?? error).slice(0, 512);
      throw error;
    } finally {
      if (state.stopPromise === stopping) state.stopPromise = null;
    }
  }

  #activeOperationCount(state) {
    let count = 0;
    for (const entry of state.operations.values()) {
      if (!entry.receipt.terminalObserved) count += 1;
    }
    return count;
  }

  #pruneTerminalOperations(state) {
    const terminal = [...state.operations.entries()].filter(
      ([, entry]) => entry.receipt.terminalObserved,
    );
    while (terminal.length > MAX_RETAINED_TERMINAL_OPERATIONS) {
      const [operationId] = terminal.shift();
      state.operations.delete(operationId);
    }
  }

  #effectReceipt(profileId, operationId, semanticDigest, observed) {
    if (observed.terminalObserved !== true) {
      return indeterminateReceipt(
        profileId,
        operationId,
        semanticDigest,
        "terminal_not_observed",
      );
    }
    if (observed.status !== "succeeded" && observed.status !== "failed") {
      throw new TypeError("terminal browser status is not registered");
    }
    return freezeResult({
      kind: "BrowserEffectObservationV1",
      profileId,
      operationId,
      semanticDigest,
      status: observed.status,
      outcomeDigest: digest(observed.outcomeDigest, "outcomeDigest"),
      terminalObserved: true,
      observationReason: "terminal_observed",
    });
  }

  #durableRecord(state, entry) {
    const semantics = entry.semantics;
    return Object.freeze({
      profileId: state.profileId,
      principalId: state.principalId,
      generation: state.generation,
      operationId: semantics.operationId,
      requestDigest: entry.requestDigest,
      semanticDigest: entry.semanticDigest,
      processId: semantics.processId,
      pageGeneration: semantics.pageGeneration,
      documentDigest: semantics.documentDigest,
      action: semantics.action,
      destinationOrigin: semantics.destinationOrigin,
      finalPayloadDigest: semantics.finalPayloadDigest,
      profileGrantDigest: semantics.profileGrantDigest,
      effectGrantDigest: semantics.effectGrantDigest,
      authorityEpoch: semantics.authorityEpoch,
      deadlineMs: semantics.deadlineMs,
      verifiedUseTokenWitnessDigest: semantics.verifiedUseTokenWitnessDigest,
      status: entry.receipt.status,
      outcomeDigest: entry.receipt.outcomeDigest,
      terminalObserved: entry.receipt.terminalObserved,
      observationReason: entry.receipt.observationReason,
    });
  }

  async #persistReceipt(state, entry) {
    try {
      await this.#journal.recordObservation(this.#durableRecord(state, entry));
    } catch {
      entry.phase = "indeterminate";
      entry.receipt = indeterminateReceipt(
        state.profileId,
        entry.semantics.operationId,
        entry.semanticDigest,
        "journal_observation_write_failed",
      );
    }
  }

  #entryFromDurable(durable, requestSemantics) {
    const semantics = Object.freeze({
      ...requestSemantics,
      verifiedUseTokenWitnessDigest: durable.verifiedUseTokenWitnessDigest,
    });
    if (canonicalDigest(semantics) !== durable.semanticDigest) {
      throw new TypeError("durable operation semantic digest mismatch");
    }
    return {
      requestDigest: durable.requestDigest,
      semanticDigest: durable.semanticDigest,
      semantics,
      phase: durable.terminalObserved ? "terminal" : "indeterminate",
      receipt: this.#receiptFromDurable(durable),
    };
  }

  #receiptFromDurable(durable) {
    return freezeResult({
      kind: "BrowserEffectObservationV1",
      profileId: durable.profileId,
      operationId: durable.operationId,
      semanticDigest: durable.semanticDigest,
      status: durable.status,
      outcomeDigest: durable.outcomeDigest ?? null,
      terminalObserved: durable.terminalObserved === true,
      observationReason: durable.observationReason ?? "durable_observation",
    });
  }

  #requestSemanticsFromDurableInput(state, input, durable) {
    const typedState = {
      ...state,
      pageGeneration: durable.pageGeneration,
      documentDigest: durable.documentDigest,
      // Recovery validates the retained identity, not a new observation admission.
      observationRevision: 0,
      allowedOrigins: new Set([durable.destinationOrigin]),
      effectGrants: new Map([
        [
          durable.effectGrantDigest,
          {
            grantDigest: durable.effectGrantDigest,
            action: durable.action,
            destinationOrigin: durable.destinationOrigin,
            finalPayloadDigest: durable.finalPayloadDigest,
            authorityEpoch: durable.authorityEpoch,
            expiresAtMs: Number.MAX_SAFE_INTEGER,
          },
        ],
      ]),
    };
    const normalizedInput = { ...input, deadlineMs: Number.MAX_SAFE_INTEGER };
    const admitted = admitNewOperation(typedState, normalizedInput, 1);
    return Object.freeze({
      ...admitted.requestSemantics,
      deadlineMs: durable.deadlineMs,
    });
  }

  async #withVerifiedUse(request, deadlineMs, consumer) {
    let enter;
    const entered = new Promise((resolve) => {
      enter = resolve;
    });
    let finishConsumer;
    const consumerFinished = new Promise((resolve) => {
      finishConsumer = resolve;
    });
    let enteredOnce = false;

    const authorityCall = Promise.resolve().then(() =>
      this.#authority.withVerifiedUse(request, async (verified) => {
        if (enteredOnce) {
          throw new TypeError(
            "final-use authority invoked the consumer more than once",
          );
        }
        enteredOnce = true;
        enter();
        try {
          return await consumer(verified);
        } finally {
          finishConsumer();
        }
      }),
    );
    // Phase one bounds only authority verification and entry. Once the
    // verified-use consumer has started, its driver operation owns its own
    // deadline; racing a second authority timer here can misclassify a driver
    // timeout as an authority failure.
    const first = await callWithDeadline({
      call: () =>
        Promise.race([
          authorityCall.then((value) => ({ kind: "completed", value })),
          entered.then(() => ({ kind: "entered" })),
        ]),
      payload: null,
      now: this.#clock,
      deadlineMs,
      timeoutCapMs: this.#driverCallTimeoutMs,
      abortable: false,
      timeoutName: "browser authority",
    });
    if (first.kind === "completed") return first.value;

    await consumerFinished;
    // After the local consumer settles, bound only the authority-side
    // completion/dispatch-boundary acknowledgement. An already-settled
    // consumer error (including BrowserDriverTimeoutError) wins immediately.
    return callWithDeadline({
      call: () => authorityCall,
      payload: null,
      now: this.#clock,
      deadlineMs,
      timeoutCapMs: this.#driverCallTimeoutMs,
      abortable: false,
      timeoutName: "browser authority",
    });
  }

  #callDriver(method, payload, deadlineMs) {
    return callWithDeadline({
      call: (value, context) => this.#driver[method](value, context),
      payload,
      now: this.#clock,
      deadlineMs,
      timeoutCapMs: this.#driverCallTimeoutMs,
      abortable: true,
      timeoutName: "browser driver",
    });
  }
}
