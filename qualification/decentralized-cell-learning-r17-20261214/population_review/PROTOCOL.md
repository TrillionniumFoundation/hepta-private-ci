# Multiple-comparison arithmetic and Direct read-only review

Frozen before the new arithmetic check on 2026-12-14. No prior frozen package
is changed and no task outcomes are sampled or replayed.

For a prospectively fixed ordered pair A/B, assume each batch is IID on one
frozen task population and the two batches are independent. Success value is
one, the full extra B execution cost has a known bound 1/4, rho=v=0, and the
perfect gate/reset contract preserves the B marginal. Check the null-event
bound (1/3)^n and the strong Bonferroni family bound for 16 preregistered pairs
at total alpha=1/20. Cross-pair independence is not required. Compare exact
rationals for n=1,...,12, including the n=5 failure and n=6 sufficient threshold.
Do not treat this as retrospective coverage for the historical four-trial panel.

Read only the four frozen Direct source files and their inherited state/runner
dependencies. Verify lineage, preservation of the RLS control's three arrays,
the Direct acceptance/refusal semantics, complete candidate copy/cast/solve
timing, and the exact-oracle zero-candidate fault test. Record static findings
separately from existing test results and future cloud execution. Do not rerun
the Direct full experiment or edit its artifacts.
