# Conditional F32 ACT reachability from actual captured representations

This qualification adds a native verifier for a bounded ACT edit family at 42 actual, retained Laya representations. The standalone Rust executable accepts the original complete model admission request, a SHA-bound capture report and the complete captured H256 words. It computes its own norms, margins and rounding bounds. It does not accept a caller's claimed margin or proof values.

The actual request passed: both declared families retain action 0 on all 42 rows, conditional on the fixed hidden representation and the stated RNE32 expression profile. The native result matched 475 exact rational values and 42 integer norm caps from an independent Python `Fraction` implementation. Twelve deliberately invalid requests were rejected. These results allow a planner to discard this bounded ACT family for these bound rows; they are not a model-quality improvement or a universal claim about Laya.

This change is stacked on PR #298 at `52a899ca9888f50103f4bef2ed44926ff6eb0a72`. It preserves the original exact-real GELU schema and uses the existing checked 8,192-bit integer kernel. It adds no MCP registration, activation, checkpoint write or production-pointer authority. The qualified executable is a small standalone crate; this qualification does not claim a build of the entire Runtime.

## Mathematical scope

Let `h` be one of the complete captured F32 hidden vectors, treated as an exact vector of dyadics. The ACT base matrix and bias are the actual stored F16 values. The new candidate profile permits rank-one F32 factors `A[1,64]` and `B[2,1]` only on the first 64 columns, with exact Euclidean factor norms at most one. All admitted words must be finite, and every hidden coordinate must satisfy the interface cap `abs(h[j]) <= 2^32`.

The two independently evaluated families are:

| Family | Exact matrix center | Radius |
| --- | --- | --- |
| Original | Zero LoRA update | `||W||_F / 200` |
| Current | Exact unrounded product of the supplied current factors | `||W + B_current A_current||_F / 200` |

The radii concern the exact, unrounded effective matrix update. The factor cap and hidden cap are constraints of this new profile, not properties proved for every model or every deployed optimizer.

The expression profile computes the base dot product and bias plus the two-stage LoRA dot product. It permits addition trees and fused operations within the reviewed expression, assumes round-to-nearest ties-to-even with gradual underflow, and counts at most 644 rounded primitives per output. With `u = 2^-24` and `eta = 2^-150`, the verifier forms the exact quantities

```
gamma = 644 u / (1 - 644 u)
underflow_bound = 644 eta / (1 - 644 u)
U_r = sum_j abs(W[r,j] h[j]) + abs(b[r])
E_r = gamma (U_r + H_upper) + underflow_bound
```

Here `H_upper` is an exact upward bound for the norm of the first 64 hidden coordinates, obtained by an integer square-root grid check. The margin loss over each effective-matrix ball is bounded by `(99/70) H_upper R_upper`, where `99/70 > sqrt(2)`. The corresponding reference margin minus this loss and both output error bounds must be strictly positive. A nonpositive bound is inconclusive. The proof includes a finite-intermediate bound and does not treat a small effective `BA` alone as evidence that arbitrary factor gauges cannot overflow. [MATH_PROFILE_v1.md](MATH_PROFILE_v1.md) contains the complete argument and its assumptions.

The two centers remain distinct. The native implementation reconstructs the current exact `BA` and checks the current reference factors against the same factor caps before using it as a center. It also binds the actual option count `k=7`, the reviewed first-64-column mapping, the complete safetensors layouts and all source witnesses.

## Actual inputs and capture

The original full ACT slice has 397,208 bytes; the current six-tensor adapter has 9,988 bytes. The parent adapter contains the original four scorer tensors. The original 42 full feature files remain part of the native admission request. Every complete input is SHA-bound, with complete shape, dtype, extent, overlap, finiteness and fixed-layout checks. The verifier reconstructs and hashes the full 42 by 772 ACT input array from the original feature bytes and compares it with the capture report.

