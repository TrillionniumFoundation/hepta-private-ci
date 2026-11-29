# Function protection, reachable repairs, and the remaining direction defect

## Result

Throughout the source and raw result keys, `new` means the **target classes 0–35**, and `old` means the **retained classes 36–71**. The parent already trained on all 72 classes. This study repairs recognition on designated classes; it does not install previously unseen classes. All development/held gates below are internal historical-cohort checks, not fresh production acceptance.

Changing from exact text-vector protection to old-task response protection did not close the direct-edit quality gap. With an equal .20 parent-norm radius, full-space secants improve mean held new NLL by .042391; text-null secants improve it by .043192. Both fail the original .10 improvement gate on all three parents. The main first-to-second-round gain comes from using the allowed radius, not from releasing the text nullspace.

The corrected full-head BP comparator passes both development and held gates on seeds 137 and 311. Thus a useful repair is reachable through the existing head. It is incorrect to attribute this shared-head failure to an absent graph path. This statement is separate from the documented temporal unreachability of the older six-tick SmallHCSN graph.

| Selected method, round 2 | Held new NLL | Held old NLL | Held all NLL | Joint passes |
|---|---:|---:|---:|---:|
| Parent | 2.832096 | 3.247440 | 3.014264 | — |
| Full directions, raw fitted amplitude | 2.830144 | 3.247852 | 3.013349 | 0/3 |
| Full directions, equal radius | 2.789704 | 3.260838 | 2.996342 | 0/3 |
| Text-null directions, equal radius | 2.788903 | 3.266925 | 2.998562 | 0/3 |
| Without old-response penalty | 2.788143 | 3.262322 | 2.996116 | 0/3 |
| Wrong residual target | 2.799642 | 3.237552 | 2.991708 | 0/3 |
| Frozen embedding-target delta | 2.811454 | 3.233394 | 2.996515 | 0/3 |
| Random full-head delta | 2.827047 | 3.246761 | 3.011132 | 0/3 |
| BP, same 16 directions, 128 updates | 2.800891 | 3.255165 | 3.000134 | 0/3 |
| BP, full head, 128 updates | 2.699683 | 3.318779 | 2.971217 | 2/3 |
| BP, full head, measured optimizer prefix | 2.708049 | 3.342102 | 2.986142 | 0/3 |
| BP, full head, true labels on both groups | 2.771607 | 3.112754 | 2.921233 | 0/3 |

The joint-label comparator improves overall NLL most but does not meet the designated new-task improvement on all seeds. It uses additional old-label supervision; it is a different objective, not a cost-free improvement over old-output protection.

The seed-557 full-head BP edit improves held new NLL by .099526, below .10. It is recorded as FAIL without rounding into a pass. Seed 137 passes with old top-1 loss .019130, close to the .02 boundary. The observed 2/3 success is not a robustness certificate.

## What was fixed between rounds

Round 2 forms 16 rank-one directions from a full 96 by 256 supervised embedding-target ridge solution. All scores include both `XW` and `TW`. It compares raw and radius-normalized deltas, a recomputed nullspace control, a missing-protection control, a wrong-residual control, a frozen embedding target, and a matched-radius random direction.

Each BP terminal head and its measured optimization prefix receive the same four development candidates: KEEP and .25, .5, 1 times its delta. This repairs the first round's weaker step-snapshot comparison. No held result chooses a scale or changes the protocol. All chosen actual F32 heads are sealed together before the second-round held process runs.

The fixed quality gate is unchanged: new NLL improvement at least .10, old NLL increase at most .10, and old top-1 loss at most .02, on both development and held data. The three checkpoints and historical actors are the same as round 1. This remains exploratory reuse.

## Why the controls matter

Correct residual labels outperform corrupted residual labels on new held NLL by .009938, with exploratory actor-bootstrap 95% interval [-.016973, -.002640] for correct minus wrong. This is evidence of some target specificity, but it is much smaller than the required quality improvement. The wrong residual arm retains the correctly supervised direction basis, and both residuals contain the common `-2 parent_probability` term; it is not a fully label-independent control. Correct/wrong projected right-hand-side cosines are .599, .791, and .562.

Removing the old-response penalty improves new NLL by another .001562 and harms old NLL by .001484. The protected/unprotected raw direction cosines are .989, .979, and .990. Thus this penalty makes a small local tradeoff; the results do not establish effective global protection. Exact held retention is still evaluated independently.

