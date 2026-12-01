# Conditional robust finite-DAG guard

This small std-only Rust module implements the exact error-envelope recurrence
in ORIGINAL_THEOREM.md. It is a research API, not a Runtime registration,
checkpoint editor or uncertainty estimator. Current execution status is recorded
in PROTOCOL.json; no successful run is implied by these source files.

## API

- Construct canonical checked rationals with checked_ratio::R::new.
- Construct one input::SharedDag and two input::PolicyInput values. Candidate
  and KEEP must refer to the same declared joint model set.
- Provide either exact rational retained values or binary64 words. Unsupported
  finite words, NaN, infinity and arithmetic overflow are refused.
- Call guard::certify with a budget callback and a fresh guard::Progress.
- On Ok, inspect the exact lower_bound and Decision. The certificate's two
  external-authority flags remain false. On Err, retain the completed Progress
  as a failure prefix; it is not an acceptance certificate.

The caller must establish all five declared model premises, policy stability
and complete state/support coverage. The API checks their supplied declarations
and mathematical shape, not their truth in the world. For the same state/action,
it additionally refuses disjoint reward or transition intervals across the two
policies; passing this necessary check does not prove joint feasibility.
A negative bound is inconclusive.

## Files

- input.rs: bounded in-memory schema, declarations and exact binary64 import.
- guard.rs: exact residuals, candidate/KEEP envelopes, comparison and progress.
- checked_ratio.rs: unchanged checked-i128 primitive.
- controls.rs: four new public controls and independent small exact oracles.
- lib.rs: library and test module declarations.
- ci_once.py / owned_process.py: one controlled official compile/control chain.
- workflow.inactive.yml: reviewed execution template; inactive until approved.
- THEORY.md / PROTOCOL.json: proof boundary, fixed scope and budgets.

## Reuse boundary

The API can express nonnegative unnormalized DAG weights and probability-fee
coupling through a correctly declared reward-error bound. It does not infer a
missing edge or action, establish that a neural argmax is unchanged, or convert
a nominal no-regression result into a deployment guarantee. Exact successful
arithmetic is conditional on the declared finite-i128 execution domain.