There was exactly one new small-head capture, in one private Kaggle CPU execution. It evaluated the ACT head on the existing 42 inputs, with the scorer and upstream representation fixed. It performed no backbone forward, backward pass, optimizer step or weight edit. A byte-only derived input package was used to fit the cloud wrapper's 2 MiB source limit: a separate extractor first verified the original ZIP, all complete feature files and their layouts, then copied the exact `act_input`, `original_act` and `marker_mask` tensor slices. The cloud job checked that derived package and its receipt; it did not claim to revalidate omitted original tensors. The native proof subsequently admitted the original full features again.

The original saved `original_act` values include the incumbent ACT LoRA. Under the captured Python 3.13.18 / Torch 2.11.0+cpu backend, current logits matched 33 of 84 saved words, or all words in 6 of 42 rows. The maximum absolute difference was `0.0003662109375`. Bare-base logits matched no full rows or words and differed by at most `1.4625244140625`. These are measured comparisons; no bit identity with the old backend is asserted.

The capture report names selected backend files, but that list is not a complete execution closure or a formal proof of opaque BLAS/GELU conformance. The native verifier checks the capture receipt's internal identity consistency. Authentication of the original cloud execution was performed separately by the owner and is not granted by a caller-supplied receipt.

## Completed qualification

| Check | Observed result |
| --- | --- |
| Rust unit gates | 17/17 in each of all-features and no-default-features configurations |
| Formatting and Clippy | Passed; Clippy checked both feature configurations |
| Release executable | Built offline with the locked dependencies and Rust 1.95.0 |
| Actual native proof | Both conditional families proved for all 42 rows |
| Independent arithmetic | 475 exact rational comparisons and 42 integer grid-cap comparisons passed |
| Actual admission controls | 12/12 rejected on the intended contract boundary |
| Minimum original-family remaining margin | Approximately `2459.259729584834` |
| Minimum current-family remaining margin | Approximately `2456.6052421319177` |
| New neural/graph work during proof qualification | Zero head captures, neural forwards, graph DPs, gradients or holdout rows |

The independent implementation decodes IEEE words to exact Python fractions and derives the arithmetic itself. It does not read native margins as a teacher. Comparisons use exact rational values, including the full denominator and dyadic exponent; general JSON representation equality is not substituted for exact arithmetic.

The twelve controls cover an unexpected caller margin, hidden SHA mismatch, wrong hidden extent, NaN hidden word, hidden-coordinate cap, false capture scope, wrong capture source, wrong reconstructed input hash, reordered feature identities, excessive A norm, excessive B vector norm and wrong `k/255`. They are temporary private rejection requests, not edits applied to the actual model.

### Cost and failed attempts

Costs are retained per phase; the proof's cost is not used as a substitute for setup or capture cost.

| Phase | Child or phase CPU seconds | Owner CPU seconds | Wall seconds |
| --- | ---: | ---: | ---: |
| Actual Kaggle capture, complete child | 9.338948 | 0.053377 | 13.262683 child |
| Local byte-only request preparation | 0.196766331 | Included | 0.199383039 |
| Successful native build v3, all six commands | 18.023175 | 0.028874899 | 18.599566015 |
| Actual native admission and proof alone | 0.065663 | Included in qualification row below | 0.071710851 |
| Complete Fraction + proof + 12 controls | 0.609961 | 0.604818619 | 1.398712314 |
| Complete private evidence packaging | 0.471950712 | Included | 0.534530473 |

The proof qualification's final aggregate gate passed the frozen 20 child CPU-second / 60 wall-second limits. The successful build passed its final 110 child CPU-second / 280 wall-second gate. Timed child wall includes stdin delivery and excludes parent request construction; the owner measurement covers its own preparation, validation and final budget gate. Final receipt serialization is excluded as stated in the receipts. Cloud preparation, account/readiness calls, artifact transfer and historical experiments are separate costs.

Earlier attempts are preserved:

