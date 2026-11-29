# Public lexical64 head study: exact statistics merging, speed qualification not met

## Result

All 129 preregistered cold-process cases completed successfully. Numerical consistency, repeatability, and the stated useful-head quality gate passed. The preregistered full-cost speed qualification **failed**.

Ridge fitting was about 31 times faster than the selected SGD head's fitting phase, but the complete cold process improved by only about 7% in this run. The required improvement was at least 10% for both child CPU and parent wall time. The observed improvement is retained; it is not reported as zero, and it is not upgraded into a passed qualification.

The experiment also demonstrated exact sufficient-statistic merging for 1, 2, and 4 non-IID cells with the same frozen features. Four-cell ridge retained the centralized predictions, while sample-count-weighted averaging of locally trained SGD heads reduced this task's held-out accuracy. This is a local sequential simulation, not a real-network throughput or proof-of-useful-work result.

The complete frozen analysis is [RESULTS_SUMMARY.json](RESULTS_SUMMARY.json). All 760 raw evidence files, totaling 20,893,047 bytes, are preserved in the logical binary archives indexed by [BUNDLE_INDEX.json](BUNDLE_INDEX.json).

## What was frozen before the experiment

The preregistration was published in commit c2157b904884925eaffade5491ca15ed36f8ec77. The final source, including the corrected pre-spawn unknown-outcome claim, was published in a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0 before any feature encoding, fitting, or prediction.

The harness manifest SHA256 is b13d9b6146ce4e89b662ccce55d5011d155bd3c9312c1bc45f59c1c995b14098. The 129-case schedule SHA256 is 377bd4fdeda6bf6ad9813124fa7d03bd0606b471873f619a93d7ebd9d9c07258. The seven original preregistration/data files were not changed.

Only the development split selected SGD's configuration from the fixed three learning rates and three epoch checkpoints. It selected initial learning rate 0.1 and 20 epochs. The selection was then published in commit 82a55b7cfb35068d835b87a2aa0910b90fb23c6f before the timed held-out runs. Its exact observation SHA256 is a40e683ec02911c06cc5e9b8a745df26a7fe2f3d07fb3bd7b50b619a4e5a4080.

The feature map, split, regularizer, candidate grid, seeds, 21 primary blocks, three repetitions per multicell case, bootstrap, and acceptance thresholds stayed unchanged. No outlier was removed and no case was rerun to improve a result. See [PREREGISTRATION.md](PREREGISTRATION.md), [PROTOCOL.json](PROTOCOL.json), and [HARNESS_MANIFEST.json](HARNESS_MANIFEST.json).

## Public data and the derived task

The source is [sonos/nlu-benchmark at b86ac7f1577868c42158d0dec77db50956046696](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines), under its pinned CC0 license. The original experiment is per-intent slot filling. This study derives a seven-class intent task by taking the containing intent as the class and concatenating data[].text with an empty separator; entity annotations are ignored.

The fourteen original files contain 13,784 training rows and 700 validation rows, totaling 4,682,783 bytes. Every original Git blob, byte count, and SHA256 was checked. These are the counts of this exact source, not the counts of another SNIPS distribution.

| Stage | Examples |
|---|---:|
| Original training | 13,784 |
| Training after canonical-text deduplication | 13,577 |
| Development split | 2,713 |
| Development-fitting split | 10,864 |
| Original validation | 700 |
| Final deduplicated, disjoint holdout | 685 |

Canonicalization is NFKC, casefolding, and whitespace normalization. Training has 207 excess duplicate rows. Validation has five excess internal duplicates and ten distinct canonical texts overlapping original training, corresponding to eleven raw validation rows. There are no contradictory-label groups. No training example was selected or removed using a validation label.

A real transport-integrity failure was retained: the original PlayMusic training JSON contains one CESU-8 surrogate pair for U+1F355. Text conversion by the connector changed the bytes even when base64 output was requested. The first result failed its byte-count/Git-blob gate. A direct public raw download at the pinned commit recovered the exact original 675,343 bytes. Only that exact blob permits strict combination of its valid surrogate pair; arbitrary replacement decoding is forbidden. [DATA_MANIFEST.json](DATA_MANIFEST.json) and [SOURCE_ENCODING_OBSERVATION.json](SOURCE_ENCODING_OBSERVATION.json) contain the full evidence.

