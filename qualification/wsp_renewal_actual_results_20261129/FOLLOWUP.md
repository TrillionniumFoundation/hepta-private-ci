# Follow-up: fixed Belief proof and Q147 eligibility ablation

This follows the immutable original [five-parent report](README.md). The two new executions used its same historical GEN worlds and no new model selection data.

## Fixed Belief candidates: exact causal verification completed

All five original, byte-pinned R2 B heads passed the separately frozen verification in [FIXED_B_EXACT.json](FIXED_B_EXACT.json). All 160 complete graphs passed the exact stored-DAG checks. Original F64 means and worst-world values replayed exactly, and all five original represented-radius checks passed.

At every node, candidate occupancy is no greater than old occupancy. In each parent, exactly the previously sealed terminal intervention changes an action with positive old occupancy; every other such action is preserved. The full exact initial gain equals old target occupancy times the terminal advantage, which is positive. Changes at old-unreachable nodes remain permitted and are not reinterpreted as all-state improvements.

The distinction is observed, not merely hypothetical: fit53's selected world40 has an old-unreachable negative-advantage node33. Its exact advantage is -225179981368525/18014398509481984, while reached negative-advantage nodes remain zero and the initial absorption identity is strictly positive. The all-state monotone-policy theorem does not apply to that world.

This adds 320 original head/DP evaluations over 144,748 rows, 480 exact DPs, 480 exact occupancy passes and 2.7168285 CPU seconds. It creates zero new candidate, gradient, training step or world. It supplements R2's original F64 check rather than rewriting its verification scope.

## Q147 V2: the target filter fixes one issue, but the strict repair count stays 3/5

The single change required exact preserved-path gain > 32 times the original mean gate before applying the existing minimum-norm target ranking. It filtered 37 of 1,011 reachable positive-advantage targets. All constraints, margins, radius, 64-sweep cap and acceptance gates stayed fixed.

| Fit | Safe-QP mean change | Worst world | Original GEN gate | Exact all-graph/path repair |
|---:|---:|---:|:---:|:---:|
| 11 | +0.001191631950 | 0 | Pass | Pass |
| 23 | -0.004695776940 | -0.183873586959 | Fail | Fail |
| 37 | +0.000034888859 | 0 | Pass | Pass |
| 53 | +0.001862919287 | 0 | Pass | Fail |
| 71 | +0.000158068939 | 0 | Pass | Pass |

[Q147_V2.json](Q147_V2.json) retains full numeric values, same-target local controls, all work counters and private-artifact digests. The original GEN count is 4/5; the strict certificate count remains 3/5, on fits 11, 37 and 71. A deployment rule requiring the strict certificate must retain KEEP on both 23 and 53. No hybrid or changed gate is inferred from the 4/5 number.

Fit 23 now targets a useful old-policy advantage, but after 64 sweeps its largest halfspace violation is 0.00024553754448092475. Fit 53 also exhausts 64 sweeps, with violation 0.0000019886095257659825. Fit 53 has positive initial GEN utility but fails all-node protection; this is not a strict repair.

The exact recorded-halfspace dual lower bounds are far below the original ball's objective bound on every parent, and all five exclusion booleans are false. They do not establish infeasibility of the sufficient constraint sets, much less impossibility of the Q147 or joint 196-coordinate model family. Fit 23's negative numerical gap uses an infeasible primal iterate and is not a convergence certificate. Fit 53's small numerical gap also cannot replace its failed primal and actual-action checks.

The new targets expose the remaining solver/representation-coupling question rather than resolving it. The next solver experiment, if undertaken, must separately freeze a bounded method such as a rank-revealing active-set projection. It cannot silently add sweeps or repair these recorded candidates.

V2 costs 9.354305338 CPU seconds, 3,234,897 coordinate visits, 216 complete sweeps, 480 original F64 readout/DP calls, and 800 exact DPs including the 160 planning DPs. No new world or neural BP was used. The baseline-comparison design must count each parent's entire planning and two-candidate validation cost, not label it isolated solver time.

## Precision correction to the public aggregates

Independent comparison against the original private JSON found four worst-world values in the initial public aggregate had been abbreviated in a message by one or a few ULPs. They are now restored to the exact source F64 values: fit11 R2 Q and reverse-B, fit37 R2 Q, and fit11 Q147 V1 local control. No gate or conclusion changes. Original artifact SHA256 digests and frozen protocols are unchanged.

The bank single-node field previously named `exact_gain_as_float` actually held the source F64 product of occupancy and advantage. It is renamed `source_f64_effect`. Full exact numerator/denominator witnesses remain in the bound private world certificates; a display product is not substituted for the rational value.

These are posthoc verifications and new GEN development, not fresh-world superiority tests. In particular, the R2 5/5 GEN result is not comparable as a success rate to the older #6984 PGD result on different IID/OOD confirmation worlds.