- The first formatting preparation lacked the repository's `hard_tabs = true` configuration; it consumed 0.0409735 CPU seconds. The corrected formatting preparation consumed 0.03819527 CPU seconds.
- Build v1 was terminated by an incorrectly short 30-second outer job lifetime. The completed formatting command used 0.09399 child CPU seconds; interrupted compilation CPU and owner CPU are **unknown**, not zero. The original terminal job and subsequent absence of owned children were reconciled before another build was allowed.
- Build v2 compiled successfully but passed only 15 of 17 tests. Two tests compared different exact representations of zero as JSON objects. The three affected assertions were changed to check an exact zero numerator and a valid positive canonical denominator, while retaining exponent validity. No production arithmetic changed. This failed build cost 8.153683 child CPU seconds plus 0.005728175 owner CPU seconds, with 8.175138514 wall seconds.
- The build runner was also corrected to test the final aggregate cost after its last command before declaring PASS. The successful v3 used the reviewed smaller budget. The production `factor_f32.rs` SHA remained unchanged throughout these corrections.

The retained 42 rows were already inspected during previous work. This qualification adds a native conditional certificate, not fresh generalization evidence. Prior Laya work separately included complete-model CPU forward and local training comparisons; the present qualification does not rerun them.

## Identity and replay

| Item | SHA-256 |
| --- | --- |
| Production `factor_f32.rs` | `167845c01948df1af28be27b94d2fd992063fd57cb99b59bb368c7544485101a` |
| Qualified named-source manifest | `24c9ae7a11b5b44ae3c8a2690814b14ec89dd504c8bddcef7f6cdaa42a3d21d1` |
| Qualified 890,168-byte executable | `cea2643f0a6f76c281f248608e19ec0cef15c15aab2e06f6969c7aa4192e57e3` |
| Actual complete request | `9ee5495a0790792036e32a0acb3203fc8c463b2943ba327d2252528759c4d41b` |
| Native actual response | `af90a8fd482cf50558b2661e732602c9a62ce93f001c689df1116012cc7cd715` |
| Independent Fraction output | `af3ee1b841389a2f771ab8f0be2ca2845a6fc175e9d3a216e7eb30682a9bdbc0` |
| Captured H256 raw words | `1afb89003cf698db3a5a875c18f2db77c5108ae177ac3bd507c6d7152cd3b3a9` |
| Original capture report | `b597f8bc689bf8c2e7c46b25b19059418f4b354a8ba5da3d8f8bb59e46a925d4` |
| Complete private native evidence archive | `b63b7bcae1273f7c8b6400c169019c83cac25196cf9db334f26a5e68d232bcf4` |

The public packet includes the exact frozen qualification owner, independent reference, mathematical profile, protocol, build plan, aggregate results and failed-attempt records. Actual checkpoint contents, original features, captured hidden words, row-level margins, and full private request/response traces are excluded from the repository.

Run normal synthetic checks from `crates/laya-act-reachability-native` with the commands documented in the crate README. The frozen actual owner takes an owned root directory argument and expects its declared private artifacts, exact executable and plans. It intentionally refuses to reuse an existing output directory or substitute identities. A replay on another machine must use a separately identified relocation protocol and preserve the original evidence; editing recorded paths or hashes does not recreate the historical execution.

## Remaining boundaries

The report explicitly leaves false: opaque-backend expression conformance, native authentication of the cloud execution, native recomputation of H from the entire model, stored-F32-effective-matrix-ball coverage, equivalence to the deployed F64 norm filter, joint scorer or representation-edit coverage, full 321M inference or universal no-go, complete execution-closure binding, and production eligibility. A future bridge for any of these requires its own assumptions, admission checks and qualification.

The certificate is an inexpensive planner presolve for one precisely bound family. It does not replace whole-policy value gates, checkpoint transactions, rollback, durable owner preflight or independent source-law provenance.