## Common target and comparison

All primary ridge/RLS/SGD methods use the same immutable 64-dimensional representation: 32 signed word-hash bins, 31 signed character 3/4-gram bins, and a regularized bias. Each nonzero channel and then the complete vector are L2-normalized. The encoder has no learned vocabulary, fitted projection, IDF, or pretrained neural model.

For N training examples, the common head objective is:

J(W) = 0.5 mean_i ||W x_i - y_i||² + 0.005 ||W||²_F.

The head has 7 × 64 = 448 weights in binary64. Ridge solves the regularized normal equations. RLS applies a recursive update with the same final-N prior. SGD uses the selected, frozen minibatch schedule. No primary clipping was allowed.

The other two methods are explicitly independent references. The prototype head uses normalized class feature sums. The delta reference faithfully implements the repository's normalized, decayed, clipped formula in Python for one pass. It does not execute the Rust implementation or production owner/snapshot/support-chain wrapper.

### Central held-out quality and cold cost

Accuracy is measured on the same 685 held-out examples. Times below are medians of the 21 fresh processes for each method. Fitting is an internal phase; it is already included in overall cold time and must not be added again.

| Method | Accuracy | Raw squared error | Fit phase | Cold wall | Child CPU |
|---|---:|---:|---:|---:|---:|
| Ridge | 84.0876% | 0.450209 | 4.654 ms | 1.574879 s | 1.574380 s |
| RLS | 84.0876% | 0.450209 | 260.512 ms | 1.815232 s | 1.814171 s |
| SGD | 83.5036% | 0.450264 | 144.318 ms | 1.697937 s | 1.695404 s |
| Delta formula reference | 14.0146% | 1.576837 | 214.561 ms | 1.791730 s | 1.783701 s |
| Prototype | 82.4818% | 2.017167 | 1.960 ms | 1.557818 s | 1.557174 s |

Ridge classified 576 examples correctly, versus 572 for SGD. That four-example difference is a point estimate, not evidence of universal superiority. SGD's training objective was only 0.013589% above ridge's, so the comparison did not obtain a large fitting gap by leaving SGD grossly underoptimized.

Prototype outputs are raw linear scores, not calibrated probabilities. Its squared error is the declared raw-score metric; its much larger value should not be mistaken for a comparable probability-calibration test.

The delta reference predicted the final source-ordered class for all held-out examples and had zero clipping events. Its constant decay, single pass, and class-grouped source ordering are material parts of this result. This does not establish that the native fast-memory product is generally ineffective, and it is not a native Rust performance measurement.

### The registered speed decision

The primary comparison uses paired geometric ridge/SGD ratios, rather than dividing the two marginal medians.

| Measure | Geometric ratio | Fixed 95% paired-bootstrap interval | Registered threshold |
|---|---:|---:|---|
| Child CPU | 0.929677 | [0.914935, 0.945199] | Ratio ≤ 0.90, upper bound < 1 |
| Parent wall | 0.929938 | [0.915082, 0.945491] | Ratio ≤ 0.90, upper bound < 1 |
| Child + measured parent CPU, supplemental | 0.929674 | [0.914928, 0.945187] | Not substituted for the primary CPU measure |

Thus this run observed roughly 7.0% complete-process savings, with the paired intervals below parity, but did not reach the registered 10% magnitude requirement. Mathematical and quality gates passed; cold-cost and combined useful-head-speed qualification are false. The coordinator independently recomputed the three geometric ratios from all 21 pairs and matched the frozen analysis within 1e-14.

The main cost was feature encoding, about 1.25 seconds per process. The ridge fitting phase was about 31 times faster than SGD's fitting phase, while that phase occupied only a small part of complete cold execution. RLS was slower than SGD in both its fitting phase and complete cold process here. An algebraically exact recursive method is not automatically the fastest implementation.

