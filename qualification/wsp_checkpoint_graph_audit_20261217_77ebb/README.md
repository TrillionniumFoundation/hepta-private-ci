# Hepta Weight-Space Programming — actual checkpoints and policy-value validation

Research date: 2026-12-17 (America/New_York). This directory preserves the complete sequence of successful and failed edits, fixed protocols, actual model identities, and numerical evidence. Raw checkpoints, private state graphs, captured activations, candidate tensors, and broker-related source records remain in the separately saved private evidence archives.

[完整中文报告](REPORT_ZH.md)

## Current findings

1. Pocket4's resident trainer/evaluator services were alive at the observed times, but no gradient worker was running. The newest completed Laya PRICE+ACT adapter remained the November 4 artifact. The scheduler's next calendar eligibility is not evidence of actual training.
2. Current fresh-source failure was traced from execution catch-up rejection through gateway readiness and feed connection failure. The exact unchanged C++ catch-up function rejected the captured input in an isolated replay. Missing completion evidence does not establish an order's actual current status. No broker command, production journal edit, service restart, or live weight replacement was performed.
3. Actual ACT factor geometry places strong limits on selective editing under the current norm/retention rules. The analysis uses the current weight bytes with historical four-state inputs, and is not a new quality evaluation.
4. Fit53's CTMC/First-Passage/Reset implementation is numerically consistent with its stored transition tables. A mathematically identifiable scale freedom explains a redundant parameter direction. Its neural control heads nevertheless depend on already-paid costs that are irrelevant to the tested future-value task.
5. Removing that dependence changes one important READ decision and damages state value. A minimum-norm Q compensation repairs the old world's complete state set, but its preregistered test on new worlds fails generalization: 411 of 14,885 states and 3 of 32 roots decline under the independent law.
6. In the fresh-world eight-arm comparison, exact editing and 2,048-step projected gradient produce identical actions and all-state values. Their fitting kernels have different costs; this does not establish better model quality or total-pipeline speed.
7. Posthoc occupancy decomposition locates 73.4% of the joint exact candidate's negative root contributions in WAIT-to-READ switches. Terminal Belief sign errors cannot be fixed by changing only the 147 Continuation-Q coordinates.
8. The actual signed-Q32 scalar NDU recursion is monotone in continuation on its declared domain, including ties-to-even rounding and clipping. Applying this property to a complete control DAG still requires a common target and monotone branch aggregation. The legacy PRICE caller's Brier values also expose a mismatched historical Huber/return unit label; a separately versioned contract has passed Python/native/wire qualification in [HeptaTrader PR #543](https://github.com/TrillionniumFoundation/heptatrader/pull/543).

9. Joint Q147/Belief49 sufficient constraints failed in two successive frozen designs. Exact separation, Gordan and Farkas arguments identified contradictions in fixed witness choices; they do not prove every safe policy impossible.
10. The nearest-parent Belief QP satisfies all 5,290 original margin constraints and has an independently checked primal-dual gap of about 2.9681e-12. A subsequent frozen 2×2 Belief/witness ablation produced one unique candidate passing all 13,452 design states under both laws: zero declines, 304 improvements and 9 of 33 improved roots. Both successful cells have identical candidate bytes. The subsequent independently frozen Fresh128 experiment is complete and retains state/root regressions; its four primary tests did not pass.
11. The selected fixed-B/fixed-witness Q147 QP now has an independent exact feasibility check and gap bound of 8.2392e-10. This is not a joint-head or global-NDU optimum.
12. Finite ACT-only edits provably leave the current fixed-data PRICE-only numerical objective unchanged. A separate native cohort/Campaign/HIA research path completed synthetic edit, evaluation and restoration checks; its production and full-release boundaries remain explicit.

13. The second, separately frozen 128-world experiment covers 56,097 states and 392,679 original Actor calls. Complete repair has positive descriptive means but fails all four primary Hoeffding tests. A world has some state harm under either law in 45/64 IID and 32/64 OOD worlds.
14. Exact saved-value decomposition verifies 112,194 state identities and 256 root occupancy identities. The same nine worlds have harmed roots under both laws; their root actions are unchanged. Original posthoc stdout is preserved, and lost temporary detail was explicitly reconstructed from the original complete archive without new Actor calls or samples.
15. A strict-interval joint Belief/Q QCQP lowers head edit norm from 0.10591779846 to 0.07585931486, with an independently verified primal-dual gap upper bound of 1.68977e-11. It preserves the parent on the 33 design worlds but reduces root value relative to the previous repaired reference in two worlds. Lower edit norm is not a quality improvement.
16. Official WeightLoop source passes 18 tests and its published CPU feedback demo with actual weight write/reload. This does not reproduce the author's four scientific-data tasks or establish universal gradient-free optimization.

