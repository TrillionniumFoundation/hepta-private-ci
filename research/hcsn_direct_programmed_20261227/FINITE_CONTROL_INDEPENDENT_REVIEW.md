# Independent review of the finite control operator

Reviewed source: `tools/hcsn/direct_programmed_stem_20261227/finite_control.py`, SHA256 **7aa8df10b5d02e11ca03069d5fab681f5206a9f7025061c691ca92cd9c6ba6c2**. The source remained unchanged during the independent numerical checks. This review used NumPy/SciPy on CPU and did not mutate the implementation, dense stem, GPU jobs, or production runtime.

## Verdict and exact scope

The finite compiler correctly implements exhaustive policy-tree backup for its declared two-state, two-action, two-observation model. Belief, Value, Decision and Planner now have a concrete small model with state-dependent semantics, rather than being names attached to arbitrary output columns. They remain **advisory operators under a chosen synthetic law**. They are not integrated into the 0.1B/0.5B/1B dense body and do not authorize CellOwner effects or establish general NDU optimality.

The seventeen literal scalar slots are four transition-rate parameters, two durations, four emission probabilities, four gross-utility entries, two action costs, and one discount rate. Stochastic row constraints reduce their independent degrees of freedom; compiled alpha entries are derived numbers, not additional independently learned facts. No fitting or optimizer is used.

## Timing, units and backup

Each action pays `gross_utility[a,s] - cost[a]` at the **pre-transition decision state**, then evolves the declared renewal generator for the action's duration, emits an observation from the new state, and discounts continuation by `exp(-rho * duration[a])`. Horizon counts decisions, not a fixed physical wall-time budget. The authored immediate utility is not an inferred event count or an observed real-task reward.

With row-state transition T, emission E and branch child vectors, the implemented backup is:

`alpha(s) = R[a,s] + discount[a] * sum_o sum_sprime T[a,s,sprime] E[sprime,o] child[o,sprime]`.

The array orientations at the compiler's two branch matrix products implement this expression. Bayes uses `(belief @ T[a]) * E[:, observation]`, followed by division by its likelihood. An observation of exactly zero likelihood raises an error; no posterior is invented. In expectation calculations that branch contributes zero and needs no posterior. A policy tree may still contain an unreachable branch, since exhaustive enumeration includes every observation-contingent tree.

The fixed legal action set is exactly `hold` and `emit`. Every compiled tree node uses that set and unknown action names reject. There is **no state-dependent legal-action mask, execution permit, or deployment safety constraint**. Those would require a new admitted model/runtime contract.

## Completeness and deterministic decisions

The compiler retains every policy tree without numerical pruning. Its count recurrence is `N0=1; Nh=2*(N[h-1])²`, giving **1, 2, 8, 128, 32,768** at depths zero through four. It refuses horizons beyond four. Enumeration orders the root action first, then child-zero index, then child-one index. `np.argmax` chooses the first exact floating-point maximum. No approximate tie interval is promoted to exact equality.

The selected alpha vector, reported immediate action and decoded conditional tree use the same row index. Horizon zero returns zero utility with no action and a terminal tree. Numeric optimality here means exhaustive maximization over this declared finite tree class in floating-point arithmetic, not an exact-real theorem about unknown environments.

## Independent numerical checks

The independent reference computed transition matrices with `scipy.linalg.expm` and used a separately written scalar Bayes/Bellman recursion. It did not call the compiler's prediction, Bayes update or backup functions to obtain reference values.

| Check | Observed result |
|---|---:|
| Transition matrix vs independent expm | max error **5.551115123125783e-17** |
| Eleven beliefs at each horizon 0,1,2,3 | **44** independent value/action comparisons |
| Maximum value error over those 44 cases | **4.440892098500626e-16** |
| Root action mismatches | **0** |
| Horizon-four policy count | **32,768**, complete recurrence above |
| Horizon-four values at ready probability 0, 0.5, 1 | max error **1.1102230246251565e-16** |
| Impossible observation posterior | Rejected |
| Unknown action name | Rejected |
| Cost-only generation edit | All six protected tensor groups byte-identical |
| Original generation after edit | Original numeric digest unchanged |
| Numeric save/load restoration | Exact numeric digest equality |

The protected groups are rates, duration, generator, transition, emission and gross utility. Recompilation changes objective-dependent alpha vectors as expected. Restoring the original generation is distinct from proving that a modified objective improves an external task.

## Findings fixed before qualification freeze

1. **Derived overflow:** finite but very large literal rewards could originally produce nonfinite alpha tables. The author added derived-tensor and each-backup finite checks. The independently executed `gross_utility = 1e308`, horizon-four counterexample now rejects instead of returning an infinite Value.

2. **Loader semantic integrity:** the original loader only checked numeric hashes. The author added fixed state/action/observation/unit/tie/source-contract checks and reconstructs the entire finite compilation from saved literal inputs, comparing all derived tables and policy counts. A manifest relabeling its legal actions as an unadmitted action now rejects. This also checks expected shapes and action/child indices through exact table reconstruction.

Loading therefore performs CPU recompilation as part of validation; it is not zero-work deserialization. The loader's reconstruction check is functional integrity, not independent task-quality evidence. Source hashes bind the implementation but are not an execution-authority token.

## Interpretation for the stem

This operator addresses a real narrow gap in the earlier protected affine rules: the policy/value can depend on a recursively updated belief and on future observations. The appropriate comparison is with an explicit state-reset or latest-observation-only policy **under the same declared law**, retaining the direct analytic planner as a baseline. The author's separate qualification harness should supply the exact observed comparison; this review does not invent its outcome or claim that a large dense body caused it.

Production belief sources, authenticated observations, scope-separated state, realistic utility/risk laws, changing legal actions, independently measured task benefit and native CellOwner adoption remain separate work. The operator's metadata correctly records no training, no effect authority, no production adoption, no dense-stem integration and no foundation-capability claim.