The separate development search cost was 2.022949 seconds of parent wall and 2.020257 seconds of child CPU. Search plus the median selected-SGD cold fit was 3.720886 seconds wall and 3.715661 seconds child CPU. These one-time costs are disclosed; adding search to the denominator after seeing the result is not used to change the registered speed decision.

## Non-IID cells: statistics and parameter averages behave differently

Cells are assigned by label_index modulo cell_count. This deliberately creates strong label skew. Ridge cells transmit unregularized G = X'X and B = X'Y; the reducer sums them and adds the global Nλ prior once. Prototype sums/counts also merge. Local SGD and delta weights are sample-count-weighted averages, explicitly approximate references.

| Cells | Ridge accuracy | SGD weighted-average accuracy | Prototype accuracy | Delta weighted-average accuracy |
|---|---:|---:|---:|---:|
| 1 | 84.0876% | 83.5036% | 82.4818% | 14.0146% |
| 2 | 84.0876% | 77.5182% | 82.4818% | 14.0146% |
| 4 | 84.0876% | 59.5620% | 82.4818% | 33.2847% |

For four-cell ridge, maximum score deviation from the central solution was 1.4988e-14 across the full encoded corpus, with identical classifications. RLS-versus-ridge relative weight error was 5.7627e-15. The regularized system condition number was 29.6846, and the largest absolute ridge weight was 0.763467, well inside the unchanged ±8 bound.

The actual four-cell ridge serialized wire size was **581,476 bytes**. It includes four full 64 × 64 Gram matrices, four 64 × 7 cross-statistic matrices, all 13,577 identities at 32 bytes each, and packet metadata. One cell's unregularized G/B matrices alone occupy 36,352 bytes. This implementation did not use a packed triangular Gram representation; a theoretical 19.75 KiB statistic estimate is not the measured wire size. The corresponding two-cell total was 507,970 bytes.

These cells execute locally and sequentially. The study measures packet serialization/readback and aggregate method cost, not real network transfer, concurrent worker throughput, or scaling with independent users. The source-ID checks demonstrate disjoint routing and full input coverage. They do not prove that a cell computed truthful statistics, that labels are correct, or that a reward represents useful work.

Exact statistics merging also requires a shared feature basis, preprocessing, target definition, regularizer, and numerical contract. This result does not support arbitrary averaging of heterogeneous model weights or an automatic guarantee that more cells improve a model.

## Incremental retention is useful but incomplete

The stream has 2,947 A1 examples, 7,682 B examples, and 2,948 A2 examples. A consists of the first three classes; B consists of the remaining four. Examples do not repeat. Ridge/RLS retain all observed sufficient statistics with the fixed final-N prior.

| Method | A accuracy after A1 | A accuracy after B | A accuracy after A2 | B accuracy after B | B accuracy after A2 |
|---|---:|---:|---:|---:|---:|
| Ridge / RLS | 97.6431% | 78.1145% | 92.2559% | 82.2165% | 77.8351% |
| Prototype | 96.2963% | 90.5724% | 89.8990% | 76.5464% | 76.8041% |
| One-pass online SGD reference | 32.9966% | 0.0000% | 37.0370% | 24.7423% | 0.0000% |
| Delta formula reference | 32.9966% | 0.0000% | 32.9966% | 24.7423% | 0.0000% |

Ridge and RLS matched numerically at all three prefixes. Their exact retention of statistics did not preserve every earlier prediction: adding B reduced A accuracy substantially. Prototype retention was stronger at that checkpoint despite a different head objective and score scale.

This stream changes the observed class set, class frequencies, and the effective mean-loss ridge regularizer by design. It does not isolate one forgetting mechanism. The online SGD reference here is one ordered pass, distinct from the shuffled 20-epoch optimizer in the primary comparison. These results must not be generalized into a claim that all SGD implementations forget, or that exact statistics eliminate interference.

The complete checkpoint costs, regularizers, matrices, scores, and numerical gates are in [RETENTION_RESULTS.json](RETENTION_RESULTS.json) and the three retention evidence archives.

