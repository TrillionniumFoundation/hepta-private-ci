# Synthetic fixed-feature learning: recorded results

Independent synthetic problem seeds: **20**. Fixed protocol is in `protocol.json`; raw per-seed and per-user metrics are retained.

These are observable synthetic numeric action-score traces, not LLM-generated text, real users, an autonomous neural graph, a WAN trial, or proof of useful work. Training and final-test user identities/streams are disjoint. A different task uses a newly drawn target function; it is deliberately outside the trained task.

Intervals below are mean and two-sided 95% Student-t intervals across independent seeds. They describe this generator only. User rows within a seed are not counted as independent experimental replications. There is no multiple-comparison qualification claim.

## Same affine ridge objective

Every optimizer uses the same data, frozen features, nonzero prior and SSE + ||W-prior||² objective, including regularized bias. Adam is selected by validation from all 16 rate/epoch candidates; all candidates and the entire search cost are recorded. L-BFGS is an additional strong gradient baseline. For an affine head these explicit gradients are the same derivatives as BP, but no autograd framework/backbone is benchmarked.

| Method | Test MSE | New-task test MSE | Objective gap | Wall seconds |
|---|---:|---:|---:|---:|
| pooled_ridge | 0.00679846 [0.00667387, 0.00692305] | 0.817592 [0.6999, 0.935284] | 0 [0, 0] | 0.0113472 [0.00837183, 0.0143226] |
| merged_ridge | 0.00679846 [0.00667387, 0.00692305] | 0.817592 [0.6999, 0.935284] | 0 [0, 0] | 0.00939148 [0.00678759, 0.0119954] |
| rls_online | 0.00679846 [0.00667387, 0.00692305] | 0.817592 [0.6999, 0.935284] | 8.88178e-17 [-4.81772e-16, 6.59408e-16] | 0.0102954 [0.00773958, 0.0128513] |
| lbfgs_affine_bp | 0.00679846 [0.00667387, 0.00692305] | 0.817592 [0.6999, 0.935284] | 9.21929e-14 [3.90372e-14, 1.45349e-13] | 0.00460558 [0.00310847, 0.0061027] |
| adam_minibatch_bp | 0.00683274 [0.00670312, 0.00696237] | 0.818077 [0.700115, 0.936038] | 0.0806516 [0.0124247, 0.148878] | 0.159291 [0.0874977, 0.231085] |
| naive_head_mean | 0.0103615 [0.00941399, 0.011309] | 0.824179 [0.706293, 0.942064] | 4.24433 [3.28145, 5.20721] | unmeasured |
| sample_weighted_head_mean | 0.0088746 [0.00834047, 0.00940874] | 0.823924 [0.704927, 0.94292] | 2.14325 [1.7304, 2.55609] | unmeasured |
| frozen_prior | 0.23479 [0.199844, 0.269737] | 1.07876 [0.915137, 1.24239] | 294.106 [242.187, 346.024] | 0 [0, 0] |

Python ridge timing includes exact arbitrary-precision integer moment formation and float solve. Merged timing includes serial shard construction and merging; it is not a claim of parallel network speedup. RLS is sequential online updating. Adam's table time is its selected training prefix; its total tuning cost is shown separately. Head-mean timings are deliberately unmeasured.

Adam entire search wall seconds: 1.16224 [1.06317, 1.26131].

Stats aggregation is exactly equal to pooled moments in every recorded seed; RLS agrees numerically. Local heads used lambda_i=n_i/N, so the averaging comparison does not accidentally add the prior once per client. They still differ from the pooled optimum on non-IID data. This is a fixed-feature convex result, not a global BP replacement theorem.

## Actual native Q24 solver

The Rust `head_ridge_fit` binary consumes all training rows, constructs real `HeadStatisticsV1`, merges them, and emits the actual fitted `CellHeadV1` bytes. It ran once as a single shard and once as eight shards per seed. Outputs match exactly, duplicates fail, and untouched value/uncertainty rows remain byte-identical. Heldout MSE below is computed with a Python integer reference from those native output bytes; this is not a native forward latency measurement.

| Metric | Across-seed mean [95% interval] |
|---|---:|
| native_quantized_test_mse | 0.00679846 [0.00667387, 0.00692305] |
| native_coefficient_max_error | 2.8975e-08 [2.86804e-08, 2.92697e-08] |
| native_output_max_error_q24 | 2.34782 [2.27852, 2.41712] |
| native_normal_residual | 7.93889e-08 [6.74668e-08, 9.13111e-08] |
| native_central_cold_wall_seconds | 0.0197727 [0.0157719, 0.0237735] |
| native_merged_cold_wall_seconds | 0.0213693 [0.0176295, 0.0251091] |

Cold native process time includes process launch and JSON ingestion; compare it only as end-to-end cold caller cost, not against an in-process optimizer kernel. Compiler/build time is excluded. Raw inputs for the first seed and every native response are retained.

## More users versus more copies of the same information

