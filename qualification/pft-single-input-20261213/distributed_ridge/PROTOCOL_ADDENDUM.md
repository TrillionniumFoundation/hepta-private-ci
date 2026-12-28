# Engineering amendment after a recorded strict-gate rejection

The original PROTOCOL.md and both actual Gram receipts are immutable. The initial strict controller check rejected the pair before any dual or B recovery: identical X/S/class bytes produced alpha 0x1.86ceaccdf2c5cp+7 on ROG and 0x1.86ceaccdf2c5dp+7 on Mac. This is a one-ULP cross-platform FP64 reduction difference. The original protocol did not pass unchanged.

Both already computed unregularized Gram matrices are reused without recomputation. They are independent of alpha. The coordinator's original static_head.problem result on ROG, alpha=195.4036621435979, hex=0x1.86ceaccdf2c5cp+7, is now the sole target regularizer. The original data, rank, rho, labels, gaps, column assignment, central comparator and qualification thresholds are unchanged. There is no test or calibration data access.

canonical_problem.json carries the exact ROG binary64 round-trip identity and all original source/input/array bindings. canonical_adapter.py verifies its hash, verifies the original worker.py hash, and wraps only problem metadata validation and alpha publication. All non-alpha metadata must still match exactly. A local independently recomputed alpha may equal the canonical value or its immediately adjacent FP64 neighbor; it is recorded but never used as a second objective. No existing receipt bytes are rewritten.

The adapter returns the canonical alpha and canonical problem descriptor for all subsequent solve/recover/compare stages. Consequently the actual dual and both B receipts bind the same canonical alpha. A separate adapter stage receipt binds the adapter source, this amendment, canonical JSON, original worker source, observed local alpha, and unchanged core-stage receipt SHA256.

The root coordinator explicitly accepted this repair before the dual execution. This is a post-observation engineering correction to heterogeneous-host metadata handling, not a preregistered first-attempt success and not hyperparameter selection. The original strict rejection remains evidence.

