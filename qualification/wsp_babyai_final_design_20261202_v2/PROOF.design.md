# Final comparison design: 15 endpoints, 10 retention candidates, 31 quality pairs

Status: DESIGN_ONLY. No final world or final model inference is authorized by this document.

## Fixed endpoints

The first nine slots are the original nine. Slots 10–11 are the already fixed FC-only candidates. Slots 12–15 are causal controls and are permanently excluded from candidate promotion and noninferiority qualification; their inclusion does not increase the retention family.

| Slot | Endpoint | Claim role | Inference profile |
|---|---|---|---|
| 1 | base | retention_reference | official_NumPy_native_forward |
| 2 | published_recompiled_native | predeclared_retention_candidate | official_NumPy_native_forward |
| 3 | external_wrapper_v2_goto | predeclared_retention_candidate | official_NumPy_native_forward_plus_frozen_wrapper |
| 4 | original101_bc_emb_head | predeclared_retention_candidate | official_NumPy_native_forward |
| 5 | original101_f1_full | predeclared_retention_candidate | official_NumPy_native_forward |
| 6 | original101_ft_full_lwf | predeclared_retention_candidate | official_NumPy_native_forward |
| 7 | same_rule_bc_emb_head | predeclared_retention_candidate | official_NumPy_native_forward |
| 8 | same_rule_f1_full | predeclared_retention_candidate | official_NumPy_native_forward |
| 9 | same_rule_ft_full_lwf | predeclared_retention_candidate | official_NumPy_native_forward |
| 10 | fc_only_torch_f32 | predeclared_retention_candidate | official_Torch_CPU_F32_with_finite_guards |
| 11 | fc_only_torch_f16 | predeclared_retention_candidate | official_Torch_CPU_F16_with_finite_guards |
| 12 | published_torch_f32 | causal_control_never_promoted | official_Torch_CPU_F32_with_finite_guards |
| 13 | published_torch_f16 | causal_control_never_promoted | official_Torch_CPU_F16_with_finite_guards |
| 14 | gauge_only_torch_f32 | causal_control_never_promoted | official_Torch_CPU_F32_with_finite_guards |
| 15 | gauge_only_torch_f16 | causal_control_never_promoted | official_Torch_CPU_F16_with_finite_guards |

The raw, gauge-only, and FC-only Torch cells form a 3 by 2 weight-state by dtype design. The FC-only weights are the exact existing candidate with k=5 and original LayerNorm epsilon 1e-5. The raw and intermediate gauge controls are not chosen by final performance. Native NumPy and Torch differ in implementation as well as arithmetic, so a Torch-versus-native comparison does not isolate weight editing or precision. In contrast, raw-to-gauge, gauge-to-FC, and raw-to-FC within a dtype hold the evaluator and dtype constant.

Four training selections are already complete. Original101 F1 and LwF are still missing; no incomplete run is silently converted to KEEP. All six selections and all fifteen complete policy identities must be sealed before any final world exists.

## All 31 paired quality comparisons

Q01–Q06 are the original six training-versus-native comparisons. Q01–Q20 are the complete earlier twenty-comparison family. Q21–Q31 add the same-dtype and precision controls. These are 31 unique unordered endpoint-label pairs, verified before final access. Two endpoints may ultimately have the same policy function (for example KEEP); the label pair and its place in the fixed family remain.

| ID | Left endpoint | Right endpoint | Subset |
|---|---|---|---|
| Q01 | original101_bc_emb_head | published_recompiled_native | original6_training_vs_native |
| Q02 | original101_f1_full | published_recompiled_native | original6_training_vs_native |
| Q03 | original101_ft_full_lwf | published_recompiled_native | original6_training_vs_native |
| Q04 | same_rule_bc_emb_head | published_recompiled_native | original6_training_vs_native |
| Q05 | same_rule_f1_full | published_recompiled_native | original6_training_vs_native |
| Q06 | same_rule_ft_full_lwf | published_recompiled_native | original6_training_vs_native |
| Q07 | fc_only_torch_f32 | published_recompiled_native | prior20_FC_vs_native |
| Q08 | fc_only_torch_f16 | published_recompiled_native | prior20_FC_vs_native |
| Q09 | fc_only_torch_f32 | original101_bc_emb_head | prior20_FC_vs_training |
| Q10 | fc_only_torch_f32 | original101_f1_full | prior20_FC_vs_training |
| Q11 | fc_only_torch_f32 | original101_ft_full_lwf | prior20_FC_vs_training |
| Q12 | fc_only_torch_f32 | same_rule_bc_emb_head | prior20_FC_vs_training |
| Q13 | fc_only_torch_f32 | same_rule_f1_full | prior20_FC_vs_training |
| Q14 | fc_only_torch_f32 | same_rule_ft_full_lwf | prior20_FC_vs_training |
| Q15 | fc_only_torch_f16 | original101_bc_emb_head | prior20_FC_vs_training |
| Q16 | fc_only_torch_f16 | original101_f1_full | prior20_FC_vs_training |
| Q17 | fc_only_torch_f16 | original101_ft_full_lwf | prior20_FC_vs_training |
| Q18 | fc_only_torch_f16 | same_rule_bc_emb_head | prior20_FC_vs_training |
| Q19 | fc_only_torch_f16 | same_rule_f1_full | prior20_FC_vs_training |
| Q20 | fc_only_torch_f16 | same_rule_ft_full_lwf | prior20_FC_vs_training |
| Q21 | gauge_only_torch_f32 | published_torch_f32 | added_same_dtype_weight_effects |
| Q22 | fc_only_torch_f32 | gauge_only_torch_f32 | added_same_dtype_weight_effects |
| Q23 | fc_only_torch_f32 | published_torch_f32 | added_same_dtype_weight_effects |
| Q24 | gauge_only_torch_f16 | published_torch_f16 | added_same_dtype_weight_effects |
| Q25 | fc_only_torch_f16 | gauge_only_torch_f16 | added_same_dtype_weight_effects |
| Q26 | fc_only_torch_f16 | published_torch_f16 | added_same_dtype_weight_effects |
| Q27 | published_torch_f16 | published_torch_f32 | added_precision_effects |
| Q28 | gauge_only_torch_f16 | gauge_only_torch_f32 | added_precision_effects |
| Q29 | fc_only_torch_f16 | fc_only_torch_f32 | added_precision_effects |
| Q30 | published_torch_f32 | published_recompiled_native | added_unedited_profile_controls |
| Q31 | published_torch_f16 | published_recompiled_native | added_unedited_profile_controls |

