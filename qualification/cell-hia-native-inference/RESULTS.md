# Native linear inference: finite qualification and retained regression

Execution date: **2026-12-14, America/New_York**.
Formal status: **PASS_FINITE_NATIVE_INFERENCE_AND_RETAINED_REGRESSION**.
Reviewed source and protocol were frozen at
[`616e2c1794badfeca74f1a612eef00a3b04f12ad`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/616e2c1794badfeca74f1a612eef00a3b04f12ad)
before the formal run. The frozen manifest and all four covered source files
remain unchanged.

## Result

The HIA function computes the signed Q48 dot-product accumulator, rounds its
Q24 logit once, and selects the binary class directly from the accumulator.
Its emitted machine code was called through the borrowed-byte ABI. Every
response matched the independent exact Fraction oracle byte-for-byte.

| Panel | Cases | Completed native calls | Outcome |
|---|---:|---:|---|
| Fixed numeric corpus | 397 | 794 | 368 accepted, 29 rejected as specified |
| Previous frozen candidate and old observations | 4,096 | 8,192 | All archived choices preserved |
| Formal total | 4,493 | **8,986** | Every case executed twice with identical results |
| Separate development smoke | 8 | 16 | 7 accepted and 1 late-coordinate rejection |

The numeric corpus covered every width from 1 through 256, maximum positive and
negative sums, cancellation, half-even ties and neighboring values, tiny margins,
zero controls, seeded vectors, reversal, and invalid lengths/header/coordinates.
One rejected case was stopped by the foreign-buffer size guard; the other 28
were rejected by Core. Every rejected frame preserved its original bytes, and
all adjacent canaries remained unchanged.

The following recorded cases demonstrate why selection uses the unrounded
accumulator:

| Exact Q48 accumulator | Rounded Q24 logit | Native class |
|---:|---:|---:|
| 1 | 0 | 1 |
| -1 | 0 | 0 |
| 0 | 0 | 0 |

## Retained-data interpretation

The original archive and both selected NPZ members passed their pinned hashes.
The five candidate parameters remained
`[12631769,16455633,-34226729,7916317,-970537]` in signed Q24.
All 4,096 native decisions agreed with archived `decision_native`; all also
matched the stored goal labels. That 4,096/4,096 goal agreement describes an
already evaluated synthetic panel, and is **not a new holdout result**.

Exact rational checks found no sign changes from feature quantization. All
4,096 rows satisfied the sufficient-margin condition in the README. The minimum
absolute native Q48 accumulator was `802535949660981`. No parameters, samples,
thresholds, or labels were fitted or selected during this regression.

## Build and evidence identities

Both the separate development build and the formal build emitted identical
Core, machine-text, object, and shared-artifact bytes. The compiler was the
clean pinned Hepta checkout `1f42d962952a9ab76ac9d09be453d074e587b7fb`.
The hosted Python HIA assembler produced Core, the direct backend emitted native
machine code, and GNU ld linked the shared object. Build receipts retain their
compile-phase status; the separate runtime report supplies the finite execution
observations.

| Artifact | SHA-256 |
|---|---|
| Frozen protocol manifest | `496fc67ddf4c7de54f52c18f31bf2f92a4364d23b1fd8e93de688369842dbd60` |
| HIA source | `88e28ad51f9801f0cbdb11ef0d8049a9e4d7f1b0e2f04eb386cf329c2a455f68` |
| Core | `3275fb82a8c92c5cd225d77cab3971bba1931d2368c48bf9d638a8f70b7b7795` |
| Machine text | `8b0968bc60ba023bcdcc3a6d50021c8537b9462ef817c6d0d3cbfb657b5568ee` |
| Shared artifact | `f8f821cacd077b054a7f6c7fc3cda6f78472651782a328d5f854b94bfe64ef1a` |
| Formal raw case stream | `8d228c0b93e0c0be71947825c048b1169485da42dbb0413b86d20628d18a95e4` |
| Evidence archive | `e19c186e544cc6d58f02fd7881df7b88720f77dfec3fb0a45583cd95c2819297` |

[REPORT.json](evidence/run_01/REPORT.json) includes host/compiler modules, both
build receipts, input identities, counts, and regression outcomes.
[EXECUTION.json](evidence/run_01/EXECUTION.json) retains the exact command and
source-freeze identity. The 1,217,031-byte
[raw archive](evidence/run_01/raw_native_inference_run.tar.gz) contains 22 files,
including both runs' raw frames, snapshots, reports, Core, object, and shared
artifacts. Every member was re-read and matched against
[MANIFEST.json](evidence/run_01/MANIFEST.json) after packaging.

## Closed scope and remaining work

This execution closes the native bounded linear-head inference arithmetic and
its implementation regression on the existing five-parameter candidate. The
classifier's accumulator, rounded logit, and final choice now come from HIA
machine code. Sigmoid probability calculation is outside this interface.

Production agentd dispatch, parameter adoption, encoder and recurrent-model
execution, HIA-native training of other Cell families, broader task validation,
and editor improvement remain separate work. The result establishes neither
seven-class system superiority nor RSI. Runtime time, energy, or GPU performance
were not compared. The mandatory repository formatter was attempted but `just`
was unavailable on the host; no Rust files were changed by this package.
