# Independent post-run review — explicit LAPACK v2

Review time (UTC): 2026-12-06T00:42:32.125875+00:00

## Verdict

**All saved deployed FP32 scores, all saved pre-cast coefficient diagnostics, all candidate selections, source/artifact hashes, and encoder feature replays passed independent verification. Source inspection and checked LAPACK dispatch confirm actual single-precision local/merge QR and Gram solves in the designated FP32 arms; the QR arm retains an explicitly declared final small FP64 SVD.**

The verifier independently loaded saved candidates, original inputs and evaluation data; it did not call the experiment runner's `fit`, `evaluate`, `mse`, or selection logic. It did not change a candidate or generate a new optimization trial. It reused the source-pinned `Network32` implementation, because that implementation defines the claimed encoder.

## Verified evidence

- Pinned source commit: `951e6f06b6b5a0595a3714df7767426f8e71c546`.
- Candidate seal SHA-256: `bd28888ad31437db28a81fbae86edcd782ad43360493cc8b14b787ec01d10cb6`.
- FIT SHA-256: `239c7302db0bd707c2aeb7a067a8efb5c571acd27fac3a61edf30d12b7b4ba9b`.
- EVALUATION SHA-256: `a1df75f32b6d4eb79aaca1634c6b9be58c555eb40e2664f3b73bf727a224aebe`.
- All 115 receipt files, 11 original source closure pins, 3 experiment source files, 12 candidate files and 30 fresh data/feature files match their recorded SHA-256 digests.
- All 12 train and 12 validation encoder feature replays are bitwise equal to the pinned original features; all train-only centers/scales are bitwise equal.
- All 672 eligible candidates' deployed FP32 train/validation MSE values were recomputed exactly; 84 independently recomputed validation argmins match the stored selections.
- All 6 fresh input/target artifacts match exact seeded source-generator replay; all 24 fresh normalized encoder feature arrays are bitwise equal after full recurrence replay.
- All 168 selected-candidate and 168 fixed-lambda fresh deployment scores match exactly (maximum absolute discrepancy 0).
- Recorded phase timestamps put candidate freeze before the fresh-data access marker and evaluation completion; marker and evaluation bind the same candidate seal. These are local reproducibility records, not an independent trusted timestamp or proof of consent/usefulness.

## Explicit precision and limitations

The revised source uses `get_lapack_funcs("geqrf", (array,))` and checks the actual typecode (`s` for FP32 and `d` for FP64), then preserves the upper triangular economy factor. The Gram solves similarly check `sgesv`/`dgesv` and reject nonzero LAPACK status. Independent local dispatch checks produce these exact routines and output dtypes. The final small QR ridge solve deliberately uses FP64 SVD; QR32 does not mean that every operation in the full pipeline is FP32. Local FP32 statistics also quantize targets to FP32, while reference objective diagnostics use the original stored targets.

All 672 historical pre-cast coefficient arrays are preserved as FP64 arrays, and cast bitwise to the saved deployment weights. From those arrays and independently replayed training features, all 672 training objectives, 672 reference coefficient differences and 672 reference prediction differences reproduce exactly. All 96 L-BFGS final gradient norms also reproduce exactly. The verifier does not rerun candidate optimization.

Timing fields are a single short local CPU run, not a robust benchmark or a distributed network measurement. Reference SVD/condition diagnostics, feature extraction, validation, source verification and serialization contribute to total phase wall time. Communication fields count mathematical numeric payloads and separately source IDs, not a measured authenticated transport protocol. Four non-IID shards are simulated partitions of the same 128-row source dataset; there are no independent users, privacy guarantees, Sybil defenses or proof-of-useful-work in this experiment. Fixed encoder/linear-head fitting does not replace full-network backpropagation.

## Mean fresh MSE over three seeds (each arm selects its own lambda)

| Encoder | Population | SVD64 | Gram32 (sgesv) | Gram64 | QR32 (sgeqrf + SVD64) | QR64 | Local-head average | L-BFGS head |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| hcsn | id | 3.42506407e-05 | 0.00405349537 | 3.42577356e-05 | 3.43575001e-05 | 3.42506407e-05 | 0.000828174206 | 0.000113897303 |
| hcsn | ood | 0.000924753561 | 0.0316519701 | 0.000926397592 | 0.000927441257 | 0.000924753561 | 0.00352323616 | 0.00437811751 |
| generic_rewards | id | 0.000199851451 | 0.00629765525 | 0.000199861808 | 0.000199826103 | 0.000199851451 | 0.00232341337 | 0.000257848224 |
| generic_rewards | ood | 0.00421131609 | 0.0554692584 | 0.00421096553 | 0.00420824705 | 0.00421131609 | 0.0125468047 | 0.00475637859 |
| generic_force | id | 0.00114442626 | 0.0789027428 | 0.00114425519 | 0.00114431288 | 0.00114442626 | 0.0058730152 | 0.00115780925 |
| generic_force | ood | 0.0120816642 | 0.198392586 | 0.0120802862 | 0.0120773266 | 0.0120816642 | 0.0217906731 | 0.0119036217 |
| tanh_state_matched | id | 0.00105888863 | 0.00475943907 | 0.00105898284 | 0.0010594339 | 0.00105888863 | 0.0197626185 | 0.00187227566 |
| tanh_state_matched | ood | 0.0486636271 | 0.0891400113 | 0.0486622018 | 0.0486473906 | 0.0486636271 | 0.107213812 | 0.0578020187 |

The same fresh datasets are shared across encoders/methods. These cells of the table are not independent replications; results support this frozen-feature memory-task qualification only.

Verification runtime: 5.895 s. Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0; all declared numerical thread limits were set to one before interpreter startup.

Machine-readable counts, exact hash identities, kernel-source hashes and per-lambda-comparison aggregates are in `INDEPENDENT_POSTRUN_REVIEW.json`. The verifier source is `independent_verify.py` in the same output directory.

## Descriptive comparison checks and optimizer limit

QR64 and centralized SVD64 have bitwise-identical deployed FP32 coefficient arrays in all 96/96 lambda candidates, and equal selected-candidate fresh MSE in 24/24 encoder/population cases. The maximum historical FP64 coefficient discrepancy before deployment casting is 1.22722667584e-08; exact coefficient equality is a finite-precision observation about the FP32 arrays, not a claim that the intermediate FP64 arrays are identical.

True single-precision local/merge QR beats the FP32 Gram route in all 24/24 own-lambda fresh comparisons and all 24/24 comparisons at the centralized-SVD-selected lambda. Across individual cases, QR32 changes selected fresh MSE relative to SVD64 by -0.591% to +2.295%. Packed numerical payloads from all four shards are 5,616 bytes for QR32 and 5,600 bytes for Gram32, excluding the separately counted common 4,096-byte source-ID list and unmeasured framing/authentication overhead. These figures describe this bounded task, not arbitrary distributed workloads.

Only 2/12 validation-selected L-BFGS candidates report success; 10/12 reach the 1,000-iteration cap. Across the full L-BFGS grid 55/96 candidates report success. Therefore the observed solver timing and error differences cannot establish an equally converged optimizer speedup, and they are not a comparison against full-network BP. The local-head-average baseline is worse than centralized SVD in 24/24 selected fresh comparisons, providing concrete counterexamples to unweighted local-weight averaging as an exact global fit.

Machine-readable values are in `COMPARISON_DIAGNOSTICS.json`, generated by `comparison_diagnostics.py`.
