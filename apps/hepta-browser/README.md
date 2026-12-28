# Hepta browser

This root contains the repository-owned `browser.servo` boundary. It now has two deliberately separated layers:

1. authority-free browser presentation/proposal helpers in `src/browser.js`;
2. a stateful effect owner in `src/runtime.js` / `src/runtime-host.js`, with typed actions, final-use authority fencing, durable operation recovery and an optional isolated subprocess driver.

The code in this package does **not** by itself prove that a Servo artifact exists or has passed deployment qualification. `third_party/servo-patches/MANIFEST.json` remains the canonical upstream source pin; a worker executable must additionally be artifact-digest bound before `SubprocessBrowserDriver` will launch it.

## Proposal to effect path

`buildNavigationIntent()` remains authority-free. `src/bridge.js` converts an admitted `BrowserNavigationIntentV1` plus a matching `BrowserSessionV1` / `PageObservationV1` into the exact typed `navigate` payload used at the effect boundary. The payload digest binds the normalized URL, policy digest and expected revision. The bridge never mints authority; an effect grant and final-use authority check remain mandatory.

Typed runtime actions are closed-world and bounded. Current action kinds are `navigate`, `click`, `type`, `credential`, `upload`, `focus`, `scroll`, `wait` and `download`. Credential and upload actions carry only `credentialRef` / `fileRef` plus bounded metadata; raw secret bytes and ambient filesystem paths are rejected as unknown fields.

These nine kinds describe accepted typed input. The current Servo worker dispatches six kinds; `credential`, `upload` and `download` return an explicit failed `capability_not_connected` result. Keeping their input contract does not claim that those three execution capabilities are connected.

## Observation snapshots

A semantic page observation keeps physical navigation identity separate from observation identity. `pageGeneration` advances on a load; observing the same document does not fabricate another load. A worker-local `observationRevision` advances on every successful semantic observation, including repeated observations of one physical page. Both are positive safe integers on the wire.

The response carries `physicalDocumentDigest`, the original physical document identity, and bounded `semanticObservation` data. The Node host verifies `semanticDigest` from the canonical worker JSON of that data. It also verifies `documentDigest` from canonical worker JSON with the exact fields `schema: "hepta.browser.observation-snapshot.v1"`, `origin`, `pageGeneration`, `physicalDocumentDigest`, `observationRevision` and `semanticDigest`. A physical generation may stay unchanged, but cannot regress; the observation revision must increase, and the same physical generation cannot acquire another physical digest. The semantic JSON is copied, frozen and limited to the smaller of the caller's observation budget and 262,144 bytes.

A new action after a semantic observation must supply `expectedDocumentDigest` equal to that snapshot's `documentDigest`. The navigation bridge carries it from the admitted page. A newer observation invalidates stale new-action input even when physical generation is unchanged. The worker independently revalidates the snapshot and actual document before effect admission; the Node check alone does not establish that the DOM remained unchanged.

Replay and reconciliation keep the original stored request and document. An explicitly supplied expected digest must match that stored digest; an older retained request may omit the added field. Recovery does not use the current observation to invent a new request or authorize redispatch. The existing request-semantics fields and `operation-receipt.v1` remain unchanged; the receipt's observed document digest continues to describe physical document identity. A legacy observation retains its original strictly advancing page-generation contract until semantic mode begins, after which downgrade is rejected.

## Effect correctness

`BrowserProfileHost` serializes profile mutations and reserves an operation identity before dispatch. Final-use authority is expressed as `authority.withVerifiedUse(request, callback)`: durable intent fsync and local worker dispatch execute inside that fence. A concurrent retry therefore cannot race a revocation or dispatch the same operation twice.

After a dispatch may have crossed the worker boundary, exceptions and timeouts become `indeterminate`. They never delete the operation identity and never authorize redispatch. Reconciliation observes the original identity and is intentionally allowed after the original profile/effect deadline has expired; expiry prevents a new effect, not recovery of an old one.

