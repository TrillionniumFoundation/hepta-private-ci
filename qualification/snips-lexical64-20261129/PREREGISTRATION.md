# Frozen public-text head experiment: lexical64 v1

Frozen before any feature encoding, model fitting, development prediction, or held-out prediction on 2026-11-29. Data integrity parsing alone has run. PROTOCOL.json is the normative machine-readable protocol; changes after its published blob identity require a new version and cannot rewrite the original result.

## Question and scope

Can a 64-dimensional, frozen lexical representation support a useful seven-class intent head, and what are the actual process costs of an exact regularized least-squares head relative to a first-order SGD head with the same target? Do additive sufficient statistics preserve the centralized solution under deterministic non-IID partitions? How do the fixed methods retain earlier classes in a preregistered A1 → B → A2 stream?

This is a lexical frozen-feature reference on public text. It is not a MiniLM run, a real-user trajectory run, native Rust execution, whole-model weight editing, a decentralized deployment, or evidence of a new foundation model. MiniLM and production-owner costs remain separate unverified items.

The repository's fast-memory rule is a normalized, decayed, projected delta update. A local squared-error gradient is still a gradient. Closed-form readout fitting does not remove the need to learn or obtain useful representations.

## Immutable source and derived task

Source: sonos/nlu-benchmark at b86ac7f1577868c42158d0dec77db50956046696, CC0 LICENSE blob 670154e3538863b2d9891fd5483160fbdfc89164. The upstream 2017 benchmark is per-intent slot filling; this experiment derives a seven-class intent task by using each file's parent intent as the class and ignoring entity annotations.

The input is exactly the concatenation of each sample's data[].text with an empty separator. The 14 full-training/validation source files total 4,682,783 bytes. Every original byte count and Git blob identity was checked; per-file SHA256 is in DATA_MANIFEST.json.

The original source has 13,784 training rows and 700 validation rows. These counts must not be replaced by counts from another commonly distributed SNIPS dataset.

PlayMusic/train_PlayMusic_full.json contains one raw CESU-8 surrogate pair D83C DF55, representing the pizza character. The connector's text conversion damaged that file even when base64 output was requested. The first integrity gate rejected its 675,355-byte result. A direct, public, exact-commit raw download recovered 675,343 bytes and Git blob 5edfe98915eec8b920c120e6396e93c81ff39556. Only this pinned file permits strict surrogate-pair combination; arbitrary decoding replacement is forbidden. SOURCE_ENCODING_OBSERVATION.json retains the failed conversion and verified recovery.

## Preprocessing, deduplication, and splits

Canonical text is Unicode NFKC, casefolded, with runs of whitespace replaced by one ASCII space and leading/trailing whitespace removed. Training removes empty text, all within-training contradictory-label groups, and duplicate canonical text beyond the lowest source_id. No training choice uses validation labels.

Validation independently removes empty/conflicting groups and duplicates, then excludes every canonical text seen anywhere in original training. Ten distinct canonical texts overlap the source splits (eleven raw validation rows); validation has five excess internal duplicate rows. There are no contradictory-label groups in this source.

The resulting original-training pool has 13,577 unique examples and the final holdout has 685. For each class, the lowest floor(0.2*n) hashes of seed + ':dev:' + canonical text form development data: 2,713 development and 10,864 fit rows. Hash ties use source_id. The final chosen configuration refits all 13,577 training examples. The complete derived row stream has SHA256 28e76c1753a5d3a5965c15487c27afb95c58b7c1708f1a181a4a8d338344379a.

The original validation partition is never used to choose features, hyperparameters, epochs, thresholds, or new follow-up variants. All final and stream-checkpoint evaluations below are declared in advance.

## Frozen feature map

The 64 entries are 32 signed word-hash bins, 31 signed character-hash bins, and one bias.

