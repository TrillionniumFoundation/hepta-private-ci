# Original-TRAIN64 charge-path ablation, v1

## Motivation and limits

The previously frozen TRAIN64 analysis found 3,186 groups with identical complete state except accumulated charges; 28 groups have different baseline actions and 11 different terminal winners. The theorem for additive future value makes sunk charges irrelevant except for explicitly bounded incremental floating-point fee rounding. This does not apply to clipped cumulative-cost NDU. Removing a shortcut can still damage a trained representation; no positive result is presumed.

Use only the original 64 TRAIN public schedules, the true 608e training-final checkpoint, the fixed 776d reference, and their already emitted native features. No fresh64, VAL, new entropy, teacher retargeting, gradient or optimizer is used. All three programs below are frozen before evaluation; preserve all results, including harms. There is no selection or deployment at this stage.

## Programs

Let cbar be the correctly rounded binary64 value of the exact rational mean of public feature 3 (accumulated charges), across every one of the 29,215 TRAIN states, with each state equally weighted. This is a declared design distribution, not root occupancy. For neuron j, write w_j for its original first-layer charge coefficient and b_j for its bias.

1. zero_charge: set w_j to +0; leave b_j unchanged.
2. mean_anchor_zero: set w_j to +0 and b_j to RN(b_j + RN(w_j*cbar)).
3. mean_anchor_half: set w_j to RN(w_j/2) and b_j to RN(b_j + RN(RN(w_j/2)*cbar))).

All operations follow the explicit Python binary64 sequence above. All other parameters and physical fields remain unchanged. Report actual changed F64 words, L1 and Linf changes, and both the original and candidate full file hashes. The two zero-charge candidates remove the numerical dependence of every hidden preactivation on charges at fixed other input words. An anchored program preserves the ideal-real preactivation at cbar, up to explicitly observed binary64 rounding; it does not promise preservation elsewhere.

## Execution and acceptance information

Use the already qualified, unmodified fixed-reference Rust reader, binary SHA 136cff88894084be49d93dbe04dfc296f7c86a5f8ad5fdd5a67f862793b44adf and implementation 67213cb881d05ba45abe67b4384d359c095f91f305aed69e54e414d873dba24b. Its full-network admission permits these first-layer edits but freezes all nonnetwork fields. It accepts no caller states, features, scores or value labels. The earlier feature-only extraction profile is not weakened.

Exactly three candidates times 32 two-world batches = 96 native calls / 192 candidate-worlds. Preserve every request, response and stderr with file hashes. On each state, bind the returned baseline action/scores, legal set, branches, state and reference endpoint to the old TRAIN extraction. Bind environment graph identity, candidate SHA and compiled source. Sum the reader's preexisting exact-outward quality bounds using rational arithmetic; report each root and the uniform TRAIN mean, all negative/unresolved states, action changes and terminations. No population CI is claimed for this training analysis.

For every charges-only group, report distinct before/after action and terminal winners, and whether the after scores are bit-identical. The zero programs must remove group action disagreement; if they do not, treat it as a failed mechanistic check, inspect the source/inputs, and preserve the result without a retry under altered parameters.

A positive mean is insufficient for the full-state retention contract. Independently check native value DP before describing any program as a qualified improvement. No runtime owner mutation or live adoption is requested by this diagnostic.

## Resource freeze

ROG existing CPU, one core, 1 GiB, 180-second wall / 120-second combined CPU budget. No new GPU allocation: these short proof-driven ablations do not require one, and earlier Colab/Kaggle requests remain separately unresolved. Keep all artifacts in this isolated task root. No retries, extra candidates, altered anchoring, adaptive exclusions or additional test schedules are allowed in v1.
