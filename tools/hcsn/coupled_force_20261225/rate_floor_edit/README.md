# Minimum-change local rate-floor editing

This module solves an actual local weight-space problem: minimize a positive quadratic change to `(input drift, Call strength, Put strength)` subject to a stationary event-rate floor and a fixed box. The positive quadrature representation makes the constraint convex. `PROOF_ZH.md` gives the convexity, monotone feasibility test, symbolic maximum-corner target, and residual-corrected dual lower bound.

The final bound accounts for an approximate inner solve. A raw inner Lagrangian value is never labeled a dual lower bound. Final feasibility and the lower/upper bounds are recomputed with 60-digit outward intervals for the exact stored binary64 quadrature coefficients. Independent higher-order and BVP checks address the separate approximation to the continuous neuron.

## Twenty frozen cases

The protocol fixed four starting parameter triples, four different positive cost diagonals, sixteen ordinary target levels, one already-feasible case, one infeasible target, and two symbolic maximum-corner targets. All 20 returned the expected qualified outcome. The 16 ordinary edits are compared with a separately executed SLSQP constrained optimizer.

| Result | Measured value |
|---|---:|
| Largest primal/residual-dual gap | `4.12e-9` |
| Largest edit-cost difference from SLSQP | `4.10e-9` |
| Higher-order/BVP feasible outputs | 38/38 across both methods |
| Largest log-rate change, 48 to 192 quadrature order | `5.68e-14` |
| Largest log-rate difference from independent BVP | `8.93e-14` |

The method provides an explicit globally bounded edit for this small surrogate problem. **It did not provide a speedup.** For the ordinary cases:

| Method | Median total seconds | Median search seconds | Median interval seconds | Median rate evaluations |
|---|---:|---:|---:|---:|
| Scalar dual with residual bounds | 0.4466 | 0.07452 | 0.3631 | 229 |
| Independent SLSQP with feasible repair | 0.1825 | 0.00455 | 0.1782 | 14.5 |

Paired median dual/SLSQP ratios were 2.467 for total time and 15.57 for search time; the dual method was faster in 0/16 cases. Its final checks evaluate both a primal and a dual point, whereas SLSQP's final interval work checks its primal point. These unequal verification tasks are separated in the timing table. The complete panel took 16.343 seconds, with shared setup reported separately, on CPU3 with one thread.

## Edge cases and observability

The maximum target has explicit symbolic semantics: reach the maximum rate of this same surrogate over its box. It avoids calling a rounded maximum-rate number exactly attainable. Infeasibility is determined by an interval lower bound on the maximum-rate corner's constraint. Already feasible parameters remain unchanged.

Preflight verifies a completed real edit against an independent optimizer, actual-work failure retention, a one-call cap, a wall cap, identity, infeasibility and maximum-corner cases. Failed or capped solves return their existing evidence with `qualified=false`. Returned candidate parameters alone do not indicate permission to deploy an edit.

`BOUND_AUDIT.json` demonstrates why the residual term matters: an unfinished inner point has raw Lagrangian `1.15164`, which exceeds the independent optimum `0.0304576`; its residual-adjusted lower bound remains valid. It also checks a point only `1e-14` above a lower bound is still treated as interior.

## Source identity and reproduction

`RESULTS_CPU3.json` and the original preflight retain their exact executed source identities. `executed_sources/` preserves those bytes. A later general hardening rounds the serialized gap outward too. Exact rational checks establish that all 19 original reported gap subtractions were already exact, so the original performance data and numerical conclusions are unchanged. The hardened solver has an additional real-edit check in `BOUND_AUDIT.json`.

Use a fresh source-only copy with the `continuous_rate` sibling present, because evidence files are not overwritten:

```bash
python check_edit.py
python experiment.py
python check_bounds.py
python summarize.py
```

`SUMMARY_CPU3.json` contains every paired comparison. The original experiment contains all candidates, costs, attempts, interval ranges and continuum checks. This is a three-parameter semantic edit of one stationary-rate operator; it does not replace multilayer credit assignment, preserve arbitrary neural behavior, or establish a foundation-model training advantage.
