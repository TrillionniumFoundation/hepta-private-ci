# Conditional coupled DAG guard prototype

DRAFT / NOT_RUN. No compilation or controls for this new prototype have run.

The public entry is coupled::certify_coupled. It runs the unchanged residual-aware
guard first and privately binds its completed result to immutable borrows of the
same input objects. It then only refines same-physical-action rows. Different
actions retain their original interval. The source does not accept a caller
supplied prior Certificate or error vectors.

Three new controls are planned: independently calculated strict tightening;
negative/cross-zero endpoint signs, different actions and a missing physical
declaration; new-pass budget, reused progress, checked upper overflow and final
return prefix handling. The original four-test suite is not part of this crate.

Files:

- coupled.rs: private VerifiedPair, explicit physical declarations, refinement,
  operation counters, completed/partial rows and separate original/new completion.
- controls.rs: exactly three public tests; no file, network or model inputs.
- lib.rs: the new crate root, including only these new tests.
- checked_ratio.rs, input.rs, guard.rs: unchanged preceding arithmetic/admission/
  residual guard sources.
- owned_process.py: unchanged 9bc supervisor.
- ci_once.py and workflow.inactive.yml: proposed one official compile/test chain.
- THEORY.md and PROTOCOL.json: mathematical and execution scope.

The general input domain is a finite nonnegative weighted DAG, not only a
stochastic chain. A common action ID is not proof of common real reward or
transition semantics. The three new flags are external declarations, and
returned certificates never claim empirical model coverage or production
authorization.

This is independent of the completed original robust guard at source
2f9fafad152e523f456ec1b7f0dbbfc89c5d129c and its retained four-control evidence
62300e2f053273d4cfc31bb951c1cd0f95d6e770. Those sources/results are unchanged.
