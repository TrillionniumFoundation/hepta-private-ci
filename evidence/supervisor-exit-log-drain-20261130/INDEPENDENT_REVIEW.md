# Independent review — Supervisor exit-log drain

## Reviewed source identity

Read-only review against canonical base a679b4e66d102b004f54533893b50f3fa1d55a00. Every working source file was checked against CANDIDATE_SOURCE_v1.json before deriving and reading the complete 678-line unified diff. The tick, Matrix and deadline contexts were also read in full at the affected boundaries. No implementation file was changed by this reviewer.

| File under codex-rs/hepta-supervisor/src | SHA256 at review |
| --- | --- |
| driver.rs | 52e3bdc1c0fcf7533202dc0928d74c97092acb662536aaff642b34589fdc8131 |
| tick.rs | bc900b429941ef0a66662d385a671fdf766cac1c91259bd7b98a08bac4edde63 |
| matrix.rs | f30c4bc817b3ebcb4ff53b6bc0a95240129dd8a03be29610266e888599a025e2 |
| process_deadline.rs | 04ab0a08662eb2efa272896e0ed0ee504741b39a28fd5faff106067c7d41ed8e |
| unix.rs | be33161d1ded5cd1c4eff8726ee3749bc3ae8a5a7044e7f03f7690b91a04c97a |
| unix_process.rs | 2a0e120e04a611336edd5afe220aac7a2fa555eedee915a387277c3405e3afbd |
| process_deadline_exit_tests.rs | c5974a654537f09c36d22de1a236bd1e3c20a1081d192424fc3e9fdb6ffa39a8 |
| unix_exit_log_tests.rs | b43ab6c5a30a1f6f2fa4ce58d60fe548d3d2acaef7ffbb355eab61c6c100d6d6 |

The authoritative eight-file manifest is /home/qian-qi/work/supervisor-exit-log-drain-3346/CANDIDATE_SOURCE_v1.json. A separately derived base/final Git-blob manifest and read-only diff are retained at /home/qian-qi/work/audit-publication-20261130-3346/supervisor-review-identities.json and SUPERVISOR_READONLY_REVIEW.diff.

## Result

No additional blocking defect was found in the examined change.

1. Agent tick pushes logs before handling ExitedPendingLogs, sets runtime.healthy=false and retains the runtime. The pending branch bypasses healthy transitions, automatic restart claiming, finalize_exit, lease removal and slot release. Matrix tick likewise restores Some(runtime) before returning, so its pending observation cannot cause MatrixHealthy, MatrixExited or a replacement spawn through that branch.
2. ReapedExit is initialized once, only after child.try_wait reports an exit or the existing adopted-process check establishes exit. Its first_observed Instant is not refreshed by later polls or output arrival. Cached polling preserves the original exit code/success and does not query the old PID again.
3. request_stop and kill return without signaling a cached reaped identity; request_drain rejects it. The regression substitutes an unrepresentable pid_t after caching the real exit, so it does not signal an unrelated live process.
4. Queue draining stays bounded by max_logs. Empty is distinct from Disconnected. Disconnected is observed only after queued messages have been returned; hitting the batch limit therefore preserves Pending for a later poll instead of prematurely dropping the remaining queue.
5. The one-second timeout is a fixed bounded best-effort tail-capture window. It allows finalization when a descendant retains a pipe. It does not guarantee arbitrary-size or indefinitely delayed tail completeness, and does not prove capture-worker or descendant termination.
6. Process deadline/termination helpers recognize both Exited and ExitedPendingLogs as an already established OS exit. Pending diagnostic capture therefore cannot turn a completed execution into a timeout or cause another kill. The helpers report process-liveness completion, not successful exit status or complete diagnostic capture.

## Boundaries and validation attribution

The PID protection is specifically for an already observed and cached reaped identity. This review does not claim that the patch eliminates every pre-existing PID-reuse race before an exit is first observed.

The new pending state is bounded by the Unix driver's fixed timer. A different ManagedProcess implementation must honor its own contract; this change is not a preemption mechanism for a blocking or indefinitely pending implementation.

The five real-child log regressions and deadline regression were read. The parent-run before/after Supervisor and Agentd validation is separate execution evidence; this independent source review did not rerun those tests and does not turn logs into a stronger completeness or thread-termination claim. Any later formatter/linter byte differences must be recorded against the reviewed manifest.

Reviewer: chain_audit, read-only review during the 2026-11-30 audit continuation.