Full versus nullspace equal-radius new-NLL difference is +.000801, interval [-.008119, .008793]. The interval includes zero. The full-space edit does not show a measured benefit from changing the text branch under this particular direction generator. This does not imply that arbitrary text changes are useless.

## The train-only diagnosis identifies a direction mismatch

After round 2, a read-only diagnostic compares its proposed basis with the exact two-sided new-task CE gradient at the parent. It does not fit another head, read held arrays, or alter any selection.

| Parent | Gradient energy in full embedding-SVD16 | In text-null embedding-SVD16 | In gradient's own SVD16 |
|---|---:|---:|---:|
| 137 | .1437% | .2788% | 99.9744% |
| 311 | .3189% | .2783% | 99.9816% |
| 557 | .3899% | .2343% | 99.9608% |

The basis almost entirely misses the local task descent directions. More optimizer steps within that same subspace cannot recover omitted directions. This is a local gradient projection fact, not a proof that every nonlinear path within the subspace is futile. It motivates a prospectively fixed new direction rule, rather than selecting another penalty from the reused held results.

The first-round forward secants were already numerically faithful: relative Jacobian errors against analytic JVP were 5.2e-5 to 6.4e-5; selected nonlinear-response errors were .0035 to .0046. F32 text-null leakage was below 6.6e-8. The linear system's arithmetic is not the primary explanation for its poor task effect.

Only 1.75%, 2.53%, and 3.95% of cached AV feature energy lies in the exact text nullspace. Yet the equal-radius control shows that this restriction alone does not explain round 2. The true task derivative and the embedding-target derivative must be distinguished.

## Temperature is not an existing checkpoint scalar

Restricted numeric inspection of all three actual `parent.pt` files finds 126 tensors and 813,139 total state scalars including fixed buffers. The registered scalar is `law.kappa`; there is no `logit_scale`, temperature, or beta tensor. `out.1.weight` is exactly the transpose of the cached head. The source hardcodes the multiplier 12 in the contrastive score graph.

Scaling W uniformly leaves normalized scores unchanged. Moreover, for any nonzero projected t, `score_W(t,t)=12` for every W. An exact global temperature factor b other than 1 would demand `score_W(t,t)=12b`, a contradiction. This proves a global functional temperature change is outside this head-only function family. It does not rule out approximating temperature on a finite AV cohort.

The first-round selected logit deltas have only .53%, 1.10%, and 2.70% of squared energy in the common temperature direction. Its small benefit is not adequately explained by simple temperature smoothing. An explicit graph/configuration change or external calibrator must be labeled as such, not reported as editing a nonexistent checkpoint scalar.

## Six requested mechanisms: profile-specific mapping

The following facts apply to the earlier source-bound SmallHCSN six-tick profile, not to every Hepta model and not to the separate 731k HCSN shared-head experiment.

| Mechanism | Actual schema and path | Consequence for a weight editor |
|---|---|---|
| State representation | Full spatial probability, refractory state, signed mass, and boundary; only the previous centered boundary is communicated. | State can contain information without an output path. Odd-tick raw inputs cannot affect the original receiver score. A new route is a graph intervention. |
| First-Passage / Reset | Killed semigroup, repeated-reset generator, conservative remap, three-stage refractory delay. Absolute reset positions are protected F64 buffers. | No learned reset head exists here. Editing drift/cost requires the admitted tensor scope and exact physical/endpoint checks. |
| Call / Put | Two input alternatives and two classifier logits share one body. | Two logits do not establish directional option-event channels or a financial payoff law. |
| Belief | Physical population probability and signed mass; no observation likelihood or latent-regime posterior tensor. | Missing belief state cannot be repaired by renaming the physical mass. A state/observation contract is required. |
| Continuation Q | Local frozen resolvent `(rho I-G)^-1 r`. | This is a physical reward feature, not learned task action value; local QVI optimality is not a global task-return certificate. |
| NDU control | No learned NDU tensor in this artifact. | A global goal, retained tasks, compute/risk costs, and KEEP/rollback are external requirements. A surrogate decrease cannot certify global optimality. |

The old profile has 330 parameter scalars and 208 buffer scalars. Under its original fixed graph, 192 parameter scalars are structurally inactive for the receiver score: 144 recurrent, 40 sender-mark, and eight raw-boundary values. The remaining 138 are only potentially connected; connection does not imply identifiability or useful sensitivity.

