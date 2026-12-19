# Controlled cell growth: recorded synthetic results

20 independent seeds, three scenarios, eight rounds, at most four affine leaves. All results, rejected candidates and NoUpdate rounds are retained.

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
| pooled_affine | 0.455787 [0.452854, 0.45872] | 0.600749 [0.5958, 0.605699] | 0.455787 [0.452854, 0.45872] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.0083569 [0.00817168, 0.00854212] | 0.0083569 [0.00817168, 0.00854212] | 0.0833569 [0.0831717, 0.0835421] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.0083569 [0.00817168, 0.00854212] | 0.0083569 [0.00817168, 0.00854212] | 0.0833569 [0.0831717, 0.0835421] | 4 [4, 4] | 0 / 0 |
| adaptive_split_prune | 0.0802011 [0.054197, 0.106205] | 0.197375 [0.151642, 0.243108] | 0.155201 [0.129197, 0.181205] | 4 [4, 4] | 60 / 0 |
| random_split | 0.325916 [0.271288, 0.380545] | 0.454498 [0.391009, 0.517987] | 0.343416 [0.296095, 0.390738] | 1.7 [1.39254, 2.00746] | 14 / 0 |
| residual_split_no_prune | 0.0802011 [0.054197, 0.106205] | 0.197375 [0.151642, 0.243108] | 0.155201 [0.129197, 0.181205] | 4 [4, 4] | 60 / 0 |

Recorded learner rounds: 480. Accepted: 134. NoUpdate: 346.

## piecewise_to_linear

| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |
|---|---:|---:|---:|---:|---:|
| pooled_affine | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.00697962 [0.00686103, 0.00709822] | 0.00697962 [0.00686103, 0.00709822] | 0.0819796 [0.081861, 0.0820982] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 1 [1, 1] | 0 / 0 |
| adaptive_split_prune | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 0.00657736 [0.00649283, 0.00666189] | 1 [1, 1] | 60 / 21 |
| random_split | 0.00662194 [0.00653204, 0.00671185] | 0.00662194 [0.00653204, 0.00671185] | 0.0153719 [0.009638, 0.0211059] | 1.35 [1.12097, 1.57903] | 7 / 0 |
| residual_split_no_prune | 0.00699821 [0.00688246, 0.00711397] | 0.00699821 [0.00688246, 0.00711397] | 0.0819982 [0.0818825, 0.082114] | 4 [4, 4] | 60 / 0 |

Recorded learner rounds: 480. Accepted: 148. NoUpdate: 332.

## linear_noise_control

| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |
|---|---:|---:|---:|---:|---:|
| pooled_affine | 0.123375 [0.122096, 0.124653] | 0.124517 [0.12323, 0.125804] | 0.123375 [0.122096, 0.124653] | 1 [1, 1] | 0 / 0 |
| static_quadrants | 0.129165 [0.127498, 0.130833] | 0.130648 [0.128925, 0.13237] | 0.204165 [0.202498, 0.205833] | 4 [4, 4] | 0 / 0 |
| oracle_phase_schedule | 0.123375 [0.122096, 0.124653] | 0.124517 [0.12323, 0.125804] | 0.123375 [0.122096, 0.124653] | 1 [1, 1] | 0 / 0 |
| adaptive_split_prune | 0.123375 [0.122096, 0.124653] | 0.124517 [0.12323, 0.125804] | 0.123375 [0.122096, 0.124653] | 1 [1, 1] | 0 / 0 |
| random_split | 0.123375 [0.122096, 0.124653] | 0.124517 [0.12323, 0.125804] | 0.123375 [0.122096, 0.124653] | 1 [1, 1] | 0 / 0 |
| residual_split_no_prune | 0.123375 [0.122096, 0.124653] | 0.124517 [0.12323, 0.125804] | 0.123375 [0.122096, 0.124653] | 1 [1, 1] | 0 / 0 |

Recorded learner rounds: 480. Accepted: 0. NoUpdate: 480.

## Old-task retention and unseen-task stress

The old-task panel is generated only after all eight rounds. It evaluates the saved round-4 and final models on exactly the same independent old-piecewise users. These observations never gate a split, prune or refit. The table measures total change, including rolling refit and topology changes; it does not isolate pruning as the sole cause. The linear/noise control never trained the piecewise task, so that panel there is another unseen-task stress test, not retention.

