# Native Cell head integration experiment: fixed protocol

This protocol is written before executing the new benchmark. Its purpose is to
connect the existing public-task evidence to the current native learning contract
and solver. It is not another claim of newly collected users, teacher forwards,
network training, or a new foundation model.

## Immutable source and scope

- Repository: `TrillionniumFoundation/hepta-private-ci`.
- Source commit: `e828ef331cb7d99a1d19146be0e1f9329294f345`.
- Source directory: `research/cell_routing_20261226`.
- Reuse the original MASSIVE panel, frozen 63-dimensional `m` representation,
  and the three cached, center-calibrated teacher decisions (`s`, `q`, `m`).
- Reconstruct all three prediction streams and verify their original digests.
  Accept each original training request once when at least one teacher selected
  its benchmark-correct intent. Retain source support bits; no fabricated user
  permission or fresh teacher execution is inferred from these cached records.
- Use the original train/development/test split. Exclude the two published exact
  train/test duplicate language instances from test metrics. Keep all 60 intents.
  Test languages 0–3 were seen during training; languages 4–9 were not.
- Historical test labels were used by earlier research. These are regression
  panels, not a newly independent hidden challenge or payment evidence.
- Original MASSIVE content: Amazon.com, Inc. or affiliates, CC BY 4.0.
  Source attribution: https://github.com/alexa/massive and the source directory's
  `MASSIVE_DATA.md`. This experiment redistributes only cached derived features,
  public task IDs/labels, source-support masks and the provenance manifest.

## Numerical contract

Read original signed int8 features as `x / 31`; round them to signed Q24 with
NumPy nearest-even rounding. Targets are unit one-hot vectors in the original
lexical action order. Append one constant feature; use unit sample weights.
Fit the sum-loss objective

`sum ||y - W phi||^2 + 4 ||W||_F^2`,

including bias regularization. All methods use exactly these Q24 observations,
zero prior and the same objective. Python integer Q48 moments are the independent
reference for the existing Rust exact-statistics contract. This Python code is
research verification, not a second production aggregator.

The existing native head supports at most 16 actions. Decompose the 60 independent
output rows into fixed blocks of 16, 16, 16 and 12. Four heads receive identical
features, samples and regularization. Concatenating their scores is exactly the
same mathematical readout because this quadratic objective separates by output
row. This is an explicit composition of four heads, not an enlarged single head.

## Comparisons and measurements

1. Centralized NumPy solve from exact unregularized moments, adding the prior once.
2. Four non-IID training shards grouped by original training language; exact moment
   merging followed by the same solve. A missing shard is reported, never invented.
3. Uniform and sample-count-weighted averaging of locally regularized heads, both
   retained as negative controls even if a finite test panel happens to improve.
4. Full-batch GD and Adam on the identical cached normal equations. GD step-size
   multipliers: 0.25, 0.75, 1.5, 1.9 divided by the Hessian spectral norm. Adam
   learning rates: 0.001, 0.01, 0.03, 0.1; beta=(0.9,0.999), epsilon=1e-8.
   Maximum 5000 updates. Stop when the quadratic objective gap divided by
   `max(1, optimum objective)` is at most 1e-10. Select using training objective
   alone: fewest updates among converged configurations, otherwise lowest gap.
   Publish every configuration, the spectral setup cost and total tuning time.
5. Seven interleaved warm-run repetitions of the selected cached methods; one
   untimed warm-up each. Record all durations, median and objective gap. Include
   observation loading/quantization, exact moments and validation costs separately.
6. Invoke `head_ridge_fit` for each output block, for centralized and non-IID
   layouts. Query all original rows through the compiled `CellHeadV1`. Save native
   receipts, process wall time, JSON construction/parsing cost, aggregation,
   solve/compile and query durations. Native build time is outside these runs and
   must be reported by the build owner; cached encoding costs are not remeasured.

Numerical acceptance: exact centralized/sharded Q48 moments; maximum native f64
parameter error <=1e-8 against NumPy; byte-identical native Q24 weights and scores
between the two layouts. Report action disagreements after quantization, including
ties. Any tie policy or fixed-point rounding effect remains visible.

## Capability and circuit controls

- Report all intents, languages and semantic domains, not only pooled accuracy.
- Remove email and transport demonstrations and evaluate those unseen semantic
  domains separately. The zero-prior readout cannot be assumed to learn unseen
  actions; record that limitation rather than silently dropping the domains.
- Compare aligned four-head score messages with independently permuted query rows
  within each head. Seeds are fixed at 7, 19, 41, 73 and 101. This is an offline
  message-correspondence control, not measured network traffic or learned routing.
- Exact synthetic controls: a constant representation with target x in {-1,+1};
  opposite teachers with unobserved task identity; repeated regularization; local
  model averaging. Mark these as mathematical fixtures, not public task outcomes.

No training advantage is accepted from kernel timings alone. This experiment can
establish a working native path and bounded numerical equivalence. Fresh user
consent, teacher execution, nonstationary online utility, independent consumption,
wire latency and foundation-model scale remain separate work.