For each pair, let w count new-task seeds with left success and right failure, and l count the reverse. With m=w+l, the two-sided exact McNemar p-value is
p=min(1, 2 * sum[k=0..min(w,l)] choose(m,k) / 2^m);
if m=0, p=1. Store w, l, both success totals, and the signed paired success difference. A p-value of 1 with no discordance is not evidence of general equivalence.

Holm step-down uses all 31 p-values and family alpha=1/40. Sort by exact rational p-value and stable pair ID. At sorted index i starting from 1, compare p_(i) with (1/40)/(32-i); stop rejection at the first failure. Integer/Fraction comparisons, not underflow-prone floating probabilities, determine claims. Descriptive base/wrapper comparisons not in this table receive no confirmatory superiority claim.

## Retention family and joint error control

Only slots 2–11 enter retention, K=10. Each risk is
r_j=P(candidate j fails | base succeeds)
on the old mission. N is the number of old-task final seeds on which base succeeds; B_j counts failures among those N. Nonfinite-model termination is a policy failure, not a missing observation.

Family alpha=1/40 and Bonferroni K=10 give per-candidate alpha=1/400. The target is r_j <= 3/500. The exact one-sided Clopper–Pearson decision can be computed without numerical root tolerance by checking

sum[k=0..B_j] choose(N,k) * 3^k * 497^(N-k) / 500^N <= 1/400.

For B_j=0 this reduces to 400*497^N <= 500^N. Exact integer evaluation gives failure at N=995 and success at N=996. Thus at least 996 baseline-success seeds are needed even with zero breaks. If N<996, zero observed breaks cannot establish this retention target. At N=1024, one break still fails the same exact threshold; for smaller N it also fails. These are design power limitations, not reasons to add seeds or change alpha after final access.

The conditional upper bound also upper-bounds unconditional harm P(base succeeds and candidate fails), because that probability equals P(base succeeds)*r_j. Reporting that implication does not introduce a second independently calibrated CI family.

The additional four causal controls have no retention qualification or promotion claim. Their results cannot later be used to promote them without a new independent study. Therefore K14 is unnecessary. Retention family error is at most .025 and quality-family error at most .025. By the union bound, any false claim across both predeclared families has probability at most .05 under the respective sampling/test assumptions; no independence between the 41 tests is required.

## Numerical failure and causal interpretation

The pinned original D.rollouts checks every output is finite and raises before argmax if not. It never silently argmaxes NaN. The proposed evaluation amendment makes this failure row-local: retain the affected seed as a failed episode, never argmax its invalid logits, and let valid episodes proceed.

All six Torch cells use the same parameter-cast guard and stage/cache/output predicates. A cast that makes a parameter nonfinite defines a predeclared always-abstaining policy; it does not remove the endpoint. Raw published Half is already known to fail this guard on H, and gauge-only Half is a known activation-overflow negative control on disclosed inputs. These controls are qualified by verifying their declared behavior, not by requiring them to pass candidate safety gates.

A wrong shape, unavailable kernel, OOM, environment failure, profile mismatch or incomplete provider run is an infrastructure/contract failure. It is not relabeled as model nonfinite or success=0. Preserve all partial records and mark the study incomplete. Do not drop or replace seeds, repair parameters, or switch backends after the first final world.

A failed inference attempt may consume a model row without taking an environment step. Count attempted forward rows, invalid terminations and actual environment actions independently; summing rollout lengths is no longer a complete forward-cost ledger. Parameter-load rejection may consume zero model rows while still occupying its predefined episode slots.

## Backend and qualification boundary

Prefer one fixed official HeptaRuntime Colab CPU runtime for all endpoints. It must receive actual new-profile qualification on the disclosed 101 probe rows and 128 seeds per mission. Existing H word-equality certificates do not transfer to Colab. Pin Python/NumPy/Torch/Gym/Minigrid versions, native-library hashes, thread counts, deterministic flags, CPU FP16 reduction policy, eps, all checkpoint words, source, batching and guard semantics before any final access.

A predeclared H fallback may be selected once before final access for a runtime availability or numerical-contract failure; never pick a backend by superior new-task or retention outcomes. The precise executable fallback rule and resource budget remain subject to root review. No backend switch follows final access.

The finite-sample probability statements assume independent world-generator draws and a fixed row-wise policy. A deterministic consecutive PRNG seed schedule is an explicit approximation to that model, not a theorem of statistical independence. Floating implementation and batch-shape effects are part of the frozen profile. Disclosed tests can detect row interactions but cannot prove every possible state's row independence; a material unresolved interaction must be resolved before unlock.

The original101 and explicit-rule training families have different information budgets. All prior failed setup/training attempts, qualification, compilation, transport, parameter conversion, forwards, environment steps, artifact handling and unknown billing remain in the cost ledger. This study cannot establish HeptaTrader profit, arbitrary GPT understanding of weights, or broad task generalization.