## Evidence map

| Directory | What it establishes |
|---|---|
| [live_checkpoint](live_checkpoint/) | Live source/model identity, tensor comparisons, parameter-count and training-lineage scope addenda |
| [source_readiness_cause](source_readiness_cause/) | Current data-source failure chain and exact offline C++ replay |
| [neuron_act_audit](neuron_act_audit/) | ACT reachability/retention bounds and historical Current100k analysis |
| [fit53](fit53/) | Static math, real checkpoint interventions, full-forward experiments, failures, protocols and source pins |
| [fit53/fresh_results](fit53/fresh_results/) | All frozen eight-arm validation summaries and 32 fresh test-world scalar outcomes |
| [fit53/extension_results](fit53/extension_results/) | One-time evaluation of the independently preregistered ninth candidate |
| [fit53/posthoc_mechanism](fit53/posthoc_mechanism/) | Saved-array-only loss decomposition, terminal obstruction and full strata |
| [ndu_monotonicity](ndu_monotonicity/) | Source-bound Q32 monotonicity proof, finite-DAG conditions and counterexamples |
| [fit53/future_cost_ledger](fit53/future_cost_ledger/) | Future-only cost serialization fix, unchanged scientific AST checks and old-fixture qualification |
| [price_act_objective_boundary](price_act_objective_boundary/) | Exact dependency and objective boundary for actual PRICE/ACT adapters |
| [fit53/joint196_v1](fit53/joint196_v1/) and [joint196_v2](fit53/joint196_v2/) | Frozen sufficient-constraint failures and exact norm separation |
| [fit53/joint196_gordan](fit53/joint196_gordan/) | Fixed sign-choice infeasibility without a radius bound |
| [fit53/safeset_diagnostics](fit53/safeset_diagnostics/) | Safe action intersections, calibration and fixed-B constraint failures |
| [fit53/closest_belief](fit53/closest_belief/) | Nearest-parent Belief QP, freeze and independent dual verification |
| [fit53/factorial_safeset](fit53/factorial_safeset/) | Frozen 2×2 design ablation, full original Actor and both-law results |
| [fit53/q147_dual_bound](fit53/q147_dual_bound/) | Independent selected-Q147 feasibility and primal-dual gap |
| [fit53/fresh_holdout_support_review](fit53/fresh_holdout_support_review/) | Source-bound binary64 fee envelope and proposed fixed-blacklist sampling proof; no new quality run |
| [fit53/cloud_attempt](fit53/cloud_attempt/) | Actual Colab lifecycle, failed-before-science scope and unresolved native ledger reconciliation |

| [live_checkpoint/refresh_1310](live_checkpoint/refresh_1310/) | Afternoon read-only model/worker/source refresh, including corrected candidate directory scope |
| [latest_method_integrity](latest_method_integrity/) | Official WeightLoop reproduction and precise method/protocol coverage |
| [fit53/fresh128_protocol](fit53/fresh128_protocol/) | Source and candidate freeze before the second test's entropy |
| [fit53/fresh128_results](fit53/fresh128_results/) | All seven arms, failed primary tests, chart and independent result review |
| [fit53/fresh128_mechanism](fit53/fresh128_mechanism/) | Exact causal decomposition, original stdout and explicit reconstruction custody |
| [joint196_curvature_v1](joint196_curvature_v1/) | Strict-interval joint solution, exact dual review and retained reference-value regressions |
| [joint196_curvature_v2](joint196_curvature_v2/) | Separately frozen reference-value floor precheck; do not treat the protocol as a completed solver result |
| [policy_geometry_ndu](policy_geometry_ndu/) | Policy-region stability, monotone recursive-value proof and sequential alpha accounting boundaries |

## Exact scope of the first 64-world experiment

The frozen protocol uses 16 training, 16 validation and 32 test worlds. Candidate freezing precedes test entropy. The original 3,376 known physical signatures are excluded; all 64 new signatures are now exposed, so future experiments must exclude the combined 3,440 known signatures.

"IID" and "OOD" preserve the original checkpoint's domain labels. Editor training and validation include both labels. The independent transition law also participates in validation. Consequently the test contains new physical worlds within those declared domains, not a previously unseen domain or law for the whole editing procedure.

Each arm changes the same global 196-coordinate final head, with Q-only and Belief-only ablations. Validation checks are equal in number, not matched CPU, wall, FLOPs, LLM use or end-to-end training budgets. The gradient comparator optimizes the same restricted quadratic target; it is not full-model end-to-end training.

