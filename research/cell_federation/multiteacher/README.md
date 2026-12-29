# Multi-teacher trajectories and compatible Cell learning

[DERIVATION_V2.md](DERIVATION_V2.md) gives conditional identities and implementation limits for pooling teacher trajectories, merging fixed-feature statistics, transporting a representation and scaling useful work. [DERIVATION_V1.md](DERIVATION_V1.md) is the retained historical version; the V1 review records its corrected boundaries.

| File | Scope |
| --- | --- |
| [V1 review](review/INDEPENDENT_RUNTIME_REVIEW_V1.md) | Full original review, including the same-strength prior, actual scalar/Q12 API and scheduling/resource corrections |
| [V2 review](review/INDEPENDENT_RUNTIME_REVIEW_V2.md) | Final independent acceptance of the corrected algebra and source-bound dynamic tracking convention |
| [Evidence index](evidence/20261228/INDEX.json) | Exact original texts, source snapshots, bindings and readback for the complete archive |

## Dynamic tracking symbol

Section 7 of V2 quotes the separate dynamic V2 theorem. In that formula, `delta` bounds `sup_x ||F_(t+1)(x)-F_t(x)||_w` for complete maps on one common invariant product domain and one fixed weighted maximum norm. It is a per-logical-transition map drift. The fixed-point displacement is bounded by `delta/(1-kappa)`; these quantities are not interchangeable.

With `B=H+D`, the cited envelope is `epsilon/(1-kappa)+(B+P)delta/(1-kappa)+B*delta/(1-kappa)^2`. Every admitted version must satisfy the common contraction, actual numerical-error, state-age, parameter-age and scheduling assumptions. The original dynamic V2 proof is preserved in [MULTITEACHER_REVIEW_EVIDENCE.zip](evidence/20261228/MULTITEACHER_REVIEW_EVIDENCE.zip); its full source identity and the limited scope of this sufficient bound are in the V2 review.

## What remains separate

Teacher-mixture imitation does not by itself identify the most useful teacher or the teacher's original weights. Aggregate statistics do not deduplicate overlapping observation identities or authenticate data sources. Analytical head edits do not by themselves prove generalization, production adoption, a net resource surplus or useful work.

The [actual P01 record](../persistent_memory/online_head/prequential/evidence/20261228/RESULTS.md) retains both prefix integer-objective improvements and adverse realized prequential regret. The separate [growing-basis construction](../persistent_memory/online_head/growing_basis/DERIVATION_V1.md) proves a conditional existence result under its own iid, basis and precision assumptions. Neither changes the other into an observed positive task-utility result.

This publication copies the frozen originals and reviews. It does not rerun tests, models, solvers, numerical controls or the externally cited methods.