## What this establishes about closed-form learning

A frozen-feature linear head can be fit without iterating an optimizer, and its sufficient statistics can be added across disjoint partitions. This run provides a reproducible public-text example of those properties with nontrivial held-out accuracy.

It does not show that learning a deep representation can be replaced by editing a small readout. The repository delta rule is a local squared-error gradient update with normalization, decay, and projection; calling it a fast-memory rule does not make it non-gradient. The original feature map in this experiment is deliberately lexical and fixed. There was no transformer, MiniLM encoder, generative agent trajectory, hidden-layer credit assignment, or foundation-model training.

The positive algebraic result therefore closes a limited reference-level question about additive head statistics under one common basis. It does not close representation learning, teacher-quality transfer, task routing, trustworthy contribution verification, reward correctness, real-network cost, or emergent neural-circuit organization.

## Execution and measurement limits

The runtime was Python 3.12.14, NumPy 2.3.5, and OpenBLAS 0.3.30 on Linux x86_64. Six math-thread environment variables were set to one before worker imports. This was a shared container with CPU affinity covering nine logical CPUs, not dedicated bare metal. Readable cgroup quota files were unavailable and are reported as such.

The coordinator asked other agents to defer heavy local Cargo builds during measurement. Static reading, downloads, small I/O, and GitHub operations continued. This coordination was not a verified exclusivity guarantee and arrived during the run. It did not cause any sample to be discarded or repeated.

Each timed worker reread, hashed, parsed, and derived the raw inputs, recomputed the feature matrix, fit its frozen configuration, evaluated, serialized state/packets, fsynced, and read back. No encoded-feature cache was used. OS file caching remained ordinary.

Parent wall runs from just before spawn through child exit/pipe completion. Child CPU is the RUSAGE_CHILDREN user-plus-system delta for that sequential child. Parent CPU is separately recorded. Pre-spawn claim costs are also separate; final parent journal writing is outside the case wall interval. Internal phases are diagnostic components, not additional costs to add to the overall process.

The filesystem was tmpfs. The fsync and byte readbacks are real on that filesystem; they are not proof of persistence across host failure. Production owner checks, permissions, snapshot validation, support-chain hashing, and real-network transmission are outside this Python-reference measurement.

A separately timed public acquisition into a fresh local destination fetched all fourteen original files in 13.322410 seconds wall and 0.093342 seconds CPU; every local cached flag was false. This says nothing about upstream HTTP cache freshness. [EXECUTION_BOUNDARIES.json](EXECUTION_BOUNDARIES.json) retains these limits.

## Evidence completeness and verification

The raw set contains all 132 process records: one development search, 129 scheduled method cases, one retention process, and one frozen analysis process. All returned exit code zero. It includes every claim, stdout log, observation, model state, held-out score array, cell packet, retention checkpoint, acquisition record, and execution-boundary record.

The final process journal has 132 entries, 573,383 bytes, and SHA256 cca181008964fe1e1b4583bf6a29090f15f4eb03c92aef69049da90cc0c57817. Its first 403,148 bytes exactly match the mid-run checkpoint already preserved as Git blob 18e93ab59328f1195d781f34e1c5bc3b9ba6657f. [CHECKPOINT_CONTINUITY.json](CHECKPOINT_CONTINUITY.json) records that continuity.

The raw files are grouped into twelve independent binary tar.xz archives by complete logical evidence type. No raw file is split or omitted, and each occurs exactly once. Every archive is below the unchanged 512,000-byte file limit; the largest is 273,992 bytes. No lint allowlist or gate was relaxed. The global raw-file manifest SHA256 is 6a790b72af073bd5456da2d80e7fedffa41454c1e69952a882616af2746137db.

Run the read-only verifier after obtaining this directory:

~~~sh
python3 verify_evidence.py
~~~

It validates every binary archive hash, every decoded member, complete coverage, and all original payload hashes without rerunning models. The frozen harness and upstream source-download recipe remain available for an independent full reproduction. Reproducing the protocol would be a new run, not a replacement for these retained observations.