`FileBrowserOperationJournal` is append-only, checksum-bound, size-bounded, fsynced and mode-0600 on Unix. A process restart can use `reconcilePersistedOperation()` without issuing another effect. Terminal operations are bounded in memory while durable tombstones remain available for replay.

An exact existing identity is checked against its original request and document before new-effect admission. Its saved observation can therefore be replayed after the page, grant or deadline changes; changed semantics are still rejected. The actual Agentd service now emits a distinct `operation_replay` frame only from that matched in-memory or durable record. Rust binds its request ID, original operation/profile/principal/generation, request and final-payload digests, authority epoch and original grant witness, then validates that the recorded receipt is still pending or a matching observed terminal. An unmarked direct success still cannot replace the authority challenge for a new effect. This observation does not re-enter, renew or validate a new authority use, and never proves non-entry.

`ReconcileOperation` and `ReconcilePersistedOperation` remain the separate read-only recovery routes. Older peers that do not understand the new replay frame reject it; no mixed-version effect fallback or automatic redispatch is introduced. Their existing reconciliation route remains available. The Node constructor accepts the actual `BrowserProfileHost` instance created by the service entrypoint, while all wire payloads retain the original plain-object checks.

The profile lease also schedules physical worker stop. Expiry fences new effects and requests cleanup of the same worker even while an operation is awaiting a durable write. That operation retains its durable identity, and its late continuation cannot dispatch after fencing. A failed or unconfirmed stop retains the profile and child owner; there is no automatic retry or replacement. Explicit `closeProfile()` remains strict retirement: unresolved operations are retained and reject close before an explicit stop, while the independent lease can still stop expired execution. Stopping a worker does not resolve an unknown browser effect or make it recoverable after worker loss.

## Worker boundary

`src/worker-protocol.js` implements the private protocol: four-byte big-endian length prefix, at most 1 MiB canonical JSON, payload digest, session ID, generation, monotonic sequence and request identity. Unknown/non-canonical frames fail closed.

Start now confirms `hepta.browser.operation-receipt.v1` in both directions before any effect can be sent. The private frame format remains version 1. A host or worker that does not confirm the receipt contract is rejected; an older worker's unbound terminal response is never accepted as a new receipt.

The Servo worker reserves the operation ID and complete canonical request digest before entering a WebView effect. Its receipt binds that original request, the observed document and page generation, and the actual terminal observation. A saved terminal receipt is replayed unchanged. Navigation still requires the exact target, load revision, source document and allowed destination. Same-URL reloads advance the document generation. A timed-out JavaScript evaluation retains its original callback for later reconciliation; a changed document or callback error does not prove that an action which may have executed failed.

Worker receipts are retained by one live worker instance. The durable host journal preserves its own observations, but an unresolved operation whose worker has been lost cannot acquire an invented terminal result after restart.

`SubprocessBrowserDriver` launches only an exact SHA-256-bound worker artifact through a launcher that declares and enforces the required isolation posture. The supplied Linux launcher uses Bubblewrap with `--unshare-all`, no `--share-net`, a cleared environment, hidden ambient home/run/tmp state, a private profile bind, an inherited pipe control channel and parent-death cleanup. This is a concrete Linux isolation path, but it is not evidence that the pinned Servo worker artifact has been built or independently qualified.

A stop acknowledgement or a delivered signal is not a process exit. The driver retains the original Child and profile until it observes that child's exit and closed pipes, then completes profile cleanup. A cancelled wait, signal error or failed cleanup keeps the owner and refuses replacement. Sixty-four process-owner slots are reserved before profile preparation or spawn; unknown children cannot be evicted for new work. This is process cleanup evidence, separate from the terminality of any browser operation. `closeProfile()` still requires all outstanding effects to be reconciled.

The Agentd service entrypoint fences new execution when its input reaches EOF or its channel fails, then observes one cleanup request on the same subprocess owner. It also reaches an owner still preparing a profile before that profile has entered the host's map. Cleanup uses the existing configured driver-call timeout; it does not renew the operation deadline, allocate a replacement, retry a failed stop or turn a stop acknowledgement into exit evidence. A blocked durable write retains its operation record and cannot dispatch after the fence. Explicit profile close keeps its stricter unresolved-operation check.