The underlying audit binds SmallHCSN parent source `bc4912ea657864d33b36a57da0b50eb35bee90af` and HeptaRuntime source `ea22a98ca65be8644923a3d5b57069174384dbc3`. `SMALLHCSN_SCHEMA_AUDIT.json` records source hashes, semantic requirements, and the original inventory hash without publishing its numeric tensors.

A correct transaction identity includes weight bytes, graph, route, evaluator, input, and initial/live phase. Equal weight bytes do not restore a changed graph. The existing six-tick evaluator resets each batch; it does not certify restoration of persistent live trader state.

## Latest research evidence checked

The upstream [transport GGN study, PR 7326](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7326), pinned at `ce1e327e74d148d876d3ad6d2276eac7cfed2e7e`, reports 17/18 joint gates for transport GGN64 versus 18/18 for BP32/BP64. Seed 137 stage 5 loses 11/504 retained development correct decisions, beyond the 2pp allowance. Fresh-process medians are 13.879872s, 10.235189s, and 21.170845s respectively. It does not establish a matched-quality FP32 speedup.

[Adaptive Beta retention, PR 7314](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7314), pinned at `ebf4904448a37853aafc5533763170983f2dca21`, has 11/18 joint passes versus fixed Beta 14/18, RLS 9/18, and BP 18/18. Development repair does not imply held retention. These prior six-stage edits use within-six-emotion label permutations; the present experiments intentionally retain the original labels.

[The WikiText2 gradient-free writer, PR 7280](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7280), pinned at `76b1f4f2d8f3852bdffa66ee3d7bf864e11583fd`, reports PPL 716–734 versus BP 392–401. It is evidence against a present general BP replacement, while leaving bounded analytic edits worth testing.

The population-observability audit at `1efa449caed9a502bc911d81c4d5e59c15ebc2d7`, path `qualification/hcsn_population_observability_20261127/README.md`, exhibits different positive finite populations with equal retained moments and different future first-passage outputs. For specified finite grids, extra readout count is `rank([A;W])-rank(A)`. These are explicit finite-state observability results, not a universal guarantee for continuous populations.

## Exact F32 radius admission discovered after sealing

The native runtime subsequently checked the selected round-2 F32 bytes against the hard radius. The three `full_radius` norm ratios are .2000000000402269, .2000000001143838, and .2000000002402999. All exceed .20, despite the F64 proposals being normalized to the boundary. Exact dyadic integer verification (`25 * squared_delta <= squared_parent`) independently confirms these failures. A strict runtime must reject them before mutation or evaluation. The original candidates and results remain unchanged; this is an additional admission failure, not a retroactive numerical tolerance or rewritten experiment. The three selected `bp_full_function` candidates have ratios approximately .10 and pass exact admission.

`EXACT_ADMISSION_V2.json` binds this diagnosis to the original selected-head archive. A subsequent protocol must check and, when necessary, deterministically move the represented F32 proposal inward before sealing its final bytes. Quality verification and byte admission are separate requirements.

## Accounting and remaining work

Round 2 fitting took 45.654s and held replay 1.765s on single-threaded CPU. It executed 192 full-training head probes (96 full-direction and 96 nullspace control), plus 1,152 actual BP updates. The later train-only diagnosis adds 96 probes and three explicit gradient evaluations, separately recorded. Primary direct windows were .566, .548, and .585s. Reusable feature caches omit full encoder inference; timing prefixes omit subsequent development selection. No end-to-end or cloud speedup is established.

Both rounds preserve their original immutable protocols and raw arrays. `RESULTS_V2.json` and `SELECTION_V2.json` are compact semantic copies; `RAW_MANIFEST_V2.json` records original byte hashes. `RESPONSE_DIAGNOSIS_V1.json`, `TRAIN_DIAGNOSIS_V2.json`, and `PARENT_GRAPH_INVENTORY.json` contain the associated diagnostics. `run_portable.py 2 fit/confirm` uses the same inputs and separate-process sequence as round 1.

The current supported conclusion is a localized direction/objective failure of the direct compiler, with stronger full-head BP demonstrating partial reachability. A new independent actor/task cohort, complete encoder replay, persistent live-state transactions, and actual trader return/risk evaluation remain outside this experiment. No current raw Laya quotes or pocket4 deployment changes are included.
