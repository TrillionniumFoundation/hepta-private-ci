# Exact-JVP direction repair: numerically valid, still below the quality gate

The corrected derivative-assisted compiler reduces mean target-class held NLL by .091003, but every parent remains below the required .10 improvement. Its final F32 weights pass the exact radius check. The statistics-only shared-LDA compiler improves target NLL by .023563 and also passes 0/3 quality gates. Stronger BP128 remains 2/3 on the same internal historical checks.

The original parent already saw all 72 labels. Raw `new` means target classes 0–35; `old` means retained classes 36–71. This is historical exploratory reuse, with no fresh actor cohort or production promotion.

| Method | Task derivatives | Target held NLL | Retained held NLL | Overall held NLL | Joint gate |
|---|---|---:|---:|---:|---:|
| Parent | — | 2.832096 | 3.247440 | 3.014264 | — |
| Shared LDA directions plus secants | None; supervised statistics and forward fitting | 2.808533 | 3.255814 | 3.004709 | 0/3 |
| One gradient plus exact JVP/Fisher | One analytic gradient and 16 JVPs per parent | 2.741092 | 3.306021 | 2.988868 | 0/3 |
| Reused full-head BP128 | Prior 128 optimizer updates per parent | 2.699683 | 3.318779 | 2.971217 | 2/3 |
| Reused joint-label BP128 | Prior 128 optimizer updates per parent | 2.771607 | 3.112754 | 2.921233 | 0/3 |

The first method is gradient-free with respect to the task objective, but still uses labels, class statistics, solves, and model feedback. The second is not gradient-free or training-data-free. Replacing an optimizer loop with analytic derivatives and a local quadratic solve does not change that classification.

## What was amended after the preserved failure

The original round-3 numerical rejection remains recorded in `ROUND3_FAILURE.md`. The new protocol replaces only the derivative-assisted arm's secant Jacobian with the exact original-graph two-sided JVP. Its 32 finite probes are retained, unchanged, for diagnosis and cost accounting. The shared-LDA arm, radius, four development choices, and quality thresholds are unchanged. A new protocol and all-parent seal precede this version's held replay.

| Parent | Original probe epsilon | Secant task-gradient error | Secant full-J error | Exact-JVP task-gradient error |
|---|---:|---:|---:|---:|
| 137 | .186536 | 1.9358% | 1.3074% | 6.09e-15 |
| 311 | .187600 | .9887% | .7745% | 7.79e-15 |
| 557 | .187944 | .5264% | 1.0532% | 9.88e-15 |

The maximum projected-embedding perturbations are 20.78%, 17.58%, and 20.76% respectively. The global 2%-of-parent-norm step can be large in task-sensitive normalized directions. Exact JVPs fix this numerical defect without changing epsilon or acceptance tolerance.

## Quality and local constraints

The Fisher method passes development on all parents but held on none. Held target NLL reductions are .095517, .085107, and .092386, so all remain FAIL. Mean retained top-1 changes by -.005797 and retained NLL by +.058580, inside the protection bounds. The intended task improvement is the remaining failing gate.

Its local old-KL constraint is active at .01 for all three parents; the weight-radius constraint is inactive. Selected norm ratios are .096423, .136047, and .085104. Radius expansion therefore does not address this local optimum. The local target NLL predictions are -.136846, -.141397, and -.105846; the complete training graph produces -.140259, -.141919, and -.108842. Numerical and local-model accuracy do not eliminate the actor generalization gap.

The exact solver stationarity residuals are at most 1.11e-16. This supports the local SPD quadratic calculation; it is not a certificate of globally optimal weights, nonlinear retention, or NDU optimality.

The Fisher-minus-BP128 target held NLL difference is +.041409, with exploratory actor-bootstrap interval [.030123,.052165]. Its overall NLL difference is +.017651 [.009203,.026077]. These intervals average the same three parent seeds over the same 16 historical actors, are uncorrected for repeated exploration, and do not create a fresh confirmation.

