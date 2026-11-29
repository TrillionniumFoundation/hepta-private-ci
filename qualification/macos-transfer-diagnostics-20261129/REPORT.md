# Mac transfer failure diagnostics

This candidate adds failure context to two exec-server integration tests. It does not claim to fix the original MacIntel failures. No Rust compilation, native test, performance experiment, CI retry, or gate change was performed for this candidate.

## Exact base and source

The real single parent is `61f474fea179440fd47beef543c3834f10d43b43` (#7446); its complete base tree is `01c451f7442a6952a2844febd9b04b6eaa372416`. An isolated sparse checkout imports that exact commit object and retains the full base index. The three edited source files were independently read back at that parent and are byte-identical to the versions audited at #7423 head `5af43fdcaeabf30328b4768cd5f617ec9c89db04`.

| File under codex-rs/exec-server/tests | Base blob | Candidate blob |
| --- | --- | --- |
| chatgpt_cloudflare_affinity.rs | d754fa8c4b7fec9cc4b7413896cca3d57c11141a | d6563afe03b37eaa72914509fbd99de98b341eda |
| common/relay.rs | 977b70d1ba423ab02d60305ab62d858d1658f05d | 842a6639aedd3116c1b7ef1e3d4935aebd736234 |
| forward.rs | 557a77e5ce39d6e9dc166f18c6d4138b0cd4aced | b07341de40ab188e02e060aad59fbb3bb4f5e0c9 |

The source change is **+71 / -8 across three files**. No production file, manifest, lockfile, test target, ignore, lint allowance, CI configuration, retry policy, shard setting, thread count, permission, or deadline changes.

## What changes

Cloudflare affinity gains Context at its existing initialize response wait and HTTP response wait. The latter prints the existing logical request ID, identifying which of the four requests failed. Requests, the 5-second shared event budget, the 5000 ms HTTP request budget, response handling, proxy behavior and all affinity/status assertions are unchanged. The production HTTP deadline already includes route/client selection and execution.

Forward retains the identical 13 MiB write future under the original 30-second timeout. Only the existing Elapsed return branch now reports forwarder and relay finished states, total captured-frame count, and the count and summed byte lengths of at most the first 1024 existing captured frames. It uses try_lock and reports busy/poisoned instead of waiting. The byte sum is explicitly sampled, not asserted to be the complete transfer size.

An already-finished relay task is polled once using now_or_never, and this branch immediately returns the original timeout. No pending task is polled or awaited, and successful writes do not consume the task result. The helper adds no synchronization object, counter, send, retry, sleep, extra await, or task ownership transfer. Write RPC errors retain their original propagation.

Only the established relay WebSocket read/write error is shown, using Display rather than Debug; Tungstenite WriteBufferFull's Message payload is omitted by Display. The displayed prefix is limited to 512 Unicode scalar values. The entire error is formatted by to_string before truncation: this is a display limit, not a constant-memory guarantee for arbitrary anyhow errors. Join errors report only cancelled/panicked flags. Forwarder error text is omitted because its enum can carry arbitrary registry/auth/protocol strings. No frame, plaintext, JSON request, response body, or panic payload is printed.

The common relay fixture is separately compiled by relay.rs, which has no dead-code exemption. The diagnostic implementation therefore lives privately in forward.rs. Only the two existing captured_frames and relay_task test fields become pub(super); their types, initialization and operational use are unchanged. This parent-module visibility does not expose a production API, and no allow/expect was added.

## Preserved behavior and checks

Original `just fmt`, from the isolated checkout's codex-rs directory, completed with exit 0 on 2026-11-29 at 19:29:55 UTC. The formatter only wrapped the new error-formatting expression. `git diff --check HEAD --` also completed with exit 0.

A recorded static preservation check removes only the explicitly listed diagnostic edits and reconstructs each original file byte-for-byte. All **16 original assertion invocations** remain: Cloudflare 8, forward 4, shared relay 4. Original attributes, complete request values, timeouts, process output/exit checks, following file read, encryption check and shutdown sequence remain. The shared relay connect/proxy/capture/close code is unchanged. This is source verification, not Rust type checking or runtime qualification; original native CI is still required.

## Original failure evidence and limits

The full original MacIntel log is job [141427844943](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46288839695/job/141427844943), run 46288839695, #7423 head `5af43fdcaeabf30328b4768cd5f617ec9c89db04`. Actual checkout `c1842d41cf3be5b2fc53c1f705cb0b0c72616a1e` has the same complete tree `0d89a41b8f7137c965f1122979068f46528ff35e` as that head. This historical result is not qualification for the new candidate.

The forward test failed at its existing 13 MiB write deadline, with total test time 31.60 seconds. Cloudflare affinity failed after 6.96 seconds with the generic websocket-event timeout, which did not identify the wait. Later duplicated tails are not additional attempts. The separate FinalUse integration passed in 0.3 seconds.

Source review establishes bounded protocol framing, per-record encryption, and the relay's serialized send branch; it does not prove a stalled hop, crypto bottleneck, or duplex deadlock in this job. Base64 encoding occurs before the write timeout begins. Destination writes are already fragmented. The client event deadline and server HTTP deadline start separately, but this log does not prove deadline-start skew caused the Cloudflare failure, or even which wait failed.

The preserved earlier Linux default, software-backend and NODELAY diagnostics all passed. They were shared-container observations, not controlled Mac measurements or reproductions of this timeout, and were not rerun. The full read-only review, 21 source pins, original excerpts and prior diagnostic receipts are included.

## Evidence package

`evidence.tar.gz` contains the full original job log as gzip, its byte/hash and round-trip record, the complete prior read-only review and original archived diagnostics, both reviewed proposals, final source patch, before-format sources, final formatting log/receipt and static preservation script/results. The adjacent manifest binds these files and the three candidate sources. No new native pass is claimed.
