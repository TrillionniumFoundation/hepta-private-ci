# v5 admission cleanup — independent source review

**Disposition: no blocking source finding within the stated context-admission cleanup scope. Native validation remains pending.** This review did not modify the author's candidate, execute Rust, or contact GitHub or HeptaRuntime. The first 3bb GitHub gate was reported by the parent as queued, without a runner; this review does not turn that submission into a test result.

## Exact reviewed input

- Baseline chain: `9f1ae4287ce04762858634d5551618aa94c6cfb4` → 3bb handoff/deadline/Prompt candidate → e324 v4 budget and real-lock candidate.
- v5 increment: `admission-cleanup-v5-from-v4-lock.patch`, 26,856 bytes, SHA256 `f2361dc43d55860468092afbfe2bd09052292850a72630fb8832382182c17681`.
- Author identity: `SOURCE_IDENTITY_V5.json`, 4,257 bytes, SHA256 `2564976ed4de0007f33e154f055cbecbef6c2dab70f490f91a59e13d99800ec1`.
- All seven declared source files were independently read and matched to their declared byte lengths and SHA256. The old 94-file v4 delivery archive still hashes to `9fab2b4af8df99a4095b73efca7c9f8aa7cc0bbd20e6896b6e9add3aa7e6a456`.

## Ownership and state transition

`lane_b_admission_cleanup.rs:24–65` returns successful attachment unchanged. On failure, `admitted.idempotent` exits without mutation. A new receipt must be `Admitted`, revision 1, and equal to the coordinator's current receipt before cancellation. Missing, changed, or incorrectly phased records produce a separate cleanup diagnostic; they do not authorize compensating mutation of a different record.

Both real callers retain exclusive access across start, attachment attempt, and cleanup: `intelligence_product_runner.rs:289–345` uses its mutable coordinator borrow, and `state_canonical_admission.rs:40–119` retains the same `runs` mutex guard. Neither inserts an await into this interval. Thus the receipt comparison is supported by the exclusive-access invariant; it is not being used as a substitute for an authenticated snapshot comparison across an unlocked interval.

The existing coordinator cancellation code is reused. On a fresh revision-1 `Admitted` record it transitions to `Cancelled`, increments to revision 2, retains the record, and removes it from the active count. `cancel_run` does not require a fresh authorization deadline for this pre-dispatch closure. Reusing the successful start's clock sample permits cleanup even when the later clock read failed; it grants no new dispatch permission and does not extend the run deadline. The resulting tombstone cannot attach context or dispatch, including with an earlier supplied clock value.

The helper never cancels an existing idempotent run. Its regressions explicitly cover all eight existing phases and retain each full receipt and active count. This is particularly important for an existing `ContextAttached` or dispatched run: the failing retry does not own that record.

## Error and policy evidence

`RunAdmissionFailure<E>` keeps the original error and an optional cleanup error separately. The compatibility runner returns the original error on successful cleanup; on cleanup failure its new `AdmissionCleanupFailed` variant retains the boxed original error and the cleanup error, and exposes the original through `StdError::source`.

The state entry point also returns the original `AgentdError` when cleanup succeeds. Its rare cleanup-failure branch stores both diagnostics in one `AgentdError::Protocol` string. This retains the original diagnostic text, **not the original typed error variant**. That distinction is part of this review's acceptance scope.

The complete state admission result still reaches `finish_canonical_admission` at `state_canonical_admission.rs:132–136`. The existing converter at `intuition_policy_admission.rs:44–69` wraps any error with the already committed policy receipt. No cleanup branch adds an early return outside that result envelope. The receipt is retained even if cleanup itself fails; the code does not fabricate a success receipt or revoke a committed policy decision.

## Tests and limits

The increment adds seven ordinary coordinator tests and one Tokio budget test. They cover injected budget/clock errors, actual mixed-context rejection, actual wall-clock expiry, idempotent records in all phases, changed or missing cleanup targets, successful replay, and a real expired invocation budget with an independently live coordinator. The last fixture explicitly states that it is not a prepared production run.

These tests meaningfully exercise the actual coordinator and budget implementation, but they do not yet execute both full production callers under an injected post-start failure. The policy-receipt conclusion above is a source-wiring review backed by existing converter/lock regressions, not a newly observed end-to-end success. Real-time tests use bounded 50 ms deadlines and must be observed under the actual runner; no runtime reliability claim is made from inspection.

This increment closes failures after this attempt's successful `start_run` and before successful context attachment. It is not a general rollback transaction for every subsequent operation after `ContextAttached`, and it does not terminate already running blocking owner computation. It retains tombstones rather than deleting evidence or reopening an old run.

Rust compilation, the complete standard suite, Clippy, formatting, and mutation checks have not executed for this v5 input. The final gate must retain failures and refuse a passing result if fix/fmt changes the frozen source identity. No source-review result substitutes for that gate.
