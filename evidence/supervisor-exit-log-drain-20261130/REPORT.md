# Preserve bounded diagnostic tails after an owned process exits

## Problem and scope

The macOS ARM blocking job for parent PR #7506 failed the original `cognitive_store_unavailable_fails_closed_before_provider` product test with `logs=""`. The child had already exited, while its bounded capture thread had not yet delivered the fail-closed startup diagnostic. The Unix driver drained the queue before `try_wait`, immediately reported the process as exited, and allowed the Supervisor to drop the receiver.

Original job: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46330722245/job/141559763710. The archive retains a clearly labelled relevant excerpt and the SHA-256/byte count of the complete fetched job log. The excerpt is not represented as the complete CI log.

This change is based on exact commit `a679b4e66d102b004f54533893b50f3fa1d55a00`. It changes eight Supervisor source files, with 427 additions and 85 deletions. The implementation is extracted into a private 116-line module; the existing lifecycle owners receive small exhaustive match arms.

## Behavior

The driver caches the observed/reaped OS exit and its first observation time. It emits `ExitedPendingLogs` while bounded capture remains open, then emits the original `Exited` status when the queue is fully drained and disconnected or the fixed one-second grace period expires. Polling does not wait or join a capture thread. The first-observed time is never refreshed by another poll.

Both Agent and Matrix owners retain the runtime and mark it unhealthy during this interval. They do not claim a restart budget, finalize the exit, release a lifecycle slot, or traverse the ordinary running/healthy branch. Logs that arrive in successive bounded batches continue to reach the existing log ring.

Once an identity has been cached as exited, subsequent polls do not re-observe its PID; stop/kill do not signal it and drain requests are refused. This does not solve PID reuse before an exit has been observed. The process deadline helpers recognize this state as an actual OS exit and preserve its original success/code, avoiding a false execution timeout caused by diagnostic drainage.

## Actual validation

- Original production source plus the new five-test regression fixture: **5 tests executed, 1 passed and 4 failed**. The 97 other tests were outside the selected filter. Default nextest retries and their failures remain in the complete retained log.
- Candidate full Supervisor suite through `just test -p codex-hepta-supervisor --locked --offline`: **116 tests executed and passed; one existing ignored controlled-process fixture**. The suite includes real two-pair and five-pair process fleets, restart/recovery tests, the five regression cases, and the new deadline-state control.
- Original Agentd product regression through `just test -p codex-hepta-agentd --test cognitive_product_e2e cognitive_store_unavailable_fails_closed_before_provider --locked --offline`: **one selected test passed; 12 target tests were not executed in that filtered command**. The product test source was unchanged. This used the full real native workspace, with the already checksum-verified V8 archive and binding.
- The eight candidate source hashes were unchanged during both successful test commands.
- Scoped `just fix -p codex-hepta-supervisor --locked --offline`, `just fmt`, and `git diff --check` each returned zero. No unrelated tool changes occurred.
- An independent source review verified the pre-tidy source manifest and examined the actual lifecycle/deadline call sites. Its complete report is retained.

Tests ran before the final lint/format step, as required by the repository instructions. Clippy removed two redundant `.clone()` calls on the copied `ProcessExit`; formatting changed enum layout and test macro layout/trailing commas. The published bytes were not retested locally after that step. Both tested and final SHA-256 manifests are retained, and the post-tidy review records this difference explicitly. New-commit cross-platform CI remains a separate gate.

## Boundaries

Capture remains best effort: expiration of the fixed grace period may discard a tail, including data beyond the retained bounded batch. This change does not promise unlimited or lossless logs and does not terminate a descendant that keeps a pipe open or a reader blocked in an OS read. Those are separate lifecycle concerns.

The regression fixture uses a real OS child and a controlled channel to make delayed capture deterministic. It does not claim a second live user, online training utility, a distributed learning circuit, or a foundation-model improvement. No trust policy, grant, execution permission, acceptance threshold, or production activation is changed.

## Evidence

`RESULTS.json` identifies the actual commands, durable jobs, test outcomes, tested/final source identities and finalization results. `FILES.json` hashes every archive member and the archive itself. `EVIDENCE.tar.xz` includes the complete local before/after/product/lint/format logs, original receipts, source manifests, final source patch, fixture source and independent review. External CI references are observation sources, not inherited qualification for this new commit.

## Evidence export provenance

The first filesystem-packaging PTY acknowledgement was unknown; later reads returned unknown terminal identity and the expected publication manifest was absent. That task was not replayed under a new key. This archive was assembled by a separate read-only export of the already completed source/test files, with no source or test execution. A same-key reconciliation attempt was refused for a different request; that refusal did not execute a replacement. The original four completed test/fix/fmt job receipts remain the evidence of execution.
