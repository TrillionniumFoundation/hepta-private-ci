# macOS lifecycle and notification CI repair

## Status and exact inputs

This is a candidate repair for three failures observed in [job 141369772128](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46270194152/job/141369772128), run 46270194152, at source commit `a69e828aaa4cd12ed942e380ed63ddc7496ff31d` (PR #7393). The five edited files have the same original blobs on main `4e7e4be101d6ef01421cb78c07312d1bc42262d5`. The patch is based directly on that main commit.

The original results remain failures: memory extension 99 passed / 1 failed; Guardian 63 passed / 1 failed; queue 37 passed / 1 failed. No repaired native integration run has completed locally. Exact candidate CI is the acceptance gate.

## Changes

### Queue settlement

The FIFO integration test waited for the three Core `TurnComplete` events, then immediately asserted that the persistent queue was empty. Core emits the terminal event before its idle lifecycle callback; the callback dispatches separately owned work that finalizes the SQLite row. Model completion therefore does not prove queue settlement.

Five added lines wait for the persistent queue to empty inside the original single ten-second timeout. The interval is the same twenty milliseconds already used by another settlement test in this file. SQLite errors still propagate, and the original FIFO and final empty assertions are unchanged. A queue that fails to settle still fails within the original deadline.

### WebSocket notification

`WebSocketTestServer::wait_for_request` previously checked the request log and only then created its `Notify::notified` future. A producer committing and calling `notify_waiters` between those statements leaves the waiter asleep even though the requested item is already present.

The future is now created before the lookup. [Tokio documents](https://docs.rs/tokio/latest/tokio/sync/struct.Notify.html#method.notified) that a future receives `notify_waiters` broadcasts from its creation time, even before polling. No polling delay or timeout is added.

Five deterministic qualification tests used the exact before/after helper statements, real Tokio 1.53.3, a producer hook at the empty-lookup/await boundary, and manual future polling. All five passed: the old code remains pending after losing the only broadcast, the candidate returns that request, existing requests need no notification, both readers receive a broadcast, and unrelated requests or spurious broadcasts do not satisfy the lookup.

This is an isolated notification reproduction, not a Guardian or WebSocket integration pass. The original CI log cannot distinguish the two five-second waits in the Guardian fixture. Both deadlines remain unchanged; each now adds a distinct error context. If the score wait remains the failing point, the CI blocker stays open for further diagnosis.

### Lease expiry fixture

The old extension test used `SystemTime::now().as_secs() + 1` and then performed several awaited SQLite operations before appending its first intent. Its actual setup lifetime was between zero and one second. The observed failure occurred during that initial intent, before the behavior under test.

The owner test now exercises real-clock expiry on an already expired, correctly bound lease. It retains policy flags, foreign-store rejection, expiry state, idempotent replay, rejection of old admission, and exact terminal-head reacquisition. It also checks rejection before owner terminalization and reads back the persisted terminal head.

A new core test, `explicit_expiry_fences_bound_executor`, uses the existing live fixture and private test clock to preserve the same-lease sequence: append a real intent; reject expiry at deadline minus one; terminalize at the deadline; replay identically; reject the old executor and admission capability; verify the journal is unchanged. The original test for expiry before terminalization remains byte-for-byte unchanged.

The owner method only validates policy/store/binding and delegates to the same core expiry path. Both real-clock and private-clock entry points perform the same journal checks. Coverage is deliberately split across those two layers; the former single cross-crate scenario with a populated journal is not claimed to have run unchanged. No public clock API, production expiry rule, authorization rule, or sandbox rule changes.

## Validation and recovery limits

- Queue: source proof, five-line diff preservation, `just fmt`, and whitespace checks passed before an execution-environment reset. No full queue native run is claimed.
- Notification: five qualification tests passed with Rust 1.96.0 and Tokio 1.53.3; no skipped tests. The initial formatter invocation supplied unsupported positional paths and failed. The environment reset before its corrected invocation, so no formatter pass is claimed for these two files.
- Lease: exact source, type, delegation and assertion mapping reviewed. No compiler, Clippy, formatter or native test pass is claimed for the two candidate files.
- At approximately 14:54 UTC on 2026-11-29, the local filesystem, compiler and caches were reset. Published GitHub work and captured source strings survived. Candidate blobs were restored exactly and saved before continuing. Missing local logs have not been recreated as originals.
- The original official job log was fetched again. Its SHA256 is `d281b7b1247b368fd80e80c3bc0fc8c3ed9a2e4e082de8fdd4dd2aab01d67eef` (1,113,595 bytes). The former local copy had one additional terminal LF; its distinct SHA is documented in the queue evidence.

`evidence.json.gz` contains the official log, exact helper statements, qualification source and dependency identities, captured results, detailed lease assertion mapping, and queue source analysis. Gzip-decompress, then parse JSON. `manifest.json` records the raw and compressed lengths and SHA256 hashes. The qualification source's files are under `guardian.qualification_source`; they were restored from the execution transcript, with the dependency lock reconstructed from exact upstream identities. Restoration is not a new test run.

The first candidate's format and repository checks both identified one wrapping change in the new lease fixture. After the pinned toolchain was restored, the original `just fmt` and check mode passed on the corrected core file; its only format change exactly matches that official diff. The formatter receipt and final formatted source are retained in the sibling `runtime-capture-20261129` evidence. Codespell tried to interpret the base64 evidence as prose, so the identical compressed bytes are now stored as a binary gzip file. The first blob-policy job failed before checkout because Fence reported `local_control_inventory_unavailable`; its policy was never executed, and no security action or gate was removed.

The wider scoped-CI runtime-binary supply failures are being addressed in parallel. This PR does not declare those or the decentralized learning research objectives closed.

## First candidate native CI observation

At PR #7404 source head `a8af90a0478262933f23d105fa05c1eab07c5f70`, run 46276442041 tested merge `1060d2ebc395a163b2218af2456186dfc95212f3`. The original failed Guardian, Memory extension and Queue targets passed in the macOS ARM job 141388767110. The whole job still failed on an exec-server forwarder deadline; GNU and musl jobs failed on a separate connected-peer FinalUse authority timeout. These new failures remain open. The original failed run is preserved in this gzip, and the three complete follow-up logs are in the sibling runtime-capture evidence. A target pass is not a claim that all protected gates or the learning system qualify.
