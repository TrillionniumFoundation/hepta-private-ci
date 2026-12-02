# A finite minimality study after a verified public repair

This follow-up does not revise the completed twelve-word result. Its complete candidate family is frozen before execution: every subset of the six changes W1[row,14]=-2 to -1, for rows 2,6,7,8,9,17. Column15 and every other parameter are retained. A mask's bit order follows that row order. Selection first requires all four three-job properties (two decoders times two reserves) to have initial probability one and nonnegative differences at every state against the original best. Among passing masks the selected member has the fewest changes, with the smallest numerical mask breaking ties. Any minimum is restricted to this 64-member family.

## Exact separation of row effects

Write a_r for the original second-layer preactivation and h14=ReLU(j-1). An edited row has preactivation a_r+h14, so its hidden-output change is d_r=ReLU(a_r+h14)-ReLU(a_r)>=0. Different rows do not feed one another. The final layer is affine, hence for subset S,

z_S=z_baseline+sum(r in S) d_r W2[:,r].

This equality covers interactions without evaluating 64 independent native networks. All stored baseline coefficients are checked to be integers. Absolute coefficient sums in the edited second-layer rows cannot exceed the baseline bound because |-1|<|-2|. Their nonnegative activations are bounded coordinatewise by the all-six member. The final-layer absolute sum bound is therefore |W2| h_all_six+|b2|. Each bound must be below 2^24 on every declared input. With integer products and partial sums in that range, F32 arithmetic represents the numerical logit exactly. Integer intermediate arrays are themselves bounded far below int64 overflow.

The proof concerns numerical logits and the declared argmax rules, which do not distinguish positive and negative zero. It does not claim native signed-zero equality for models that are not executed. Six singleton models and the selected member are checked through the original pinned BCNetwork body, one state at a time, including every F32 output word. If selection chooses a singleton its already verified cache is reused. The cap is seven times16,496=115,472 actual native calls, rather than64 times16,496=1,055,744. Algebraic logit construction and exact value computations remain real work and are separately counted and timed.

## Boundary and retention domains

For three-job non-goal states j<=2, h15=ReLU(j-2)=0. Consequently the all-six column14 edit agrees with the prior twelve-word edit at every non-goal decision state. Goal-state logits at j=3 may differ and are not asserted equal. Goal states are absorbing for the reachability property.

For two-job non-goal states j<=1, h14=0. Every one of the64 subsets therefore retains the original numerical policy at every state where a decision can affect the property. The original complete exact value certificates establish the unchanged two-job values.

## Independent least-solution certificate

The new checker reads the original actual native cache and all32 saved rational value vectors. It re-enumerates each graph directly from the pinned restricted PRISM interpreter and checks the complete state domain. It does not call the original value solver.

For each model/decoder/property, goals are absorbing with value one. Unsafe non-goals and closed non-goal boundaries have value zero. Remaining states must satisfy exact rational Bellman equations. Reverse reachability is computed using only the valid property graph: unsafe states have no outgoing edges, and goal priority is retained. Every state without a positive-probability path to a goal must have value zero.

On the remaining finite non-goal set no closed recurrent class can avoid the goals: such a class would have no path to a goal, contradicting its membership. That restriction is transient, making its Bellman solution unique. Combined with zero on the complement this certifies the least reachability solution, including non-goal cycles. This independently structured check is also applied to every one of the256 newly solved subset/property cases.

## Execution and interpretation

One new bounded job performs the original certificate audit, integer circuit analysis, six singleton native checks, all64 full-state comparisons and certificates, and the selected native check and full inverse restoration. Every failed subset and every value vector is retained. Sources, old inputs/outputs,135 native files and five core file checks are bound before and after execution. The job uses one CPU,2 GiB,600 seconds outer limit and560 seconds cooperative limit; these are caps, not reported actual costs. No new private or final worlds, optimizer steps, external LLM requests, architecture changes or serving-pointer changes occur.

The original work's cost remains incurred. This is a finite causal/minimality ablation of a structured public repair, not a matched comparison with gradient training, an unbounded-counter theorem, or evidence of live trading returns. The process stops and preserves prefixes if the declared budget, identity, numerical or certificate gate fails; it does not enlarge the search.

## Source staging revision

The v1 source-only staging request returned an UNKNOWN launch outcome. Its original identity is retained and never resubmitted; a bounded directory search observed no completed format receipt at that time, which is not proof of no remote effect. Version2 adds durable progress snapshots every1,024 native completions and at each model/case boundary, and uses an isolated source directory with stdin-based staging. Neither staging program contains model execution. The frozen science job remains a separate, not-yet-started operation.
