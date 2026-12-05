# Fixed three-head attribution: WAIT and READ require joint evaluation

This independent analysis uses all eight already evaluated subsets of the fixed safe79 edit. It makes **zero model calls, fits, or draws**, and never reads the later blind256 experiment. Its inputs are the complete frozen six-mask result and the previously qualified full edit, both against the genuine trained `608e4f54...cb937` baseline under the unchanged `776d8403...cb6b7` environment.

The analysis was sealed before attribution computation: PLAN SHA-256 `80136dca5c18fd5ace54bd784fad9af31a365a58311c8f72b5e7ddef4c57cdd3`. A single local CPU execution passed in 0.078313 seconds, using 0.072846 CPU seconds. RESULT is 362,053 bytes, SHA-256 `6e168394829dae405cca82ac4e4127715fa22e6fc4778dd3220008af8931f09c`. The source, theorem, complete 64-world coefficients and exact rational endpoints are included. Local CPU aggregation of two small existing JSON artifacts avoids unnecessary cloud allocation or encoder execution.

## Observed finite-cohort results

Numbers below are approximate displays of the exact rational intervals in RESULT. Units are the benchmark's **linear expected endpoint utility minus action fees**, averaged equally over the fixed 64 TRAIN schedules; they are not dollars or population estimates.

| Applied head subset | Mean gain against trained baseline |
|---|---:|
| empty | 0 |
| WAIT | -0.00793431172 |
| READ | -0.02037792602 |
| REPAIR | +0.000116923059 |
| WAIT + READ | +0.01030748172 |
| WAIT + REPAIR | -0.00793237800 |
| READ + REPAIR | -0.02032480102 |
| all three | +0.01042440478 |

For the prescribed Harsanyi decomposition, the mean WAIT×READ dividend lies in `[0.038619719455648405, 0.03861971946228002]`. WAIT×REPAIR and READ×REPAIR are negative, approximately `-0.000114989335` and `-0.000063798060`. The three-way dividend is positive, approximately `+0.000178787394`.

The uniform-order Shapley allocations of the full mean gain are:

| Head | Mean Shapley allocation |
|---|---:|
| WAIT | `[0.011377649138106375, 0.011377649141430612]` |
| READ | `[-0.001040369520136503, -0.0010403695168125333]` |
| REPAIR | `[0.00008712515914833597, 0.00008712516172866933]` |

The exact coefficient maps prove that the three allocations sum to the full-edit gain **as functions of the shared coalition values**. We collect identical symbols before applying interval arithmetic, rather than falsely expecting separately widened interval endpoints to sum exactly. A second, independent algebraic expression obtains the same Shapley coefficients from Harsanyi dividends and from all six insertion orders.

WAIT and READ each harm the mean when added alone, while their joint intervention improves it. Thus single-head greediness would reject this useful combination. A negative Shapley allocation for READ is compatible with its necessary role in this particular interaction; Shapley averages all insertion contexts, including harmful ones. It is not a necessary-improvement or removable-component test.

## Limits and preserved negative evidence

The 64 individual-world results remain in RESULT. In particular the three-way dividend is positive in 3 worlds, negative in 5, exactly zero in 17, and unresolved by the propagated intervals in 39. We do not replace unresolved cases with zero or a midpoint.

Each coalition's all-state retention results are preserved separately from root attribution. The complete full edit's linear all-state qualification does not make every masked subset safe, and this analysis grants no NDU admission. Runtime's later clipped-utility assessment is a different target. No claim is made about a unique internal circuit, a minimum edit, causal identification outside this fixed intervention family, fresh schedules, or market utility.

The envelopes are arithmetic uncertainty bounds inherited from qualified source values, not statistical confidence intervals. They can be conservative because this aggregate analyzer does not re-solve all coalition policies under jointly shared transition uncertainty. Source hashes and graph/public identities are checked for every world. The original producer's indexing failure and its two-response reuse belong to the upstream evidence and are retained there; this analysis consumes the explicit completed successor, without rerunning it.

## Replay

`PLAN.json` binds the four original producer files and this analyzer/theorem. Replay on those exact inputs is `python analyze.py` in a new copy with no existing RESULT. The output is create-only. A copied replay must preserve the input identities or explicitly document path-only remapping; the original sealed plan and result remain immutable. No third-party optimizer, model, or producer implementation is imported.