| Policy, drift scenario | Round-4 old-task clipped risk | Final old-task clipped risk | Paired final-minus-round4 risk | Final new-axis-task risk |
|---|---:|---:|---:|---:|
| pooled_affine | 0.458351 [0.455124, 0.461577] | 1 [1, 1] | 0.541649 [0.538423, 0.544876] | 1 [1, 1] |
| static_quadrants | 0.00840418 [0.00819948, 0.00860887] | 1 [1, 1] | 0.991596 [0.991391, 0.991801] | 1 [1, 1] |
| oracle_phase_schedule | 0.00840418 [0.00819948, 0.00860887] | 1 [1, 1] | 0.991596 [0.991391, 0.991801] | 1 [1, 1] |
| adaptive_split_prune | 0.0729867 [0.0575433, 0.0884301] | 1 [1, 1] | 0.927013 [0.91157, 0.942457] | 1 [1, 1] |
| random_split | 0.388521 [0.343037, 0.434005] | 1 [1, 1] | 0.611479 [0.565995, 0.656963] | 1 [1, 1] |
| residual_split_no_prune | 0.0729867 [0.0575433, 0.0884301] | 1 [1, 1] | 0.927013 [0.91157, 0.942457] | 1 [1, 1] |

A reduction in node count after drift is resource reclamation under a changed objective. It is not old-capability retention. The new-axis task changes the discontinuities to x2/x3 without further training and is deliberately outside the learned task family instance. All policies keep their final fitted model for this stress test.

## Measured work and structural cost

| Policy | Training wall seconds | Validation prediction wall seconds | Test wall seconds | Ridge fits | Fit rows including search repetitions | Final head-array bytes |
|---|---:|---:|---:|---:|---:|---:|
| pooled_affine | 0.00355091 | 0 | 0.00175848 | 8 | 2880 | 112 |
| static_quadrants | 0.00875579 | 0 | 0.00263362 | 32 | 2880 | 448 |
| oracle_phase_schedule | 0.00629951 | 0 | 0.00198905 | 20 | 2880 | 224 |
| adaptive_split_prune | 0.10724 | 0.0134126 | 0.00186901 | 291 | 40570.1 | 224 |
| random_split | 0.0233057 | 0.0400804 | 0.00172424 | 25.4833 | 5476.55 | 151.2 |
| residual_split_no_prune | 0.0910441 | 0.0111004 | 0.00231915 | 248.167 | 31239.5 | 336 |

This cost table reports simple means across the three scenario studies and all seeds, with no confidence claim for that pooled collection. Fits include all rejected search candidates. Training wall time includes fitting, search, scoring and model-digest work; fit-only time is a subset and must not be added again. Validation time includes prediction/scoring for actual gated proposals. Common generation of synthetic data and final report serialization is outside per-policy time.

Mean common synthetic-data generation wall time per study: 0.0466797 seconds. Each study allocates 192 training user groups, 16,384 validation groups and 768 final test groups. These are generated groups, not physical users or authentic evaluation receipts.

The actual tree evaluator routes rows and evaluates one reached leaf per row; it does not compute every expert first. Routing comparisons, prediction rows, nodes/edges/depth and serialized model sizes are recorded. Array bytes exclude Python-object overhead. Moment scalar-product counts are explicit algorithmic estimates, not measured hardware instructions. Actual network bytes are zero: no messages left this local process.

## Artifacts and remaining scope

`metrics_seed.csv`, `costs_seed.csv`, `round_states.csv.gz` and `proposal_events.csv.gz` retain all per-study observations. Each `study_*.json` includes every training candidate, every frozen proposal/gate result, dataset fingerprints and the actual round-4/final models. Per-user final metrics are retained as compressed CSV files. `protocol.json` and `environment.json` pin source, generator, hyperparameters and software versions.

This experiment tests a bounded, engineered tree-growth mechanism. It leaves representation learning, heterogeneous teacher alignment, arbitrary graph/loop discovery, long-term retention, real source permission, independent physical users, native graph adoption and cross-host execution unqualified. The amount of new validation data and search computation is part of the cost, not evidence of free self-organization.