| Independent-law outcome | IID root delta ± SE | OOD root delta ± SE | Declining roots | Declining states |
|---|---:|---:|---:|---:|
| Exact / validation-gated / projected gradient | +0.046764 ± 0.036094 | −0.003471 ± 0.040875 | 7/32 | 564/14,885 |
| Upstream nullspace | +0.006899 ± 0.006701 | 0 ± 0 | 0/32 | 115/14,885 |
| Same-norm random | +0.015322 ± 0.015407 | −0.007550 ± 0.012779 | 2/32 | 139/14,885 |
| Q only | +0.047719 ± 0.035950 | −0.017212 ± 0.044631 | 9/32 | 590/14,885 |
| Belief only | +0.000783 ± 0.000441 | +0.000322 ± 0.008222 | 3/32 | 314/14,885 |
| Frozen ninth structural repair | +0.000631 ± 0.009349 | +0.001849 ± 0.004316 | 3/32 | 411/14,885 |

The gated and raw exact names represent the same selected weight bytes in this run. Exact and gradient have tiny floating head differences but identical complete policies and values. Positive means do not override observed regressions. Retaining the original artifact after rejecting a research copy is not a claim of a production native rollback.

## Second independent 128-world test and current exposure

All seven arms and four tests were frozen before entropy. The fixed 3,440-entry historical rejection set was not augmented during sampling; all 128 accepted samples happened to have distinct new signatures. This preserves the declared conditional independent-world sampling law. The saved new exposure appendix and original catalogue now have 3,568 distinct signatures with no overlap. This identity accounting is not a replacement alpha ledger.

For complete repair, independent-law mean root deltas are +0.00189690 IID and +0.03383762 OOD; descriptive SE values are 0.00907170 and 0.01351534. Learned-law means are +0.00319860 and +0.03328031. All four preregistered lower bounds remain negative. The earlier exact and gradient policies remain action/value-identical, but they have different design objectives from the repair, so those cross-method comparisons are descriptive.

The four alpha allocations of 1/128 are retained even though no test passes. They cannot be refunded, reset through another directory, or confused with the separate Runtime synthetic Campaign events. New candidate selection must not use the same exposed test worlds as independent confirmation.

## Runtime implementation

The separately published runtime work includes an actual HIA integer statistical gate and the upstream/numerical reproduction:

- [HIA paired complete-episode utility gate, 0231e929](https://github.com/TrillionniumFoundation/hepta-runtime/commit/0231e929547583929f8a9d1bf488068773b73d97)
- [WSP toolkit and 24-seed numerical reproduction, 8d2cb616](https://github.com/TrillionniumFoundation/hepta-runtime/commit/8d2cb6168d03ab03a3a0fc525342efef29c478e8)

- [Native HIA optional-stopping e-process arithmetic, 4c68a0c9](https://github.com/TrillionniumFoundation/hepta-runtime/commit/4c68a0c961904d57d6d3366e8f9126486b28594e)
- [Original native cohort owner → Campaign → HIA research integration, PR #477](https://github.com/TrillionniumFoundation/hepta-runtime/pull/477)

The HIA machine-code kernel passed 11,007 native/reference comparisons and behavioral/campaign checks. Its Python assembler and research orchestration are explicit. This is not a claim that the whole agent planner, tensor editor, model evaluator, MCP route and deployment path have become self-hosted HIA.

The newer [HIA F32 parameter-word kernel and owner proposal, 87f7f6b6](https://github.com/TrillionniumFoundation/hepta-runtime/commit/87f7f6b68a077a8222f95c5168d607afa75c344f) adds 480 actual native kernel checks and ten typed-installation metadata checks. The new Rust owner failed its first build, timed out after the source fix, and has an unresolved continuation launch. Its new native owner/full typed chain is not qualified; the successful earlier v4 synthetic chain remains a separate result.

## Reproduction and remaining gates

Use the actual fixed source package and matching private inputs for exact replay; running the frozen wrapper anew draws new worlds. Public files provide auditable source, protocols and scalar results, while source pins identify the private reproduction closure. The stage-specific historical report and README preserve their original dates and scope; the completed fresh results supersede their prospective execution statements.

Colab was attempted first. Assignment disappeared before any scientific submission. The same frozen scientific package ran locally on CPU, with 68.043 seconds total outer wall time. Provider inventory later showed no runtime, while the native ledger remained RECONCILIATION_REQUIRED. No cloud scientific success or completed release is claimed.

Remaining work includes recovering actual fresh evaluation data, coupling ACT/information costs/terminal outcomes to a common NDU objective, fixing the reference-value objective and the regressions found by the completed independent Fresh128 evaluation, a real episode provider, full dev-host release gates and complete HIA ownership/deployment routing. The integrated cohort qualification uses a synthetic six-parameter F32 model; it is not a market or Hepta Neuron quality result. Existing negative results and exposed worlds must remain part of that work.

