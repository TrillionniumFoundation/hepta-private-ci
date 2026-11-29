# Q147 V2: put the original quality requirement into target eligibility

V1 selected the smallest isolated parameter displacement among reachable positive old-policy advantages. On two actual parents this preferred advantages near 1e-15. Its unchanged mean improvement gate correctly rejected them. V2 changes only the proposal eligibility rule; V1's 3/5 path-safe GEN repairs and failures remain in the [completed-results record](../wsp_renewal_actual_results_20261129/README.md).

For N=32 worlds and the original positive mean threshold delta, retain a target only when its exact maximum positive old-policy path weight w and exact old-policy advantage A satisfy w*A > N*Fraction.from_float(delta). Eligible candidates retain the exact same local response projection, minimum-norm ordering and deterministic tie breaking.

## Why this rule follows from the task gate

The old-policy path is preserved before the target, so candidate occupancy at the target is at least w. All graph nodes are protected against selecting negative old-policy advantages. The finite-DAG performance-difference identity then gives candidate-minus-parent total utility at least w*A for the target world, and nonnegative improvement in every other world. Consequently the exact mean is greater than the unchanged delta if the serialized candidate passes the full old certificate.

This is a sufficient target family, not a necessary condition for improvement and not a global optimum. A missing eligible target is reported as NO_TARGET. Stored branch weights are preserved as nonnegative dyadic values, without normalizing sums. The original F64 score/DP/quality checks still run independently; an exact dyadic bound is not substituted for their outcome.

## Controlled difference

`gain_selector.py::GainCore` delegates every old core operation to the authenticated V1 module, overriding only target selection. `run_gain_safe_q.py` authenticates the original core, driver, method, driver protocol, exact checker and input loaders, then invokes the unmodified V1 `one_parent`.

The two methods remain the same-target isolated local control and the final bounded safe-QP iterate. The 64-sweep / 2,000,000-coordinate budget, 200,000-row limit, margins, exact original radius, actual argmax checks, graph/path certificate, 120 CPU seconds per parent and quality gates do not change. There is no active-set polishing, line search, widened radius, extra candidate scale or second target. All five parents run in the original order.

The frozen protocol is created before any V2 experiment. This is a new development round on already used GEN data; it cannot produce a fresh-validation claim. The core uses convex numerical optimization with zero neural BP. It is not described as zero numerical optimization.

## Execution

The checkout must contain this directory plus the unchanged sibling `wsp_renewal_safe_q_20261129` and `wsp_renewal_exact_certificate_20261129` directories. NumPy is the only numerical dependency. The bounded public CI uses Python 3.11 and NumPy 2.3.5 with one BLAS thread; it runs only synthetic eligibility controls.

Run privately, after the earlier fixed bank experiment completes:

```text
python -B run_gain_safe_q.py --inputs PRIVATE_INPUT_ROOT --pinned PINNED_OLD_LOADER_ROOT --original-protocol ORIGINAL_PROTOCOL --output NEW_OWNED_OUTPUT
```

The original five loader pins and original protocol byte digest come from the authenticated V1 protocol. Parent and output directory ownership, one-attempt failure handling, serialized candidate binding and cost accounting are preserved. Public CI does not obtain real inputs or execute the experiment.

Completed results must include the exact threshold, all eligible/rejected target counters, original solver status, represented-radius and actual-action checks, original F64 gates and full planning/postcheck cost. An exact lower bound from a failed QP concerns only that recorded sufficient constraint set.