Words are Python Unicode regex \w+ matches. Characters are all length-3 and length-4 substrings of '^' + canonical text + '$'. The SHA256 input is seed_domain + NUL + token domain + NUL + token; domains distinguish words, character trigrams, and character four-grams. The first eight digest bytes, big-endian, choose a bin modulo the channel width. Digest byte 8's low bit chooses sign: zero positive, one negative.

Each nonzero count channel is L2-normalized separately. Append bias 1.0 and L2-normalize the entire vector. All arithmetic and weights are IEEE-754 binary64. There is no learned vocabulary, IDF, encoder fitting, random projection search, or holdout-dependent vocabulary. The feature-map code and its digest are archived before the first model prediction.

## Primary common objective and methods

For the fixed final training set of N examples, every primary ridge/RLS/SGD comparison uses

J(W) = (1/(2N)) sum_i ||W*x_i - y_i||² + (0.01/2) ||W||²_F.

Targets are seven-way one-hot, including the same label order and regularized bias. No primary weight clipping is allowed.

- Ridge accumulates G = X'X and B = X'Y and solves (G + N*0.01*I) W' = B.
- RLS starts P = I/(N*0.01) and W = 0, then applies the ordinary Sherman-Morrison recursive update. It must agree with the ridge solution within the frozen numerical thresholds.
- SGD uses minibatches of 32 and the unbiased gradient of this same mean-loss objective. Development candidates are eta0 in {0.02, 0.1, 0.5} and epochs in {1, 5, 20}, with eta(epoch) = eta0/(1+0.2*epoch). A fresh PCG64(seed) permutation is used each epoch. Each learning-rate candidate runs at most 20 epochs, retaining the three prespecified checkpoints. Choose minimum development squared error; ties within 1e-12 choose fewer epochs, then smaller eta0. No extra grid points, epochs, seeds, or convergence retries are allowed after results.

Two independent references use the same features and targets and are evaluated with the same raw squared error, accuracy, and head objective, without claiming that they solve the common objective:

