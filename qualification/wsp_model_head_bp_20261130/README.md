# Frozen-feature head baseline

This module compares gradient fitting of the three original 64-to-16 readouts with direct readout edits. The owner supplies the authenticated model, original cached contrastive objective, fixed paired TRAIN indices and complete F32 feature cache.

The module runs 128 AdamW updates from the supplied heads, using batches of 24 and original microbatches of 8. It retains complete 30-tensor snapshots at 0, 32 and 128, protects all 27 non-head state tensors, and restores every original state word, gradient slot, feature method, temporary hook, source-function reference, mode and RNG state on success or failure.

The snapshot callback is a trusted, source-bound serialization sink. The guard rejects encoder use through the model's forward API during that callback; arbitrary Python callbacks are not sandboxed. Dataset/source identity, non-tensor model configuration, durable output, evaluation and GPU ownership are outer responsibilities.

All tensor-copy work and full body CPU/wall time are retained. The protected-state checks also have separate timing. Do not present the optimization kernel alone as the cost of this implementation.

The six controls use a manufactured trunk and fixed random feature arrays with the previously public original ScaleNet forward and cached/objective functions. They verify real optimization, an independent direct-gradient first step, protected-trunk behavior, partial-work accounting and restoration after failure. They do not load private checkpoints or establish any actual model-quality improvement.

The intended actual study independently crosses the original/recomputed center with the original/analytic head. Head and full-model gradient controls start from the original head at each center, use the same fixed 2,048 pairs, and retain every 0/32/128 result. The analytic head is a regularized whitened multiview spectral solution; it does not solve the contrastive objective. Reused historical held-out data remains descriptive.
