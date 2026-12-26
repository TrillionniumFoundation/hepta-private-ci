# Combine actual sparse neuron state, source reduction, HIA fitting and CellHead evaluation

The earlier sparse comparisons did not run the new joint native editor.
Rebuild the 7,725 steps from successful training tasks in four independent
domain/teacher partitions. Use the same 64 behavioral bits and one-hot reply
or call. Evaluate pooled and leave-one-partition-out on both assistant-visible
telecom panels with five different feature maps. Always reset at episode
boundaries. Do not expose a future action or any unfiltered user tool event.

1. Original features, preserving all bits.
2. Positive support of the current input only (real top-12 Sparse with zero decay).
3. Positive support of the decayed Sparse state (same config with 1/2 decay).
4. Most recent previous bit vector, zero at start, as a plain memory control.
5. Per-bit decayed sums with decay 1/2, retaining only the highest 12 positive
   coordinates with ties resolved by lower coordinate number. This is a plain
   history filter with the same support budget; count any identity to Sparse.

Use the actual Rust sparse_tick and inspect scope, configuration and receipt
checks. Confirm early rows are unchanged by truncating an episode. Compute
integer statistics per partition. Require exact reduction under reverse order
and after removing each partition, then train with native HIA on each reduced
table and compare Rust logits. No raw panel or parameter release. Prefer the
decayed Sparse representation only if pooled balanced accuracy on both exposed
panels beats the raw, current-only and simple decayed baselines, without lower
overall accuracy on either panel. Give paired task uncertainty, per-class recall,
activation density, head execution and communication scope. This engineering
ablation is on previously seen data. These partitions are not independent users.
