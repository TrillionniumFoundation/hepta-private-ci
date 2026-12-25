<!-- Repository packaging note; the experimental README below is copied unchanged. -->
> This repository includes `public-digits-source-and-results.tar.xz` (279,376 bytes; SHA-256 `53ba736305aa385595811328282dcd94e4fb36d81f06db122e0908744e504dd7`). It retains all 254 source/result/protocol/data/log files from the full experiment plus `SOURCE_SUBSET_MANIFEST.json`, for 255 file members. It omits only the executed ELF `native-binary/digits_head_compare` (4,089,496 bytes; SHA-256 `c47939cac76c3972348a24233436bb601f07da6c45044d73c8ac14d56a3f2279`). The complete original archive, including that ELF, is `hepta-public-digits-qualification-6b5e.tar.gz` (1,839,495 bytes; SHA-256 `863eff6fc308f928086196973fa604d71b6a0db98ffa89d1565e6f19c224cc58`), retained separately as the research attachment. The repository archive is an explicit subset, not a claim that the ELF is included. No evidence is split into blobs or added to an allowlist. Measurements below refer to the exact original executed source and ELF, not a post-format rebuild.

# Frozen public-digits native head qualification

## Finding and scope

This experiment demonstrates actual numerical weight learning, native artifact serialization, file cold loading, generation-bound re-encoding, and held-out prediction for a bounded Hepta affine head. On one predeclared public digits split, native parent-regularized ridge and the specified full-batch linear-head gradient descent baseline both classified 232 of 250 held-out rows correctly (92.8%). Their old-class retention was 184 of 200 (92.0%), compared with the unchanged parent's 194 of 200 (97.0%). That five percentage-point decrease exactly meets the inclusive predeclared retention limit. There were twelve newly incorrect old-class predictions and two recovered predictions, a net loss of ten; this is not an absence of forgetting.

Seven fixed local measurement pairs reproduced the frozen predictions and artifacts. Median complete-child CPU time was 9.311 ms for ridge and 227.780 ms for GD. The median paired CPU ratio was 24.4035. Charging public-data preparation, parent construction, and GD's required reference-ridge evaluation produces a separate accounting ratio of 2.60265. The latter uses one-time preparation/reference costs measured outside the quiet performance window; it is not a second, fully remeasured end-to-end benchmark.

The baseline is **exact-line-search, full-batch linear-head gradient descent on an identical quadratic objective**. It is not an optimized baseline for every gradient method and does not measure large-model backpropagation. This experiment contains no real users, cross-user adoption, production inference-control owner, consent event, network training, circuit formation, payment, or proof-of-useful-work acceptance.

## Frozen inputs and publicly attributable data

The source is the 57,523-byte `digits.csv.gz` bundled in scikit-learn tag `1.8.0`, containing 1,797 rows, each with 64 pixel values and one class. The gzip was independently fetched from the official repository using the GitHub connector and matched both its SHA-256 and Git blob identity to the installed resource. The archived source and provenance are `digits.csv.gz` and `PUBLIC_SOURCE.json`.

- Public source: <https://github.com/scikit-learn/scikit-learn/blob/1.8.0/sklearn/datasets/data/digits.csv.gz>.
- Dataset description: <https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html>.
- Original dataset attribution: Alpaydin, E. and Kaynak, C. (1998), Optical Recognition of Handwritten Digits, UCI Machine Learning Repository, <https://doi.org/10.24432/C50P49>, CC BY 4.0.
- Source gzip SHA-256: `09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22`.
- Source Git blob SHA-1: `e191a13019b607d4477d1031503ab46218e21040`.
- Protocol SHA-256: `ec1198d88585f9df3df181c3946c2fb6f52b6454162480e64040ce995d4a268f`.
- Split-index SHA-256: `c3f7d6e2c236cbbbc27e71aac83b7964f04e8950056c04c39246e0edd3d7fb41`.
- Frozen-row SHA-256: `6a8a3d1b174f9e9a771e4c4b8ef80402aa40285352f0a5f0bc38cff50eb435b8`.

The protocol and split identities were saved before any model fit or prediction. Within each digit class, rows were ordered by SHA-256 of `hepta-digits-v1|20261130|<original-zero-based-row-index>`, after deduplicating identical pixel content. No duplicates were found. Rows were consumed sequentially into the following disjoint sets:

