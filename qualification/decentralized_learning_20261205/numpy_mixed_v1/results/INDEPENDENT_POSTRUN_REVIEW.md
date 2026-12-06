# Independent post-run review — original NumPy mixed-precision run

Review time (UTC): 2026-12-06T00:40:42.846092+00:00

## Verdict

**The saved deployed FP32 scores, all candidate selections, all pinned source/artifact hashes, and all encoder feature replays passed independent verification. The original `qr32` and `gram32` labels must be qualified as mixed precision. This run does not establish true single-precision QR or single-precision linear solves.**

The verifier independently loaded saved candidates, original inputs and evaluation data; it did not call the experiment runner's `fit`, `evaluate`, `mse`, or selection logic. It did not change a candidate or generate a new optimization trial. It reused the source-pinned `Network32` implementation, because that implementation defines the claimed encoder.

## Verified evidence

- Pinned source commit: `951e6f06b6b5a0595a3714df7767426f8e71c546`.
- Candidate seal SHA-256: `9278e6804ebb22999df32683c0c04c0489f6d620aedc6d55ac22baf2c81e4181`.
- FIT SHA-256: `68e860cb970adf4d74b3a6ac1f036c6132332e8d6556b06cf4961568b83e7a4a`.
- EVALUATION SHA-256: `408a43ad913c57d80365dd1b52cf8b1dd348ff950b682c1dde5bb29c108b3506`.
- All 115 receipt files, 11 original source closure pins, 3 experiment source files, 12 candidate files and 30 fresh data/feature files match their recorded SHA-256 digests.
- All 12 train and 12 validation encoder feature replays are bitwise equal to the pinned original features; all train-only centers/scales are bitwise equal.
- All 672 eligible candidates' deployed FP32 train/validation MSE values were recomputed exactly; 84 independently recomputed validation argmins match the stored selections.
- All 6 fresh input/target artifacts match exact seeded source-generator replay; all 24 fresh normalized encoder feature arrays are bitwise equal after full recurrence replay.
- All 168 selected-candidate and 168 fixed-lambda fresh deployment scores match exactly (maximum absolute discrepancy 0).
- Recorded phase timestamps put candidate freeze before the fresh-data access marker and evaluation completion; marker and evaluation bind the same candidate seal. These are local reproducibility records, not an independent trusted timestamp or proof of consent/usefulness.

## Precision correction and limitations

NumPy 2.3.5 `numpy.linalg._linalg._commonType` promotes real FP32 inputs to FP64 internally. Its QR uses the `d->d` implementation and casts the result back to the declared result dtype; `numpy.linalg.solve` similarly dispatches the `dd->d` kernel. The original `qr32` thus uses FP32 input/factor quantization around double-precision local and merge QR, followed by an explicit double-precision small SVD. The original `gram32` forms/sums Gram statistics in FP32 but solves the resulting system in double precision before an FP32 output conversion. The deployed head matrix products and coefficient arrays are actually FP32. A separate sealed experiment with explicit single-precision LAPACK dispatch is needed for a true FP32 numerical claim.

Only FP32 candidate coefficients were saved. Consequently this review verifies every saved deployment score but cannot independently reconstruct the exact historical pre-cast FP64 coefficient vectors behind `training_objective64`, `weight_max_error_vs_svd64`, and `train_prediction_rmse_vs_svd64`. Those fields are original run diagnostics; repeating the optimizer now would not make them independently saved historical evidence. The corrected experiment should save those coefficient vectors.

Timing fields are a single short local CPU run, not a robust benchmark or a distributed network measurement. Reference SVD/condition diagnostics, feature extraction, validation, source verification and serialization contribute to total phase wall time. Communication fields count mathematical numeric payloads and separately source IDs, not a measured authenticated transport protocol. Four non-IID shards are simulated partitions of the same 128-row source dataset; there are no independent users, privacy guarantees, Sybil defenses or proof-of-useful-work in this experiment. Fixed encoder/linear-head fitting does not replace full-network backpropagation.

## Mean fresh MSE over three seeds (each arm selects its own lambda)

| Encoder | Population | SVD64 | Gram32 mixed | Gram64 | QR32 mixed | QR64 | Local-head average | L-BFGS head |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hcsn | id | 3.37070561e-05 | 0.00364279357 | 3.37152547e-05 | 3.3805761e-05 | 3.37070561e-05 | 0.000788221295 | 0.000105675 |
| hcsn | ood | 0.000899952455 | 0.0325566606 | 0.000901540761 | 0.000903855754 | 0.000899952455 | 0.00371084374 | 0.00441519659 |
| generic_rewards | id | 0.000179872444 | 0.0101887222 | 0.000179853642 | 0.000179874124 | 0.000179872444 | 0.00231605703 | 0.000231089635 |
| generic_rewards | ood | 0.00400380357 | 0.0547865685 | 0.00400348742 | 0.00400308653 | 0.00400380357 | 0.0124982649 | 0.00444583794 |
| generic_force | id | 0.00116897099 | 0.0537359596 | 0.00116913214 | 0.00116859513 | 0.00116897099 | 0.00523860132 | 0.00117658141 |
| generic_force | ood | 0.0116788053 | 0.150437999 | 0.0116783062 | 0.0116780611 | 0.0116788053 | 0.0195776128 | 0.011467863 |
| tanh_state_matched | id | 0.00104629637 | 0.00547683811 | 0.00104635699 | 0.00104640494 | 0.00104629637 | 0.0185785716 | 0.00193797799 |
| tanh_state_matched | ood | 0.0427590326 | 0.112673872 | 0.042758107 | 0.0427445641 | 0.0427590326 | 0.107043831 | 0.0526292481 |

The same fresh datasets are shared across encoders/methods. These cells of the table are not independent replications; results support this frozen-feature memory-task qualification only.

Verification runtime: 5.570 s. Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0; all declared numerical thread limits were set to one before interpreter startup.

Machine-readable counts, exact hash identities, kernel-source hashes and per-lambda-comparison aggregates are in `INDEPENDENT_POSTRUN_REVIEW.json`. The verifier source is `independent_verify.py` in the same output directory.
