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
| [fit53/cloud_attempt](fit53/cloud_attempt/) | Actual Colab lifecycle, failed-before-science scope and unresolved native ledger reconciliation |

## Exact scope of the fresh experiment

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

## Runtime implementation

The separately published runtime work includes an actual HIA integer statistical gate and the upstream/numerical reproduction:

- [HIA paired complete-episode utility gate, 0231e929](https://github.com/TrillionniumFoundation/hepta-runtime/commit/0231e929547583929f8a9d1bf488068773b73d97)
- [WSP toolkit and 24-seed numerical reproduction, 8d2cb616](https://github.com/TrillionniumFoundation/hepta-runtime/commit/8d2cb6168d03ab03a3a0fc525342efef29c478e8)

The HIA machine-code kernel passed 11,007 native/reference comparisons and behavioral/campaign checks. Its Python assembler and research orchestration are explicit. This is not a claim that the whole agent planner, tensor editor, model evaluator, MCP route and deployment path have become self-hosted HIA.

## Reproduction and remaining gates

Use the actual fixed source package and matching private inputs for exact replay; running the frozen wrapper anew draws new worlds. Public files provide auditable source, protocols and scalar results, while source pins identify the private reproduction closure. The stage-specific historical report and README preserve their original dates and scope; the completed fresh results supersede their prospective execution statements.

Colab was attempted first. Assignment disappeared before any scientific submission. The same frozen scientific package ran locally on CPU, with 68.043 seconds total outer wall time. Provider inventory later showed no runtime, while the native ledger remained RECONCILIATION_REQUIRED. No cloud scientific success or completed release is claimed.

Remaining work includes recovering actual fresh evaluation data, coupling ACT/information costs/terminal outcomes to a common NDU objective, testing a sufficient joint Q-and-Belief edit family, new independently frozen evaluation, and complete native ownership/deployment routing. Existing negative results and exposed worlds must remain part of that work.
