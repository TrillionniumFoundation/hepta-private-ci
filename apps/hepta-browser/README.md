# Hepta browser

This root contains the repository-owned `browser.servo` boundary. It now has two deliberately separated layers:

1. authority-free browser presentation/proposal helpers in `src/browser.js`;
2. a stateful effect owner in `src/runtime.js` / `src/runtime-host.js`, with typed actions, final-use authority fencing, durable operation recovery and an optional isolated subprocess driver.

The code in this package does **not** by itself prove that a Servo artifact exists or has passed deployment qualification. `third_party/servo-patches/MANIFEST.json` remains the canonical upstream source pin; a worker executable must additionally be artifact-digest bound before `SubprocessBrowserDriver` will launch it.

## Proposal to effect path

`buildNavigationIntent()` remains authority-free. `src/bridge.js` converts an admitted `BrowserNavigationIntentV1` plus a matching `BrowserSessionV1` / `PageObservationV1` into the exact typed `navigate` payload used at the effect boundary. The payload digest binds the normalized URL, policy digest and expected revision. The bridge never mints authority; an effect grant and final-use authority check remain mandatory.

Typed runtime actions are closed-world and bounded. Current action kinds are `navigate`, `click`, `type`, `credential`, `upload`, `focus`, `scroll`, `wait` and `download`. Credential and upload actions carry only `credentialRef` / `fileRef` plus bounded metadata; raw secret bytes and ambient filesystem paths are rejected as unknown fields.

## Effect correctness

`BrowserProfileHost` serializes profile mutations and reserves an operation identity before dispatch. Final-use authority is expressed as `authority.withVerifiedUse(request, callback)`: durable intent fsync and local worker dispatch execute inside that fence. A concurrent retry therefore cannot race a revocation or dispatch the same operation twice.

After a dispatch may have crossed the worker boundary, exceptions and timeouts become `indeterminate`. They never delete the operation identity and never authorize redispatch. Reconciliation observes the original identity and is intentionally allowed after the original profile/effect deadline has expired; expiry prevents a new effect, not recovery of an old one.

`FileBrowserOperationJournal` is append-only, checksum-bound, size-bounded, fsynced and mode-0600 on Unix. A process restart can use `reconcilePersistedOperation()` without issuing another effect. Terminal operations are bounded in memory while durable tombstones remain available for replay.

## Worker boundary

`src/worker-protocol.js` implements the private protocol: four-byte big-endian length prefix, at most 1 MiB canonical JSON, payload digest, session ID, generation, monotonic sequence and request identity. Unknown/non-canonical frames fail closed.

Start now confirms `hepta.browser.operation-receipt.v1` in both directions before any effect can be sent. The private frame format remains version 1. A host or worker that does not confirm the receipt contract is rejected; an older worker's unbound terminal response is never accepted as a new receipt.

The Servo worker reserves the operation ID and complete canonical request digest before entering a WebView effect. Its receipt binds that original request, the observed document and page generation, and the actual terminal observation. A saved terminal receipt is replayed unchanged. Navigation still requires the exact target, load revision, source document and allowed destination. Same-URL reloads advance the document generation. A timed-out JavaScript evaluation retains its original callback for later reconciliation; a changed document or callback error does not prove that an action which may have executed failed.

Worker receipts are retained by one live worker instance. The durable host journal preserves its own observations, but an unresolved operation whose worker has been lost cannot acquire an invented terminal result after restart.

`SubprocessBrowserDriver` launches only an exact SHA-256-bound worker artifact through a launcher that declares and enforces the required isolation posture. The supplied Linux launcher uses Bubblewrap with `--unshare-all`, no `--share-net`, a cleared environment, hidden ambient home/run/tmp state, a private profile bind, an inherited pipe control channel and parent-death cleanup. This is a concrete Linux isolation path, but it is not evidence that the pinned Servo worker artifact has been built or independently qualified.

A stop acknowledgement or a delivered signal is not a process exit. The driver retains the original Child and profile until it observes that child's exit and closed pipes, then completes profile cleanup. A cancelled wait, signal error or failed cleanup keeps the owner and refuses replacement. Sixty-four process-owner slots are reserved before profile preparation or spawn; unknown children cannot be evicted for new work. This is process cleanup evidence, separate from the terminality of any browser operation. `closeProfile()` still requires all outstanding effects to be reconciled.

## Verification

Run from the repository root:

```sh
node --test apps/hepta-browser/test/*.test.js
```

The focused suite covers canonical URL/proposal parsing, typed actions, proposal-to-effect bridging, duplicate-dispatch exclusion, post-dispatch failures, deadline-expired reconciliation, final-use fencing, durable recovery, journal tamper rejection, bounded retention, private framing, artifact binding and the Linux sandbox command posture.

The worker receipt tests exercise the real framed JavaScript consumer. A separate lifecycle fixture starts a real local Node child, holds it after stop acknowledgement and signal delivery, and checks that cancellation retains its profile until actual exit. It uses a test launcher and does not qualify Bubblewrap or Servo. Rust receipt tests are registered beside the unchanged navigation regressions and require the pinned Servo build; passing the JavaScript suite does not execute those tests or prove browser effects. Use Node 22 for the existing journal-child fixture, whose original `--experimental-default-type=module` argument is no longer supported by Node 24.

For the module completion boundary and remaining Servo artifact gates, see `docs/modules/browser.servo/TECHNICAL.md`, `docs/modules/browser.servo/SERVO_WORKER.md` and `qualification/module-execution-dossiers/detail/browser.servo.md`.
