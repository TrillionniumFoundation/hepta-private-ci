# Independent verification of the fixed cost-objective diagnostic

All four retained worlds passed an independent exact-rational reimplementation. The checker imports neither the producer diagnostic nor its prior vertex-enumeration auditor. It uses sorted greedy allocation of remaining probability mass over a simplex box, then computes Bellman values iteratively in descending tick order.

## Scope and result

The producer compares linear terminal reward minus accumulated Q32 fees with the same utility clipped below at -1. Both comparisons have the same graph, legal actions, decoder, probability bands, Q32 fees and unit discount. This isolates clipping; it does not reconstruct every floating-point rounding detail of the historical teacher.

| Law / world | All-seed contexts | Root lower-positive contexts | Root objective mismatches | Root cost aliases | All-seed cost aliases |
|---|---:|---:|---:|---:|---:|
| Stored normalized / IID | 3010 | 507 | 5 | 0 | 0 |
| Stored normalized / OOD | 2209 | 350 | 0 | 0 | 0 |
| Fixed reference / IID | 3010 | 507 | 6 | 0 | 0 |
| Fixed reference / OOD | 2209 | 350 | 1 | 0 | 1 |

The sole all-seed alias is outside the relevant pair of root-reachable contexts. It is not evidence that the original encoder lacks accumulated charges. The native feature vector already includes State.charges at index 3. Holding one native row's scores fixed while varying the diagnostic's extra cost argument is a separate counterfactual domain.

The upper-support root set is a conservative superset, not a certificate that every listed path is jointly feasible under one common law. A lower-positive path is robustly possible under its legal action sequence; distinct paths may require different policies. Neither set claims that the actual candidate visits every context.

No positive-support alias paths exist in the root-domain output, because there are zero root aliases. The verifier reports zero such path witnesses checked. It separately recomputes both complete root-reachability sets and all their context memberships.

## What was verified

The single check covered 10,438 cost contexts, 77,092 action-interval comparisons, 3,168 native argmax checks, every graph digest and exact Q32 fee conversion, all four complete context closures, all strict unique-action gaps, objective mismatches, fixed-row alias witnesses, root values, native baseline bindings, and encoded-charge/Q32 differences. Every retained table interval and every reported count matched.

The greedy extrema algorithm starts at all probability lower bounds and allocates the remaining mass to children in increasing value order for a minimum, decreasing order for a maximum. An exchange argument proves these are the simplex-box extrema. This is independent of the producer's vertex enumeration. Interval Bellman maxima remain enclosures; they do not assume one environment attains every endpoint.

Ten deterministic controls passed, including active probability bounds, three branches, a forced-zero edge with a positive marginal upper bound, infeasible probability boxes, clipping, a true tie and overlapping intervals.

## Identity and timing

Producer seal: f9245ebec05330c59d43648732c77768058445bba4f0fa92ba15ee96e3957785.
Producer result: 69d673edc94c64c2741971e90e9ad11a27860a5e4c5781791be2b51f5c26050d.
Reviewer seal: c07a4c4de83c29c898af3a8ddac223bed01fa8c6de948844ae6fb4f827ef9b1c.
Reviewer result: e455317263c073b27418dc3fd31e1e8f501e63924d1b957b8274f068f192a3d1.

The algorithm was chosen before the producer's summary message. The aggregate outcome counts arrived before this checker source was sealed; that is disclosed in PLAN and SEAL. Full tables were first read after sealing. This is not described as a result-blind review.

The checker completed in 2.1287 seconds wall / 2.1208 seconds CPU with peak RSS 71,848 KiB. The supervising process measured 2.2061 seconds wall. It made zero native/model calls, new worlds or solver calls. The producer's original artifacts were read without alteration.

Run verify_all_actions.py with --producer-root pointing to the original diagnostic directory to verify its existing, pinned result. The supplied script creates RESULT.json only if absent, preserving the single retained execution. Existing-input verification is distinct from a new model-quality experiment.
