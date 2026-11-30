# Bounded actual-NDU search over four frozen Q147 rays

This is an execution adapter for the independently reviewed full-objective core in PR7662. The protocol was frozen by a metadata-only revision after independent source review; the original DRAFT remains in `evidence/DRAFT_PROTOCOL.json`. No original checkpoint, cached original readout, or original value DP has been run by this adapter. The four local controls use manufactured inputs and the unchanged original numerical APIs.

The scientific question is whether a bounded search on the four already saved calibration directions improves historical GEN utility. It does not repeat calibration, add a direction, or create fresh evidence. The previous five-arm calibration result remains unchanged, including its negative results.

## Fixed family and objective

There are five independent parent units, in order 11, 23, 37, 53, 71. Each uses its original 32 GEN worlds and the four saved endpoints `RAW_DIRECT`, `RAW_GD`, `ALIGNED_DIRECT`, `ALIGNED_GD`. The same original parent is the center of every ray. The protocol contains the complete model/head commitments for all 25 saved calibration models and all eight original execution/readback commitments.

For each finite nonnegative binary64 parameter word between positive zero and one, each Q word is the correctly rounded exact dyadic affine interpolation between the original and endpoint word. The B49 words stay fixed. Both endpoints retain their exact original words, including signed zero. Every endpoint is checked in the original common ball, `4 * sum(delta_Q**2) <= sum(original_Q**2)`, using exact represented-word arithmetic. Coordinate monotonicity toward an admitted endpoint implies every represented ray point is in that same ball. Each proposed full model is also saved, reread, decoded and checked independently before its actual readout.

The primary objective is the exact rational mean of the 32 **original ordered-F64 initial utility words**. The interval bound uses the same floating recurrence and original stored nonnegative transition weights. It does not renormalize the weights or substitute an exact-real Bellman objective. Negative selected advantages may be compensated elsewhere; no `A >= 0` test filters points or intervals. Exact PDI and the stronger all-state safety condition are recorded as diagnostics.

The original mean/worst threshold values are applied as an explicitly new 32-world GEN acceptance rule: delta of the original F64 means must exceed `1e-8`, and the worst original F64 world delta must be at least `-0.05`. The historical source used 16 selection worlds, so this is not described as an original preregistration for 32 worlds. Acceptance is applied only to the primary mean-best point; failure routes to KEEP without selecting another tested point. Worst delta at least zero is reported separately. No production adoption or fresh-generalization claim is made.

## Actual numerical contract

`numeric_contract.py` checks the original numerical capsule, Python and NumPy binary identities, RN/gradual mode, single-thread process, and the complete NumPy ELF. The independently inspected base and AVX2 add/reduction function windows both implement the literal49 pairwise tree used by the interval core. `NUMPY49_BINARY_REVIEW.json` records their exact machine-code windows and the limits of that static review.

Every original `strict_scores` invocation is observed at its existing `_methods._sum` Python entry. The observer verifies the actual materialized binary64 product array is C contiguous with shape `(chunk, 4, 49)`, `1 <= chunk <= 256`, last strides `(392, 8)`, axis `-1`, and the original default dtype/out/initial/where arguments. The `original_sum_rows_verified` counter counts sample rows; each sample contains four width49 reductions. It verifies the complete chunk sequence and restores the prior unprofiled state in `finally`. It never makes an additional neural readout.

The remaining source premise is explicit: the pinned contiguous fast-axis NumPy iterator invokes a width49 inner reduction with the add identity and the alias/zero-stride accumulator convention. This is a trusted source/arithmetic contract, not instruction tracing or hostile-host attestation. The original baseline and every serialized point additionally pass complete score-word and ordered-value-word replay checks. Those finite replay checks do not by themselves prove the whole parameter family; the source/ELF premise is separately required before actual execution.

## Budgets and complete frontier

Each parent has at most 16 proposed points and 24 interval-bound calls. The new adapter chooses a correctly rounded numerical midpoint, clamped below the upper endpoint for a nonsingleton interval. The two inclusive word intervals still cover the parent interval exactly. This differs from the earlier core's integer-key midpoint; the new coverage and terminal-neighbor control belongs to this adapter revision.

Every point is an original serialized-head readout on all 32 worlds, an original ordered value DP on each world, and an exact PDI certificate. The protocol gives conservative operation counts for the 20,000-state cap. Algorithmic caps are not a promise of completing all work within the elapsed budget. The unchanged qualified single-child owner provides whole CPU 120 seconds and whole wall 150 seconds; the scientific body reserves time for saving and termination. No automatic retry or scientific continuation is permitted.

The initial frontier contains all four complete rays. A branch is removed only after a certified bound is dominated by an actual complete incumbent, or after a completed singleton witness. On point, bound, time, numerical or retention limits, all still-unexplored intervals remain represented with their last valid upper bounds. An uncomputed upper remains unknown. A truncated result reports that unresolved cover and its gap; it does not claim whole-ray or 147-dimensional optimality.

## Raw evidence and cost

The adapter first authenticates all 170 original inputs, the complete previous archive, all 2,445 frames and 25 serialized endpoint models. The current parent then reproduces the original KEEP score and policy/value words. No encoder, teacher target, least-squares, or GD operation is repeated.

Each attempted point saves its complete 196-word head, full serialized model and parameter identity before readout. Every returned score, policy/value/occupancy/raw-gap array and exact certificate is synchronously saved in CURRENT before the next operation. Completed point frames retain all head/model words, array commitments, complete quality reports and PDI certificates. The complete current-best arrays remain in BEST. Old BEST or a completed CURRENT may retire only after the corresponding replacement has been saved, verified and acknowledged. Failed points keep the prefix that was returned; unreturned work and unacknowledged writes remain explicitly unknown.

CURRENT and BEST each have a 4 MiB cap. The complete science output has a 32 MiB cap, including a 2 MiB final-metadata reserve. These are refusal limits, not assumed compression guarantees. A capacity failure preserves the prefix and cannot increase the cap or restart the science. The qualified owner archives only after complete child cleanup. New success still requires external owner/exit receipts and independent whole-archive readback; an inner `COMPLETE` field cannot supply those facts.

Operation CPU/wall totals include their synchronous raw capture. They are inclusive subsets of the whole process cost and must not be added to it again. The failed first local control run is retained: it exposed an incorrect assumption about `_sum.where`, which is actually `True` in the pinned wrapper. Only that guard changed; the second run passed all four controls. The earlier ten core controls were not rerun.

## Execution interface and remaining gate

`run.py` accepts the unchanged owner's four arguments: protocol path, exact protocol SHA256, private config path, create-only science output directory. The config has exactly `fit`, `original_root`, and `calibration`; the last field maps the eight committed prior records to their actual private locations. It contains no scientific parameter choices. Independent source/numerical-contract review and metadata freeze are complete. Actual execution additionally requires full source readback and a single owned request per parent; at this source freeze there are no actual requests or results.

This adapter belongs to the Renewal Q147 historical-GEN research line. It is unrelated to the ScaleNet checkpoint study or the historical frozen Laya/HeptaTrader deployment adapter.