| Set | Class allocation | Rows | Purpose |
| --- | --- | ---: | --- |
| Parent | 25 per class, digits 0–4 | 125 | Construct the shared parent head |
| Adaptation | 25 per class, all ten digits | 250 | Fit every candidate |
| Development | 10 per class, all ten digits | 100 | Frozen GD checkpoint selection |
| Held-out | 25 per class, all ten digits | 250 | Evaluate selected candidates |
| Retention | 40 per class, digits 0–4 | 200 | Check old-class accuracy |

`split_indices.json` contains original zero-based row identities, and `frozen_rows.json` contains the actual selected public pixels and labels. A total of 925 distinct rows is used. This is a public row split, not a split by authentic user or writer identity. The full JSON is parsed at startup. Held-out and retention labels are not used in candidate selection, and their predictions begin only after `SELECTION.json` is persisted; the data is not physically sealed or unread beforehand.

## Identical model and objective

Every arm uses the same 64-input affine native `CellHeadV1`. Pixels are divided by 16, exactly representable in Q24, using the declared identity driver through an actual `SharedEncoderOwnerV1`. Ten action outputs have one-hot digit labels; the additional trainable value output has target zero. The uncertainty row remains zero and frozen. There are 715 trainable parameters: 11 output rows times 65 augmented input coordinates, including bias. The full head has 780 parameters including the frozen uncertainty row. This is a declared fixed pixel representation, not a learned encoder.

The zero head starts at generation 1. The common parent is trained on the 125 parent rows by native ridge with lambda 1 and advances to generation 2. Each comparison arm formally constructs generation 3. In particular, no-op copies the parent's numerical weights into a valid successor-generation head; a generation change alone is not learning.

Both learned arms optimize:

```
SUM_i ||Theta [x_i; 1] - y_i||² + ||Theta - Theta_parent||²
```

There is no division by the training count, and the bias receives the same parent regularization. Ridge constructs `H = ZᵀZ + I` and `b = ZᵀY + Theta_parent`, uses the native bounded FP64 solver, and freezes the result into Q24. The GD baseline builds the same sufficient statistics, starts from the same parent, computes `g = H theta - b`, and uses the exact quadratic line step `alpha = (gᵀg)/(gᵀHg)`.

The only GD checkpoints are 64, 256, 1,024, and 4,096 steps. Each is Q24-frozen, written to a real file, synced, read back through `CellHeadArtifactV1::from_bytes`, re-encoded with a fresh owner at the candidate's generation, and evaluated through the native integer head. Selection uses the first checkpoint with normalized algebraic residual at most `1e-7` and development accuracy no more than one percentage point below ridge. No additional steps, restarts, lambda choices, splits, or seeds were added after observing results.

The random control uses one fixed SplitMix64/Box-Muller direction over all 715 trainable coordinates. Its pre-quantization update norm matches the ridge update norm. There is no resampling. After Q24 freezing the norms are 2.3896453943039377 and 2.389645386459008, a difference of approximately `7.84e-9`. Both the random arm's reference norm and GD's reference development score require the ridge run; that dependency cost is explicit.

## Outcomes, including the retained negative controls

| Arm | Held-out correct | Held-out accuracy | Retention correct | Retention accuracy | Held-out MSE | Retention MSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent/no-op | 122/250 | 48.8% | 194/200 | 97.0% | 0.0758875170 | 0.0155354873 |
| Same-norm random edit | 103/250 | 41.2% | 156/200 | 78.0% | 0.1561929506 | 0.1021837943 |
| Native parent ridge | 232/250 | 92.8% | 184/200 | 92.0% | 0.0340117657 | 0.0317322458 |
| Full-batch linear-head GD | 232/250 | 92.8% | 184/200 | 92.0% | 0.0340117609 | 0.0317322151 |

MSE is the sum of squared Q24 output errors divided by `rows × 11 × 2^48`; native outputs and frozen targets are used, not FP64 substitutes. Native parameter and output validity succeeded without clipping. Ridge and GD each achieved 244/250 adaptation accuracy and 91/100 development accuracy. The random direction degraded both held-out and old-class performance, while the numerical no-op changed zero trainable coordinates. These controls support the narrower conclusion that the supervised update direction matters on this dataset.