| Panel | Cells/users | Distinct rows | Test MSE | Estimated uploaded bytes |
|---|---:|---:|---:|---:|
| more_distinct_users_and_rows | 1 | 12 | 0.125564 [0.0964485, 0.15468] | 3712 |
| more_distinct_users_and_rows | 2 | 36 | 0.0356504 [0.0298233, 0.0414776] | 7808 |
| more_distinct_users_and_rows | 4 | 120 | 0.00933916 [0.0088381, 0.00984022] | 17152 |
| more_distinct_users_and_rows | 8 | 432 | 0.00679846 [0.00667387, 0.00692305] | 40448 |
| fixed_distinct_data_more_cells | 1 | 432 | 0.00679846 [0.00667387, 0.00692305] | 17152 |
| fixed_distinct_data_more_cells | 2 | 432 | 0.00679846 [0.00667387, 0.00692305] | 20480 |
| fixed_distinct_data_more_cells | 4 | 432 | 0.00679846 [0.00667387, 0.00692305] | 27136 |
| fixed_distinct_data_more_cells | 8 | 432 | 0.00679846 [0.00667387, 0.00692305] | 40448 |
| fixed_distinct_data_more_cells | 16 | 432 | 0.00679846 [0.00667387, 0.00692305] | 67072 |

Bytes are a simple numeric wire estimate: full i128 Gram/RHS matrices plus 32-byte sample IDs. They exclude envelopes, signatures, transport, source evidence and retransmission. Increasing cells at fixed distinct data leaves the model exactly unchanged and increases uploaded matrices. Additional distinct-user data can help in this matched generator; it does not imply monotonic benefit from arbitrary users, duplicates, poisoned or incompatible data.

## Sparse routing and communication tradeoff

This routing panel uses NumPy and does not invoke the native CellCircuit runtime. Experts and two-node graph are specified in advance. Experts train on eight users, the router fits on four new users, best-single selection uses four additional users, and final evaluation uses twelve different users. A strong fixed cue scheduler, pooled head, flat mean, random router and message ablations remain in the comparison.

| Policy | Final accuracy | Utility at assumed 0 ms RTT | Utility at assumed 50 ms RTT | Head calls | Numeric payload bytes |
|---|---:|---:|---:|---:|---:|
| best_single_validation_selected | 0.688542 [0.632048, 0.745035] | 0.688142 [0.631648, 0.744635] | 0.588142 [0.531648, 0.644635] | 1 | 72 |
| pooled_single_head | 0.672201 [0.616279, 0.728122] | 0.671801 [0.615879, 0.727722] | 0.671801 [0.615879, 0.727722] | 1 | 0 |
| two_head_logit_mean | 0.67474 [0.616049, 0.73343] | 0.67434 [0.615649, 0.73303] | 0.57434 [0.515649, 0.63303] | 2 | 144 |
| fixed_cue_scheduler | 0.946354 [0.938868, 0.95384] | 0.945954 [0.938468, 0.95344] | 0.845954 [0.838468, 0.85344] | 1 | 72 |
| random_sparse_router | 0.688802 [0.638763, 0.738842] | 0.688402 [0.638363, 0.738442] | 0.588402 [0.538363, 0.638442] | 1 | 72 |
| learned_sparse_router | 0.93138 [0.920395, 0.942365] | 0.93078 [0.919795, 0.941765] | 0.83078 [0.819795, 0.841765] | 1 | 72 |
| learned_shuffled_messages | 0.467839 [0.406965, 0.528712] | 0.467239 [0.406365, 0.528112] | 0.367239 [0.306365, 0.428112] | 1 | 72 |
| learned_without_messages | 0.563021 [0.48919, 0.636851] | 0.562821 [0.48899, 0.636651] | 0.562821 [0.48899, 0.636651] | 0 | 0 |
| duplicate_experts_4 | 0.67474 [0.616049, 0.73343] | 0.67434 [0.615649, 0.73303] | 0.57434 [0.515649, 0.63303] | 4 | 288 |
| duplicate_experts_8 | 0.67474 [0.616049, 0.73343] | 0.67434 [0.615649, 0.73303] | 0.57434 [0.515649, 0.63303] | 8 | 576 |
| duplicate_experts_16 | 0.67474 [0.616049, 0.73343] | 0.67434 [0.615649, 0.73303] | 0.57434 [0.515649, 0.63303] | 16 | 1152 |

Latency is an explicit scenario, not an observed network measurement: each remote expert call takes RTT+0.2 ms, calls run in parallel, the learned router adds 0.1 ms, and a local pooled head takes 0.2 ms. Utility subtracts 0.002 per latency millisecond. Numeric payload estimates omit protocol and security costs. Therefore the table identifies a conditional communication tradeoff and cannot establish production throughput or a token reward rate.

Exact expert duplication changes neither outputs nor accuracy while increasing calls and traffic. Shuffled and removed-message ablations test dependence on outputs inside this fixed graph; they do not show spontaneous topology discovery or causal usefulness of an unobserved real-world circuit.

## Representation counterexample

For paired identical observable features with opposing hidden-task targets, the fixed-basis affine MSE is 0.331522 [0.324744, 0.338301]; the conditional-information lower bound is identical. Adding the observable task×feature interaction yields 2.86474e-06 [2.80846e-06, 2.92101e-06] on the paired construction.

This is an algebraic information-loss counterexample, not heldout task performance. Neither direct weight editing, RLS nor better optimization can infer an omitted variable from identical inputs. New task information/features or a representational update is necessary.

## Remaining limitations

This run closes a bounded native numerical fitting/aggregation check and a reproducible research benchmark. It does not close real third-party capture composition, teacher/source authorization, private evaluation infrastructure, Sybil-resistant credit, autonomous cell birth/split/topology learning, continual backbone representation learning, cross-model latent alignment, WAN coordination or an independent foundation-model capability claim. No production selection, learning permission, reward or model publication is granted by these files.
