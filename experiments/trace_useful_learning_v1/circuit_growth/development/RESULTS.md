# Controlled cell growth: recorded synthetic results

2 independent seeds, three scenarios, eight rounds, at most four affine leaves. All results, rejected candidates and NoUpdate rounds are retained.

This is a NumPy tree with an explicit axis/threshold/leaf-size prior. It is not an emergent neural organization, a native CellCircuit service, a distributed run, or a foundation model. Every response is an explicitly visible simulated numeric action. No commercial or user agent was called.

## Frozen selection protocol

All three adaptive policies freeze at most one candidate each before generating the current round's validation data. Each round has 2,048 new synthetic user groups of eight correlated rows; no validation window is reused. The paired statistic is computed after averaging rows within a user. The empirical-Bernstein bound uses the unbiased user variance, width two and alpha=0.05/(8*3). Its finite-horizon claim is per seed/scenario, conditional on the generator's independent groups and fixed proposals. There is no global guarantee across all 60 studies, Chain acceptance or directed-rounding certificate.

Every round first refits the current leaves on the most recent two training blocks. That refit is **not gated**. A structural gate compares a candidate against this current-round refitted baseline, whose digest is recorded. It does not qualify improvement over the preceding deployed model, the initial model or the static baselines.

The accepted quantity subtracts 0.025 for each added leaf. This is a dimensionless complexity proxy; measured wall/CPU times remain separate. Accepting better proxy utility can permit worse unpenalized prediction loss. Raw MSE is also retained because clipping changes the statistical target.

The candidate class has six coordinate axes, three training quantiles and a minimum of 24 child training rows. Adaptive search and the no-prune variant select on training loss plus the complexity proxy; the random baseline samples a split before fitting it. Every model uses the same rolling training rows, lambda=1 per leaf and the same maximum of four leaves. Actual parameter counts and search work differ and are reported rather than called equal.

The static four-quadrant tree knows the generating partition x0/x1 at zero. The oracle phase schedule additionally knows when the task becomes linear and switches to one leaf. This additional information is explicit; neither is a learned topology or a mathematical optimum over all models.

Intervals below are descriptive mean and 95% Student-t intervals across independent seeds, not across repeated users, windows or candidates.

## piecewise_stationary

| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |
|---|---:|---:|---:|---:|---:|
| pooled_affine | 0.45964 [0.386557, 0.532722] | 0.608218 [0.57897, 0.637466] | 0.45964 [0.386557, 0.532722] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.00788792 [0.00424236, 0.0115335] | 0.00788792 [0.00424236, 0.0115335] | 0.0828879 [0.0792424, 0.0865335] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.00788792 [0.00424236, 0.0115335] | 0.00788792 [0.00424236, 0.0115335] | 0.0828879 [0.0792424, 0.0865335] | 4 [4, 4] | 0 / 0 |
| adaptive_split_prune | 0.0701595 [-0.366875, 0.507194] | 0.16184 [-0.364033, 0.687713] | 0.14516 [-0.291875, 0.582194] | 4 [4, 4] | 6 / 0 |
| random_split | 0.356078 [-1.03287, 1.74503] | 0.479733 [-1.18207, 2.14154] | 0.368578 [-0.861545, 1.5987] | 1.5 [-4.8531, 7.8531] | 1 / 0 |
| residual_split_no_prune | 0.0701595 [-0.366875, 0.507194] | 0.16184 [-0.364033, 0.687713] | 0.14516 [-0.291875, 0.582194] | 4 [4, 4] | 6 / 0 |

Recorded learner rounds: 48. Accepted: 13. NoUpdate: 35.

## piecewise_to_linear

| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |
|---|---:|---:|---:|---:|---:|
| pooled_affine | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.00688467 [0.00616194, 0.00760741] | 0.00688467 [0.00616194, 0.00760741] | 0.0818847 [0.0811619, 0.0826074] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 1 [1, 1] | 0 / 0 |
| adaptive_split_prune | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 0.00641944 [0.00541403, 0.00742485] | 1 [1, 1] | 6 / 2 |
| random_split | 0.006444 [0.00512654, 0.00776145] | 0.006444 [0.00512654, 0.00776145] | 0.018944 [-0.141201, 0.179089] | 1.5 [-4.8531, 7.8531] | 1 / 0 |
| residual_split_no_prune | 0.00689158 [0.00649984, 0.00728332] | 0.00689158 [0.00649984, 0.00728332] | 0.0818916 [0.0814998, 0.0822833] | 4 [4, 4] | 6 / 0 |

Recorded learner rounds: 48. Accepted: 15. NoUpdate: 33.

## linear_noise_control

| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |
|---|---:|---:|---:|---:|---:|
| pooled_affine | 0.121377 [0.0864964, 0.156258] | 0.122229 [0.0872455, 0.157213] | 0.121377 [0.0864964, 0.156258] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.126171 [0.107921, 0.144421] | 0.127256 [0.109328, 0.145184] | 0.201171 [0.182921, 0.219421] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.121377 [0.0864964, 0.156258] | 0.122229 [0.0872455, 0.157213] | 0.121377 [0.0864964, 0.156258] | 1 [1, 1] | 0 / 0 |
| adaptive_split_prune | 0.121377 [0.0864964, 0.156258] | 0.122229 [0.0872455, 0.157213] | 0.121377 [0.0864964, 0.156258] | 1 [1, 1] | 0 / 0 |
| random_split | 0.121377 [0.0864964, 0.156258] | 0.122229 [0.0872455, 0.157213] | 0.121377 [0.0864964, 0.156258] | 1 [1, 1] | 0 / 0 |
| residual_split_no_prune | 0.121377 [0.0864964, 0.156258] | 0.122229 [0.0872455, 0.157213] | 0.121377 [0.0864964, 0.156258] | 1 [1, 1] | 0 / 0 |

Recorded learner rounds: 48. Accepted: 0. NoUpdate: 48.

## Old-task retention and unseen-task stress

The old-task panel is generated only after all eight rounds. It evaluates the saved round-4 and final models on exactly the same independent old-piecewise users. These observations never gate a split, prune or refit. The table measures total change, including rolling refit and topology changes; it does not isolate pruning as the sole cause. The linear/noise control never trained the piecewise task, so that panel there is another unseen-task stress test, not retention.

| Policy, drift scenario | Round-4 old-task clipped risk | Final old-task clipped risk | Paired final-minus-round4 risk | Final new-axis-task risk |
|---|---:|---:|---:|---:|
| pooled_affine | 0.45664 [0.453499, 0.459782] | 1 [1, 1] | 0.54336 [0.540218, 0.546501] | 1 [1, 1] |
| static_quadrants | 0.00840219 [0.00828641, 0.00851797] | 1 [1, 1] | 0.991598 [0.991482, 0.991714] | 1 [1, 1] |
| oracle_phase_schedule | 0.00840219 [0.00828641, 0.00851797] | 1 [1, 1] | 0.991598 [0.991482, 0.991714] | 1 [1, 1] |
| adaptive_split_prune | 0.0482659 [-0.277972, 0.374504] | 1 [1, 1] | 0.951734 [0.625496, 1.27797] | 1 [1, 1] |
| random_split | 0.368678 [-0.745846, 1.4832] | 1 [1, 1] | 0.631322 [-0.483203, 1.74585] | 1 [1, 1] |
| residual_split_no_prune | 0.0482659 [-0.277972, 0.374504] | 1 [1, 1] | 0.951734 [0.625496, 1.27797] | 1 [1, 1] |

A reduction in node count after drift is resource reclamation under a changed objective. It is not old-capability retention. The new-axis task changes the discontinuities to x2/x3 without further training and is deliberately outside the learned task family instance. All policies keep their final fitted model for this stress test.

## Measured work and structural cost

| Policy | Training wall seconds | Validation prediction wall seconds | Test wall seconds | Ridge fits | Fit rows including search repetitions | Final head-array bytes |
|---|---:|---:|---:|---:|---:|---:|
| pooled_affine | 0.00314299 | 0 | 0.00138192 | 8 | 2880 | 112 |
| static_quadrants | 0.00864596 | 0 | 0.00291542 | 32 | 2880 | 448 |
| oracle_phase_schedule | 0.0069468 | 0 | 0.00198307 | 20 | 2880 | 224 |
| adaptive_split_prune | 0.118492 | 0.0122422 | 0.00160574 | 294 | 40677.7 | 224 |
| random_split | 0.0212959 | 0.0439671 | 0.00560258 | 25.6667 | 5445.5 | 149.333 |
| residual_split_no_prune | 0.113349 | 0.0114639 | 0.00308561 | 252 | 31328 | 336 |

This cost table reports simple means across the three scenario studies and all seeds, with no confidence claim for that pooled collection. Fits include all rejected search candidates. Training wall time includes fitting, search, scoring and model-digest work; fit-only time is a subset and must not be added again. Validation time includes prediction/scoring for actual gated proposals. Common generation of synthetic data and final report serialization is outside per-policy time.

Mean common synthetic-data generation wall time per study: 0.0553334 seconds. Each study allocates 192 training user groups, 16,384 validation groups and 768 final test groups. These are generated groups, not physical users or authentic evaluation receipts.

The actual tree evaluator routes rows and evaluates one reached leaf per row; it does not compute every expert first. Routing comparisons, prediction rows, nodes/edges/depth and serialized model sizes are recorded. Array bytes exclude Python-object overhead. Moment scalar-product counts are explicit algorithmic estimates, not measured hardware instructions. Actual network bytes are zero: no messages left this local process.

## Artifacts and remaining scope

`metrics_seed.csv`, `costs_seed.csv`, `round_states.csv.gz` and `proposal_events.csv.gz` retain all per-study observations. Each `study_*.json` includes every training candidate, every frozen proposal/gate result, dataset fingerprints and the actual round-4/final models. Per-user final metrics are retained as compressed CSV files. `protocol.json` and `environment.json` pin source, generator, hyperparameters and software versions.

This experiment tests a bounded, engineered tree-growth mechanism. It leaves representation learning, heterogeneous teacher alignment, arbitrary graph/loop discovery, long-term retention, real source permission, independent physical users, native graph adoption and cross-host execution unqualified. The amount of new validation data and search computation is part of the cost, not evidence of free self-organization.
