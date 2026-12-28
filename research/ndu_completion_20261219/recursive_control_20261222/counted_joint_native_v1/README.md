# Qualified integer-count and immutable joint-model Riccati evaluation

The original bounded common-clock kernel now has a separately identified empirical count-law interface and a direct immutable JointWorldModelV1 adapter. The six changed files are published on the normal code branch at 21b6343be7136ac76556500a9f2a964f0c8793a3.

## Actual native qualification

| Stage | Original desktop H identity | Result |
| --- | --- | --- |
| Isolated preparation | 1a2ba7fb848-49c7-2d15 | Exit 0 |
| Scoped NDU test | 1a2ba8491b8-49c7-2dc6 | 227/227 passed; zero skipped |
| Scoped fix | 1a2ba8a299e-49c7-2ea6 | Exit 0 |
| Formatting | 1a2ba8c3ca8-49c7-2efc | Exit 0 |
| Final capture | 1a2ba8d4945-49c7-2f1b | Exit 0 |

The 227-test run includes the previous 211 tests plus eight counted-law and eight joint-model tests. It is one actual run. Its nextest test segment lasted 15.523 seconds; this excludes compilation, preparation, fix and formatting. No tests ran after fix/fmt.

The local Git base was 80c6fd8e5464e23587d62ad3c16ba2122ab88f7f with the exact qualified Riccati source overlay. Root had already published that parent overlay as 47eb21856141407325ff2097c3b71cb140cfe87e. Neither the old qualified directory nor its target was modified.

All five original H operations, complete durable terminal states, full stdout/stderr and failures of observation are retained in ORIGINAL_ACTUAL.json. The original bundle is 38fec74bf6073eeccefe202f0846dd039a7fc047: 2,846,984 bytes, SHA256 41ba8027f6c03627b2f785cfb3167c7c9c00af35f82e0c7b2c08605110856c85.

Root performed 186 independent retained-evidence checks. These reconstructed all process streams, the 555,173-byte source capture from nine version-bound chunks, all twelve final files totalling 137,471 bytes, and three exact forward/reverse deltas. The fix/fmt delta has 38 hunks; Git-base to final has 14; qualified-parent to final has seven across six files. This is review of actual records, not another test execution.

## Preserved numerical and joint-law semantics

The count-law evaluator admits up to 1,024 original atoms and 16,384 samples. Counts are positive integers with exact total mass. It retains original source and conditional-law identities and computes outward means without substituting rounded ProbabilityQ32 values. It does not compress a 65-or-more-atom distribution into the old uniform 64-world mask.

The joint adapter asks the immutable model for the actual prediction; it does not accept a detached externally supplied prediction. It joins complete continuations canonically on exact next-state and outcome keys. The outcome is a join key and is not automatically added to a continuation that already represents the full terminal objective.

Preferences, projected clock, cumulative cost and terminal fees preserve the existing numerical semantics. The copy reservation is charged before the model prediction clone. The caller's shared work counter remains cumulative across calls and errors. These are declared structural units, with cooperative cancellation and limits; they are not physical timing, measured allocation, utility-fee calibration or owner MAC counts.

Meaningful native cases cover full sample/atom limits, 65 retained atoms, fractional raw means, nonpoint intervals, exact fixed points, incomplete mass, duplicate and mismatched continuations, canonical joint matching, model/dataset/source binding, cancellation before prediction, cumulative work on failure and avoiding a second subtraction of terminal fees.

## Source and publication review

Only one fix was recorded: removing a final redundant context clone in the counted-law test's last struct update. Prior array elements still clone the context, and the last element moves it; no subsequent context use is present. Other changes are formatting and import order. Exact original deltas and warnings remain available.

The four new files have 267, 333, 239 and 393 lines after formatting. Their ordinary code commits change 267, 333, 239 and 429 lines. Thin common/lib registration is in the final commit after all new files are present. Every final published file was read back in full.

Cargo.toml, Cargo.lock and BUILD inputs did not change. The Bazel lock equals the qualified baseline byte for byte. The conditional dependency-refresh gate therefore did not require a new Bazel run.

A retained observation regex initially missed the left-padded test numbers 1 through 99. The actual log already contained all 227 passes. Only that parser was corrected; no Rust, log, fixture or scientific experiment was rerun to change the result.

## Remaining integration

This qualification establishes the single-action immutable-model to counted-Riccati evaluator. The existing F32 owner Riccati method still accepts its original uniform-world complete table. A direct complete five-action counted table, cumulative paid-fee/clock ledger, frozen action binding and original owner selection/ACK integration remain the next implementation work.

The mathematical cost-state and value-of-computation results are retained in the sibling evaluation_cost_consistency_v1 and value_of_computation_v1 directories. They explain why failed evaluation cost persists and why a table computed before a fee cannot simply be reused after payment.

Actual natural encoders/decoders, population-law calibration, causal or counterfactual identification, held-out multimodal quality, measured physical cost and a full HIA numerical backend are separate. A complete empirical count law establishes its stated finite numerical objective; it does not establish those additional properties or that required remote CI has passed.