Both learned arms pass every predeclared gate: at least 80% held-out accuracy, no more than five percentage points retention loss, at most one percentage point difference in pair accuracy on either final set, and at most 1% relative pair MSE difference on either set. The retention condition passes exactly at its boundary. A stricter no-forgetting gate would fail.

The three unsuccessful GD checkpoints are preserved and charged:

| Cumulative GD steps | Normalized gradient residual | Development accuracy | Eligible |
| ---: | ---: | ---: | --- |
| 64 | 0.0013196045701 | 90.0% | No |
| 256 | 0.0002892506529 | 90.0% | No |
| 1,024 | 0.0000189810099 | 91.0% | No |
| 4,096 | 0.0000000469804 | 91.0% | Yes |

The convergence threshold forced the final checkpoint even though earlier development accuracy was close. This does not show that 4,096 steps are necessary for every useful gradient baseline. Accelerated GD, conjugate gradients, optimized libraries, early stopping under a different predeclared objective, and large-model fine-tuning were not compared.

## Cost accounting and formulas

All comparison runs use the same Rust release ELF, original workspace release profile, one CPU affinity, and one thread. The seven pairs alternate ridge/GD order; the two controls are included in every pair. All 28 children completed successfully and exactly reproduced the frozen head identities and final prediction records. No outlier was removed. For example, the first ridge CPU observation was 15.205 ms, and GD's fifth wall observation was 267.223 ms; both remain in the ledger.

| Arm | Complete-child CPU median | CPU observed range | Complete-child wall median |
| --- | ---: | ---: | ---: |
| No-op | 7.418 ms | 7.205–8.251 ms | 8.058 ms |
| Random | 7.598 ms | 7.236–7.770 ms | 7.869 ms |
| Native ridge | 9.311 ms | 8.821–15.205 ms | 10.005 ms |
| Linear-head GD | 227.780 ms | 226.175–232.358 ms | 228.474 ms |

Complete-child costs include process startup, reading the frozen dataset and parent, fresh owner feature construction, Gram construction and all optimizer work, every failed GD checkpoint and its freeze/file/cold-load/development evaluation, final freeze/file/cold-load, native training/development/final-set prediction, and result writing. They exclude the original source compilation and separately reported common dataset/parent preparation. CPU is the parent-observed delta in child user plus system CPU; wall uses a monotonic clock. Native receipt costs are diagnostic subcomponents, not substitutes for process costs. Some recorded stage timers include their sub-stages and must not be summed together.

For pair `i`, the reported primary CPU ratio is `GD_child_cpu_i / ridge_child_cpu_i`; the reported statistic is the median of the seven ratios, 24.4035012351. The wall counterpart is 23.7215805267. These are median paired ratios, not ratios of the two separately computed medians.

Common public-data preparation cost was 125.137 ms CPU and common parent construction was 5.925 ms CPU, totaling `C = 131.062 ms`. GD and random additionally need the reference ridge, `R = 7.059 ms CPU`. The separately reported standalone workflow accounting uses:

```
ridge_i  = C + ridge_child_i
gd_i     = C + R + gd_child_i
random_i = C + R + random_child_i
noop_i   = C + noop_child_i
```

The median of `gd_i / ridge_i` is 2.6026515071 for CPU and 2.5865716543 for wall. This is explicit cost allocation using actual measured common/reference costs. It does not represent an additional repeated execution series. The common and reference measurements took place during functional qualification, outside the later shared-host quiet window. Therefore the cleanest timing evidence is the raw complete-child comparison, accompanied by this cost accounting and its qualification.

The only build succeeded in 30.638606933 s wall and is reported separately. Across functional qualification and formal measurement there were 38 children, zero failed child processes, 2.177068 s observed child CPU, and 2.229249447 s observed child wall. Across eight GD runs there were 32 evaluated checkpoints: 24 ineligible and eight eligible. Ineligible checkpoints are retained in `gd-attempts.json` and included in child costs. A failing checkpoint is not mislabeled as a failed subprocess.

Cold loading means an actual artifact file write/sync/read and fresh native decode in tmpfs. Operating-system caches were not flushed. This does not measure cold physical storage or an independent machine's import path. Seven pairs on one shared machine are a local engineering observation, not a population-level speed guarantee.

