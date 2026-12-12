# Continuous calibration and one independent final evaluation

This is a new adaptive development experiment. The completed original kernel-router experiment at `1f53dbb7b34b622ea68947f21635201d868cb665` retains its actual result: all 56 frozen candidates failed, no candidate was selected, and no independent final data was scored.

An exact posthoc diagnostic of the retained development predictions found two usable integer-threshold intervals between the old seven grid points. This protocol is deliberately written after seeing that diagnostic. Calibration scores therefore measure tuning on observed development data; they are not independent generalization evidence.

## Frozen development procedure

Reuse the original four native router artifacts, original parent and child, and original immutable training-only integer Cauchy encoder. Do not fit another model. For each of eight ridge/child-variant pairs, enumerate all integer threshold intervals within inclusive ±2^24 on which every row's route remains constant. Ties switch together under strict margin > threshold. Preserve every interval and every failure.

Keep only intervals with zero regressions among parent-correct old rows and at least 48/60 correct new rows. Rank by new correct count, old correct count, inclusive interval width, literal candidate name, and endpoints as specified in PROTOCOL.json. Select the mathematical floor midpoint of the winning interval. Confirm the selected route with actual native inference on the same 160 development rows. Then publish the exact selection, protocol, native source and model-artifact hashes before a separate final-only invocation.

The original native predict command keeps its seven-point restriction. A distinct predict_calibrated command will expose the new explicitly bounded integer domain and a distinct result schema. This protocol-only commit has not executed that new command.

## Independent final pool

The existing input-only freeze in [#7705](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7705) reserves all 3,823 original UCI optdigits.tra rows. The freeze found no pixel duplicates with any of the 1,797 previously used images. It contains 1,921 old-class and 1,902 new-class rows. Exact public-source and canonical-pool hashes are included in PROTOCOL.json.

Only the single published candidate is evaluated. Its intact route must keep every parent-correct old prediction correct and get at least 1,522/1,902 new rows correct. All three interventions and a label-isolation control are retained. They cannot replace the intact candidate or rescue a failed main gate. No refit, threshold adjustment or second-choice candidate is allowed after reading final outcomes.

Failure remains failure and consumes this holdout for this epoch. Success would be one public digits-domain result, not a new foundation model, learned topology, real-user trajectory-learning result, end-to-end training speed advantage, or authorized reward.
