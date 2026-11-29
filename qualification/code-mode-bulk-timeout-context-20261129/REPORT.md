# Code-mode bulk queue timeout: bounded failure context

## Observed failure

The original macOS ARM job [141459034658](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46298857059/job/141459034658) checked out merge commit `bffff0a9b343af9da44ad7f3936fc422f2c312e8`. Its Git tree is `01c451f7442a6952a2844febd9b04b6eaa372416`, identical to #7446 head `61f474fea179440fd47beef543c3834f10d43b43`.

The code-mode unit suite reported 69 passed and one failed. `concurrent_large_delegate_results_do_not_disconnect_a_backpressured_bulk_lane` reached the second original ten-second timeout and returned `Elapsed(())` while waiting for 129 bulk frames. The log did not contain the number actually queued or whether the connection driver had finished. This observation does not identify scheduler starvation, encoding cost, lost completion, or another cause.

## Exact change

Only the original timeout's error branch changes in `codex-rs/code-mode/src/remote_session/connection/driver_tests.rs`: replace its `expect` with an `unwrap_or_else` that panics with the same context and error, followed by four existing observations:

- `bulk_rx.len()`;
- the delegate's existing started counter;
- the connection's existing alive flag;
- the existing driver join handle's `is_finished()` value.

The observations are not an atomic snapshot and do not establish the cause. They contain counts and booleans, with no message payload, path, request body, or task panic text. The branch does not receive a frame, poll or join a task, sleep, retry, or await. The original inner assertion panic still propagates directly.

Both ten-second deadlines, all 129 delegates, the 256 KiB result payloads, 1,024-entry bulk queue, blocked writer, later independent operation and complete frame decode assertions retain their original bytes. Production runtime and protocol sources are unchanged. Removing exactly the diagnostic replacement reconstructs the entire original 68,808-byte test file, including every original assertion.

## Validation

An independent static review checked borrow lifetimes, failure-only execution, preserved inner panic propagation, and the absence of waits or I/O changes. The original `just fmt` completed with the exact root and owning-crate Cargo manifests and edition context. `git diff --check` passed, and formatting left the peer-reviewed patch byte-identical.

No local Rust build or runtime test was performed for this diagnostic-only change. The original platform checks must compile and execute the exact committed candidate. This patch does not claim to fix the observed timeout or qualify the complete suite. The same job's forwarder and update-inspection failures remain independent.

## Source and evidence

The sole real parent is `61f474fea179440fd47beef543c3834f10d43b43`. The original test blob is `3f51607b44fc724b660b349a6bf6cc66b08c919f`; the candidate blob is `f47860e1b942ccd9772e1dca80895bc80369c371`. The patch SHA256 is `060bd61d6c11f6bf09004a52ba5e723162bc8e94123cb33cda44dd3785a45216`.

The adjacent manifest lists the complete retained original job log, exact source inputs, Git identity readback, independent review, formatting receipt, and byte-preservation record. No original failure was retried or replaced. This draft has no auto-merge and changes no qualification threshold.
