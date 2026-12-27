# Clarifications and additional cost accounting

The original `PROTOCOL.md` and its primary acceptance thresholds are unchanged.
The first reference run completed before these clarifications. No data split,
solver grid, selected configuration, primary metric or numerical threshold was
changed after inspecting its results.

- GD/Adam stopping uses the exact reference optimum as a benchmark oracle. Its
  objective-gap calculation is inside the timed optimization loop. This is an
  optimization comparison, not a deployable stopping procedure or a claim about
  backpropagation through a learned encoder. Reference construction and tuning are
  reported separately; they are not free production resources.
- Native invocation now retains nonzero exits, malformed output and numerical
  qualification failures in structured receipts. It identifies the executable by
  SHA256 and independently evaluates its Q24 coefficients using integer products.
  Native coefficient rounding and final score truncation remain separate from
  the NumPy feature conversion rule.
- A supplemental seven-repeat experiment measures fitting again from the saved
  fixture: file read and checksum, loading, feature quantization, target creation,
  exact moments, and the selected solver. It uses the previously selected,
  training-only configuration and the same reference stopping oracle. All four
  methods receive the same frozen observations. It does not rerun teacher models,
  the encoder, network traffic, validation, or hyperparameter search; their costs
  are explicitly outside this measured fitting boundary. This extension was
  specified before executing these additional timing repetitions.
- The native CLI sends raw frozen observations to a local subprocess. Its byte
  counts and JSON/process durations are measured locally; they are not a network
  latency estimate or a sufficient-statistic wire protocol measurement.
- A secondary local-average control assigns shard j the prior strength
  `4 * n_j / n` before sample-count-weighted parameter averaging. These local
  objectives sum to the same global objective, so this control separates unequal
  feature covariance from duplicating the entire regularizer at every shard.
  It was specified after the primary reference results and before executing the
  additional control. Both original local-average controls remain in the report.

Timing is machine-specific, uses one BLAS thread and is not CPU-affinity isolated.
The full per-run records, including unfavorable configurations, are retained.