## Exact F32 radius defect is closed for the new candidates

All six new selected heads pass exact dyadic radius admission after serialization. LDA parents 137 and 311 each require one deterministic inward correction; their final norm ratios are .1999998092 and .1999998093. LDA parent 557 is .1999999999974 and needs no correction. Each check binds the final F32 byte SHA, not a pre-rounding float64 proposal.

The original round-2 boundary-overflow candidates remain unchanged and inadmissible. Their quality scores are retained for scientific comparison, not admitted runtime execution. The new successful admission does not retroactively repair old artifacts.

## A training-only comparison of retention budgets

After this result, `audit_train_retention.py` reads only training features and already sealed heads. The actual BP source objective is `target CE + 1.0 * old KL + .001 * ||delta||^2`; there is no factor of 10 in this implementation.

| Parent | BP actual teacher KL | BP parent-point Fisher KL | V3B actual teacher KL | V3B Fisher KL |
|---|---:|---:|---:|---:|
| 137 | .014354 | .009864 | .010371 | .010000 |
| 311 | .015352 | .010866 | .010264 | .010000 |
| 557 | .012478 | .009671 | .010481 | .010000 |

BP's actual teacher divergence is 25–54% above .01, while its local quadratic budget is already close to .01. A simple claim that the direct method received a grossly smaller Fisher budget is not supported. BP training target NLL gains are .225944, .231772, and .167165; the corresponding parent-point quadratic predictions are only .167527, .178111, and .129214. BP reaches directions and nonlinear effects not captured by this one local 16-direction approximation.

The remaining well-defined control is the exact local form of the actual BP objective, using `Fnew + Fold + .002I` with the same norm ball and no extra KL ellipsoid. This can test whether the additional hard KL constraint is responsible without choosing a new multiplier from held results. Any future BP-derived budget would be a BP-informed diagnosis and must include prior training costs.

## Execution and cumulative accounting

This version took 5.909s to fit and seal all candidates, then 1.039s for separate held replay. Shared-LDA per-parent windows are .708/.590/.587s; exact-JVP/Fisher windows are 1.313/1.125/1.102s. There are 192 finite training probes, three explicit head-gradient evaluations, 48 analytic JVPs, and zero new BP optimizer updates. This does not mean that the parent checkpoints, comparison heads, or entire workflow required zero training.

Across the two original fitting rounds, 1,920 actual BP optimizer updates were executed. Including their read-only diagnostics, the failed version, its failure diagnosis, and this corrected version, the running total is 768 finite training probes, eight additional full analytic head-gradient evaluations outside BP, and 118 analytic JVPs. The final 6 JVPs and 9 full training score calls come from the budget audit, which took .434s. Numerical toy checks are separate from real-checkpoint counts. The failed fit's wall duration and the round-2 training-diagnosis wall duration were not captured, so no complete total-time claim is made.

All costs are for the cached shared head on single-threaded CPU. No full encoder, fresh cloud training, or trader return evaluation ran here. Quality is not matched to BP; a small compilation time is therefore not an equal-quality speedup result.

Protocol SHA-256: `9a61655eef0feec71fa128757e16ddf9881c78d88972840de42b2f36a4058051`. Selection SHA-256: `9b37be661bd16aa42351f5a3d52f199afd49dc51b61ce4ecccfe4b042915fb7a`. Selected-head archive SHA-256: `856820bd309184a4b1ba16406f70ca3a8bf5d6863078ed2be7609074d16b5d1e`.

For reproduction, run `round3b.py fit --inputs /path/to/parents --baselines /path/to/round2/raw --output /tmp/round3b`, followed by `round3b.py confirm --inputs /path/to/parents --output /tmp/round3b` in a separate process, with the same single-threaded BLAS environment used in earlier rounds. The exact raw prior baseline archive and selection hashes are pinned by the protocol. The source, protocol, compact aggregate results, admission checks, failure history, and raw byte manifests are published together; large selected arrays remain separate evidence.
