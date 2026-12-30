# Independent fixed shared-head margin evidence

This study uses six exposed historical training groups from three examples. One originally sealed numerical construction produced one F32 A3 candidate. The solve margin is 1/512; the separately frozen acceptance margin is 1/1024. This is a discrete answer objective, with no 0.9 probability requirement and no radius constraint.

The independent audit reads the original source/input seals, candidate factors and archived native logits. It runs no optimizer and no model. It preserves the original solve-threshold infeasibility and provides primal upper bounds only at thresholds for which the stored candidate is exactly feasible. Returned negative dual multipliers would invalidate a lower-bound claim; they are never silently clipped.

The separate refinement is a new mathematical dual-witness analysis created after the original results. It optimizes only the nonnegative ray through the original dual vector and checks the original strictly positive support with an exact linear solve for each threshold. A singular system, negative multiplier or negative slack is retained without changing support. It writes no new model weight array and does not replay a model. The raw audit and original candidate remain byte-identical.

## Public files

- `MARGIN_HEAD_SOURCE_REVIEW.json`: review of the initial runner and the pre-execution nonfinite-JSON correction.
- `controls/HEAD_MARGIN_INDEPENDENT_CONTROLS.json`: exact arithmetic controls without real input access.
- `results/HEAD_MARGIN_INDEPENDENT_AUDIT.json`: original independent margins, budgets, gates and raw dual bounds.
- `HEAD_MARGIN_DUAL_REFINEMENT_PROTOCOL.json`: separate analytic-ray and fixed-support KKT rules.
- `dual_refinement_controls/HEAD_MARGIN_DUAL_REFINEMENT_CONTROLS.json`: exact ray/linear-solve/KKT negative controls.
- `dual_refinement/HEAD_MARGIN_DUAL_REFINEMENT.json`: new dual witnesses and exact KKT conditions, including failures.
- `source/`: reproducible independent audit, refinement and report scripts.

Private NPZ arrays and exact rational witnesses are stored separately. Public bundles use explicit allowlists and exclude them. Full post-native weight and hidden-state buffers were not separately archived; preservation also relies on the identity-bound executed source and runtime byte checks.

## Reproduction

Use Python 3 with NumPy. Each source has `--help`. The audit and refinement require the authorized original private evidence and exact declared hashes. Each must write to a new output directory. `--controls-only` executes the mathematical controls without loading private arrays. The report is derived from the public outputs only.

The original 12-candidate small-radius audit remains false, with 68/70 strict recorded step comparisons. The previous four-row probability audit still contains 12 of 24 probabilities below 9/10. Neither record is replaced by the new objective or by the dual refinements. No unseen-data, production-deployment or unknown-full-weight-recovery claim is made.