## Native and evidence identities

`NATIVE_SOURCE.json` records eight source/build files and the executable. Its hashes were captured after successful compilation and before functional qualification or predictions. There is no separate timestamped pre-build source-hash record; that limitation is explicit. The archived `native-source/` files match the recorded source hashes, and `native-binary/digits_head_compare` matches the recorded ELF hash. No algorithm source, binary, protocol, split, gate, or budget changed during qualification and measurement.

- Native example SHA-256: `8b67fe6d75a8dc9642e70f3794f1167be7b5ea699c7a2ab10af522e284e80789`.
- Executed ELF SHA-256: `c47939cac76c3972348a24233436bb601f07da6c45044d73c8ac14d56a3f2279`.
- Frozen selection SHA-256: `a072cd01b413901927700129767df8658ae669bf19f991baa40f1e9b314a4628`.
- Measurement input manifest SHA-256: `e9a9b105235debc530799f5214bfb3acf7152e88b04f4da8d634a51385c5de2a`.

`MEASUREMENT_INPUTS.json` binds the frozen protocol, rows, split, source gzip, selection, source manifest, exact preparation/orchestration scripts, and parent/reference artifacts and results before timing. The runner verifies those identities and the ELF before executing the fixed series. The post-experiment `report_results.py` performs only aggregation, integer/rational gate evaluation, and row-by-row comparisons; a subsequent reporting clarification distinguished twelve regressions plus two recoveries from the net accuracy loss, without changing any model, measurement, or gate.

## Files and reproduction

The complete archive contains the source data and split, protocol, exact executed native source and ELF, original build log and command, selection, every child stdout/stderr/result/cost, each unsuccessful GD checkpoint and artifact, prediction rows, native receipts, final summary, and a hash inventory. `ADD_EXAMPLE.patch` adds only the native example to a repository with the dense-head API already installed; it adds no dependencies and changes no production trainer. It preserves the executed unformatted source. A later repository formatter pass is a separate source presentation step and must not be described as a new measurement.

To recompute only the summary after extracting this archive, run:

```sh
python report_results.py
```

The summary resolves measured results relative to the archive, while retaining the original absolute command paths in the historical ledger. It does not execute training or add repetitions. To rebuild the native example in the original Hepta workspace with the dense-head library installed, use the recorded command:

```sh
cargo build --release --locked -p codex-hepta-neuron --example digits_head_compare
```

Exact source inputs are in `native-source/`; `Cargo.toml` and `Cargo.lock` were unchanged. A fresh experiment must use a new output directory, rerun the same data preparation with scikit-learn 1.8.0, retain the same protocol/split identities, and create its own source/ELF/build and selection manifests. The exact original orchestration script has environment-specific `WORK` and `BINARY` paths; they can be rebound when importing the module in a new runner, without altering the frozen experiment record. The native executable itself accepts explicit paths:

```text
digits_head_compare MODE DATA_JSON PARENT_JSON REFERENCE_DIRECTORY OUTPUT_DIRECTORY PHASE
```

`MODE` is `parent`, `ridge`, `gd`, `random`, `noop`, or `eval`; `PHASE` is `fit` or `all`. Run parent and candidate selection in `fit` mode first, persist the candidate identities, then evaluate the held-out sets. A fresh run is a new result and must not overwrite this archive or be used to retroactively choose a different protocol. The archived orchestration refuses to repeat qualification or append extra formal measurement pairs in its existing output directory.

## What this closes and what remains open

This closes a narrow implementation/evidence gap: a real, bounded affine Hepta head can be updated by parent-regularized closed-form fitting, persisted and cold-loaded, and evaluated at the correct generation; on this public fixed task it learns useful predictions with a measured advantage over one explicitly defined linear GD baseline. It also shows a same-size random update does not explain the benefit.

It does not close real authorized user trajectory capture, a production owner that binds visible context to authenticated supervision, revocation-aware cross-user adoption, useful-work attribution, adversarial validation, circuit routing utility, learned representations, or foundation-model scaling. A training method that is fast for 65 augmented features and 11 output rows does not automatically remain fast or well-conditioned for a large nonlinear model. Actual authorized contextual host integration and long-horizon retention remain separate engineering and scientific work.