Service and cleanup failures are preserved separately. If cleanup cannot confirm the original child's exit, matching pipe close and profile removal, the retained owner remains occupied. This Node service boundary does not establish the lifetime of a separately dropped Rust transport or the outcome of an unresolved browser operation.

## Verification

Run from the repository root:

```sh
node --test apps/hepta-browser/test/*.test.js
```

The focused suite covers canonical URL/proposal parsing, typed actions, proposal-to-effect bridging, duplicate-dispatch exclusion, post-dispatch failures, deadline-expired reconciliation, final-use fencing, durable recovery, journal tamper rejection, bounded retention, private framing, artifact binding and the Linux sandbox command posture.

The worker receipt tests exercise the real framed JavaScript consumer. A separate lifecycle fixture starts a real local Node child, holds it after stop acknowledgement and signal delivery, and checks that cancellation retains its profile until actual exit. It uses a test launcher and does not qualify Bubblewrap or Servo. Rust receipt tests are registered beside the unchanged navigation regressions and require the pinned Servo build; passing the JavaScript suite does not execute those tests or prove browser effects. Use Node 22 for the existing journal-child fixture, whose original `--experimental-default-type=module` argument is no longer supported by Node 24.

Service cleanup regressions additionally run the actual channel, service, host and subprocess-driver code with controlled child events. They separate acknowledgement, exit and matching close, retain the original pending journal record, and exercise EOF during preparation and during a durable write. These controlled events do not claim an operating-system failure or a native Servo run.

For the module completion boundary and remaining Servo artifact gates, see `docs/modules/browser.servo/TECHNICAL.md`, `docs/modules/browser.servo/SERVO_WORKER.md` and `qualification/module-execution-dossiers/detail/browser.servo.md`.

## Signed observation of a persisted operation

The existing `reconcile_persisted_operation` route has an explicit
`recoveryMode: "signed_observer_receipt_v2"` option. This is observation
of a dispatch already present in the V1 journal. It requires profile, principal,
generation and operation identities; optional request, semantic and expected
document digests must match that record. Raw typed actions and secret text are
not accepted in this mode. Requests without the option retain the original
full typed replay contract.

The service enables the mode's observer only when
`HEPTA_BROWSER_RECONCILIATION_ROOT` is configured, together with
`HEPTA_BROWSER_RECONCILIATION_OBSERVER_ID`,
`HEPTA_BROWSER_RECONCILIATION_VERIFYING_KEY`,
`HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVER_GENERATION`,
`HEPTA_BROWSER_RECONCILIATION_MIN_OBSERVED_AT_UNIX_MS`, and
`HEPTA_BROWSER_RECONCILIATION_CURRENT_FRONTIER_DIGEST`.
`HEPTA_BROWSER_RECONCILIATION_MAX_FUTURE_SKEW_MS` is optional (60,000 ms).
The verifying key is a raw Ed25519 public key in lowercase hex.
The root and receipt must be private, canonical local paths. Receipt reads
are bounded and compare opened-file and path identities before returning.
Verification uses the fixed
`hepta.browser.persisted-effect-observation.v2` signing domain.

This path neither starts nor dispatches a browser and refuses to replace a
retained live profile. Missing, invalid, stale or timed-out proof leaves the
journal unchanged. A valid observation may terminalize the exact existing
intent, preserving every immutable V1 extension and all durability barriers.
A conflicting terminal result is rejected.

The signed proof remains in its original receipt file. The explicit response
includes its evidence digest and observer metadata; ordinary V1 replay does not
claim to retain that proof. The journal schema, its four mutable observation
fields, incomplete-tail rejection and complete-history policy remain unchanged.
Cross-process journal ownership, generation retirement and compaction are
separate requirements and are not established by signed observation.