- A formula-faithful Python implementation of the repository rule W' = clip(0.9975*W + 0.25*(y-W*x)*x'/max(1,x'x), -8,8), one pass. The immutable source is Hepta d2728b75c8ecf0285f9876748ab8d622ccc2d151, codex-rs/hepta-memory-retrieval/src/fast_memory.rs, blob 3d11de6aa90f3b78d0afeb6f8632a640ecd6846c. It is not a bit-identical Rust execution and excludes the production owner/snapshot/support-chain wrapper. Clip events are counted.
- A class prototype head whose row is the normalized sum of that class's feature vectors; missing-class rows are zero. Scores remain raw linear scores; no probability calibration is claimed.

Argmax ties always select the lowest label index.

## Cells and communication

Cell counts are 1, 2, and 4; label_index modulo cell_count determines membership, so the partitions are deliberately non-IID. No sample is duplicated across cells.

Ridge cells transmit unregularized G and B plus counts and source identities. The reducer checks disjoint source identities and complete coverage, sums statistics, and adds N*0.01*I once. It must match the central solution and classifications. Do not add a ridge prior per cell or average fitted inverses/weights as if that were exact merging.

Prototype sums and counts merge exactly. SGD and delta heads are sample-count-weighted averages for the multicell reference, explicitly an approximate method that need not equal centralized training. RLS is measured as a central recursive algorithm; only sufficient statistics, not inverse matrices, are asserted to merge.

The transport representation is serialized and read back locally; report actual serialized bytes including source identifiers and metadata. This is sequential local simulation. There is no network-latency, cryptographic-attestation, parallel-throughput, or proof-of-useful-work claim.

## Incremental retention

A classes are the first three labels (AddToPlaylist, BookRestaurant, GetWeather); B classes are the other four. Each A class is hash-ranked using seed_domain + ':phase:' + canonical text and divided into a first floor(n/2) half A1 and the remaining A2. The stream is A1, all B, then A2; examples never repeat. Within phases use source_id order.

Ridge/RLS retain additive statistics with one fixed final-N regularization prior across prefixes. The corresponding prefix objective has regularizer final_N*0.01/prefix_N, which must be reported rather than silently called the final mean objective. The SGD stream reference is one pass with the development-selected eta0, constant step per minibatch, and lambda 0.01; it is explicitly an online reference rather than a converged optimizer for each prefix. The delta/prototype references retain their own state.

Evaluate held-out A and B accuracy and squared error at all three prespecified checkpoints. Record update, solve, evaluation, and serialized-state costs. Do not use retention results to choose a new stream, decay, replay buffer, or method.

## Numerical failure rules

Fail the affected mathematical qualification, retain the failure, and do not alter lambda or precision when any of the following occurs: nonfinite arrays; nonpositive ridge system or RLS covariance; system condition number above 1e8; primary weights outside [-8,8]; relative normal-equation residual above 1e-10; RLS-versus-ridge relative Frobenius weight error above 1e-8; merged-versus-central score error above 1e-8; or a classification disagreement under exact source coverage.

The native-rule reference alone clips because clipping is part of that rule. Such clipping must not be applied to ridge/SGD to pass the gate. Report observed condition numbers, residuals, maximum weights, clip counts, and any failures.

## Cold process cost and fixed trial budget

A separately measured development-search run selects SGD's configuration using development data only. Its full cold wall/CPU cost is reported separately and also added to the one-time search-plus-final-fit budget; it is never hidden.

The primary fixed-configuration comparison has exactly 21 blocks, each with fresh processes for ridge, RLS, SGD, delta reference, and prototype at one cell. A seed-fixed permutation followed by cyclic rotation balances method order. Multicell observations use exactly three repetitions for each of 2 and 4 cells for ridge, SGD, delta, and prototype: 129 total timed method processes. No outliers are dropped and no additional trials are added to achieve significance.

Each timed process starts from raw source files on the local filesystem, verifies hashes, parses and derives the frozen rows, computes all features, fits the selected configuration, evaluates, serializes state and any cell packets, flushes/fsyncs, reads back, and writes the report. Parent timing runs from spawn through exit; child CPU and phase timings are also retained. NumPy/BLAS threads are fixed to one before import. Interpreter/import startup, feature encoding, reduction, solve, evaluation, serialization, and readback remain inside the overall cost.

One-time public data acquisition is recorded separately. These are cold processes with an ordinary OS filesystem cache, not cold physical disks. The observed filesystem is recorded; fsync on tmpfs is not evidence of durable disk commits. The research pipeline does not measure production authorization/checkpoint overhead or real-network transport.

## Decision rules fixed before results

Numerical agreement is a separate pass/fail result from accuracy or speed. A useful-head speed qualification requires every numerical gate, ridge holdout accuracy at least 0.70, ridge accuracy no more than one percentage point below SGD, and ridge holdout squared error at most 1.01 times SGD's.

A cold-cost advantage additionally requires paired geometric ridge/SGD ratios at most 0.90 for both CPU and wall time and 95% paired-bootstrap ratio upper bounds below 1.0. Bootstrap uses 10,000 draws and fixed seed 20261130. Report all 21 samples and both distributions regardless of qualification. Multicell timings are descriptive and cannot establish distributed speedup.

Failure of these thresholds is a result. It does not authorize changing the feature map, split, grid, seed, timing boundary, trial count, or acceptance threshold. The report will distinguish exact additive algebra, observed head quality, measured reference-process costs, and the still-open production/MiniLM/foundation-model questions.

## Reproduction

1. Run download_data.py against SOURCE_FILES.json into raw/. Existing files must match exact size and Git blob.
2. Run prepare_data.py to reproduce DATA_MANIFEST.json and derived_rows.jsonl.
3. Verify both published manifest and derived-row SHA256 before any training.
4. Run the separately archived, source-digest-pinned experiment harness with PROTOCOL.json.
5. Retain complete raw observations, unsuccessful cases, immutable configuration selection, and environment metadata.

Source attribution: Coucke et al., “Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces” (2018), arXiv:1805.10190; the source repository's pinned 2017 README and CC0 license govern the downloaded corpus.
