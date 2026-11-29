# Frozen lexical64 SHA mapping cache: prospective engineering study

**The public holdout has already been observed in PR7415. This is a new engineering experiment about identical input, feature, weight and score bytes. It is not a new generalization evaluation.** The only candidate is a bounded cache of deterministic SHA256-to-bucket/sign mappings inside the existing lexical encoder. No learning rate, epoch count, regularizer, feature definition, label, split, model or acceptance threshold may be selected from these results.

This registration is prepared before invoking the candidate encoder, any new model fit, or any formal timing case. The remote source commit and HARNESS_MANIFEST.json will be frozen before execution. Source review and coordination with existing native builds must finish before the measurement window; no native job is killed to create that window. Syntax parsing and software/configuration inspection are preparation, not candidate runs.

## Prior result and independent identities

The [first study](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7415) preserved all 129 scheduled trial outcomes. Its [frozen algorithm source](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0/qualification/snips-lexical64-20261129) and [complete results](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6feb91546c97db12ebc3408a53ee0051ed73bb07/qualification/snips-lexical64-20261129) remain unchanged.

Ridge's local fitting loop was about 31 times faster than the selected SGD head, but its paired complete cold child CPU ratio was 0.9296774195377047 and wall ratio was 0.9299383087620409. Both failed the registered ratio threshold of 0.90. Encoding was the major measured phase. This motivates a specific engineering question; it does not permit rewriting that earlier negative qualification.

| Identity | Frozen value |
| --- | --- |
| Original algorithm source commit | a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0 |
| Original result commit | 6feb91546c97db12ebc3408a53ee0051ed73bb07 |
| Original harness manifest SHA256 | b13d9b6146ce4e89b662ccce55d5011d155bd3c9312c1bc45f59c1c995b14098 |
| Original selection bytes SHA256 | a40e683ec02911c06cc5e9b8a745df26a7fe2f3d07fb3bd7b50b619a4e5a4080 |
| Original derived stream SHA256 | 28e76c1753a5d3a5965c15487c27afb95c58b7c1708f1a181a4a8d338344379a |

BASELINE_SOURCE_MANIFEST.json pins all 17 earlier source/registration files. The new code imports the original features(), fitting implementation, diagnostics, persistence/readback and paired bootstrap without editing them. BASELINE_SELECTION.json is an exact copy of the old selection receipt. Its old harness hash must match the old source, independently of the new harness identity. The new harness identity is stored in new claims and observations. No receipt is rewritten to pretend that the old selection was made with new code.

BASELINE_RIDGE_OBSERVATION.json and BASELINE_SGD_OBSERVATION.json preserve first-study reference observations. EXPECTED_IDENTITIES.json records their hashes and expected feature, target, final weight, heldout score, shape and role-count identities. Every new case must match its appropriate old reference. The baseline is the original encoder called from a common new wrapper; it is not a reimplementation of that algorithm.

## Single candidate

The cache stores only a deterministic feature bucket and sign. It stores no model state, labels, complete feature vectors or heldout predictions.

| Setting | Fixed choice |
| --- | --- |
| Slots | 8192 |
| Layout | Direct-mapped list of keys and 8192-byte value array |
| Eligible token length | At most 64 UTF8 bytes |
| Full key | One-byte word, char3 or char4 domain tag followed by the complete token bytes |
| Seed namespace | Original seed prefix retained by the cache instance; each features() call creates a fresh instance |
| Slot index | CRC32(full key) bitwise AND 8191 |
| Hit test | Complete byte-key equality |
| Collision | Compute original SHA256 mapping and replace that slot |
| Long token | Compute original SHA256 mapping without caching |
| Value | Original bucket in bits 0 through 5; original negative sign in bit 6 |
| Statistics | Eight fixed unsigned 64-bit counter entries |
| Hard retained cache bound | 1,048,576 bytes |

CRC32 selects a cache slot only. It never selects the semantic feature bucket or sign. The original SHA256 prefix/domain/token input is recomputed on every miss and bypass. Different domains cannot alias as a hit. Different seeds cannot share entries because the instance is newly created for every invocation and keeps its own original prefix.

The candidate retains the original word order, char3/char4 order, offset order, individual float64 additions/subtractions, channel normalization, bias and final normalization. It performs no aggregation of repeated tokens and makes no change to floating-point precision. Both methods import the same candidate module, so import overhead is common even when the baseline arm does not instantiate a cache.

The runtime memory check counts the cache instance, complete list storage, bytearray storage, complete counter array, retained prefix, one None singleton and every retained key object. The structural maximum assumes 8192 separately allocated 65-byte keys. The runtime checks the actual high-water key-byte counter against that maximum. This is a bound on the retained cache object graph. Shared class/module objects, transient lookup and report objects, the encoder, feature arrays, training arrays and process RSS are outside that bound. Peak process RSS is separately recorded. No claim is made that transient allocations vanish.

CRC calculation, full-key equality, method dispatch and counter/accounting overhead may offset or exceed saved SHA work. A slower or inconclusive result is a valid outcome. No alternative number of slots, token limit, dictionary, hash, accounting scheme or candidate may be substituted after execution.

## Data and fixed heads

The corpus, acquisition bytes, decoding exception, normalization, duplicate/conflict rules, source identities, development split and final holdout are exactly those registered in the earlier study. The original Sonos repository commit is b86ac7f1577868c42158d0dec77db50956046696. Input remains the exact concatenation of text segments, ignoring slot entities. The seven-class intent task remains a derived task, not the source benchmark's original slot-filling experiment.

The corpus contains 13,577 retained training examples and 685 retained unseen validation examples. The 64-dimensional lexical feature map remains unchanged. This is not MiniLM, an agent trajectory corpus, a native Rust execution or a foundation model.

Both heads use the same squared-error objective and L2 coefficient 0.01. Ridge is the same centralized solve. SGD uses the previous development selection: initial learning rate 0.1, 20 epochs, batch size 32, the same learning-rate decay, seed 20261129 and update order. Both fit all retained training examples exactly as before. There is one local cell; this experiment makes no new distributed training or network claim.

## Fixed process budget and order

There are exactly 84 formal cold worker processes: 21 blocks, each containing all four combinations of ridge/SGD and baseline/cache. A seeded permutation of the four labels is followed by four Williams sequences, repeated five times plus the first sequence. SCHEDULE.json freezes every case before execution; SCHEDULE_BALANCE.json exposes the construction.

Each combination occupies each ordinal position five or six times. Each ordered pair occurs first in ten or eleven blocks. Ordinary cyclic rotation of a single order does not provide that pairwise balance; it is not the design used here.

Every child is a new interpreter. There is no persistent mapping cache or feature cache between children, no discarded warm-up, no outlier removal, no timeout relaxation, no increase in trial count and no replay under a fresh case identity. Synthetic semantic/orchestration checks and result analysis are not formal timing cases and cannot supply performance samples.

## Cost boundaries and software lock

The primary measures are child CPU and parent wall, with the same boundaries used in the earlier study. Child CPU is the sequential RUSAGE_CHILDREN user-plus-system difference. Parent wall starts immediately before subprocess.run and ends after child exit/communicate. Parent process CPU across that interval and child-plus-parent CPU are reported separately. Neither supplemental CPU measure replaces the original child-CPU criterion.

The measured child includes interpreter/import/startup; source, software, old selection and data verification; full input loading and normalization; feature encoding; cache allocation, population and accounting; the original fitting operation; evaluation; state and score persistence; file/directory fsync and readback; and final observation/stdout. Old public data acquisition is already archived and is not repeated. Parent claim/source-check work is separately recorded before the timer. Parent post-exit log/journal writing, final analysis and report construction are outside the primary cold-process boundary. These exclusions are explicit rather than silently included in a training-speed claim.

ENVIRONMENT_LOCK.json pins Python, NumPy, full NumPy build/BLAS/SIMD information, and zlib compile/runtime versions. Each worker checks that lock and requires all six declared thread environment variables to equal one. OS page cache is ordinary; no forced flush or claim of hardware-cold storage is made. The shared container is not dedicated bare metal. The execution report records coordination with other work, and any concurrent activity that remains known.

An exclusive fsynced case claim, including exact argv, scheduled identity and new harness SHA, is created before spawning. If the parent is interrupted after claiming but before a completed process journal is durably recorded, the outcome is UNKNOWN. Existing claims/output/logs cannot be replayed. A completed nonzero child is preserved as a failed case and is never replaced. Later scheduled cases may still execute when the preceding outcome is known; an UNKNOWN claim prevents resumption.

## Predeclared qualification

For each of ridge and SGD, pair cached and baseline runs by block. Use all 21 pairs. Compute the geometric mean cached/baseline ratio and a 95% paired bootstrap interval from 10,000 bootstrap samples with seed 20261130, using the unchanged earlier paired_ratio implementation.

A primary component passes only if its geometric ratio is at most 0.90 and its interval's upper endpoint is strictly below 1.0. A method passes only if BOTH child CPU and parent wall pass. The global engineering qualification passes only if BOTH methods pass, all 84 cases complete successfully, every frozen identity/numerical/software gate passes, and the retained cache limit passes. Report all four primary components and both supplemental CPU components for each method, even if only one is favorable. Do not discard incomplete or failed pairs to compute a shorter favorable sample.

Every case must reproduce the old feature-matrix SHA256, target-matrix SHA256, final weight SHA256 and heldout-score SHA256, along with shape/roles and the old selection identity. The analyzer independently reads saved weights and scores, verifies their pinned hashes, and directly compares the weight/score byte arrays within all 42 method/block pairs. Full-corpus feature identity is established by its frozen SHA256 digest; the feature matrix is not duplicated 84 times as an artifact. Synthetic checks directly compare full feature-array bytes for Unicode, repeated tokens, long-token boundaries, collisions and fresh per-call namespaces.

Float64 finite/absolute-weight-bound 8 checks and the original ridge condition-number/residual gates remain in force. No weakening of the original numerical gates is part of this experiment. Identity failure means qualification failure even if that case is faster.

A successful cache result would qualify one deterministic encoding optimization for this fixed corpus and software environment. It would not establish a new learning algorithm, a general replacement for backpropagation, new generalization, native production performance, useful-work reward validity, decentralized trust or neural-circuit emergence. Cached ridge must not be compared with uncached SGD as a fair learning-algorithm speed result. The prior study's failed full-cost threshold and the separate MiniLM/native/agent-trajectory goals remain separately reported.

## Evidence and execution order

1. Publish the protocol, baseline/reference pins, schedule, software lock and source in reviewable commits.
2. Publish the final HARNESS_MANIFEST.json and record its exact SHA256 and remote commit before any candidate call.
3. Obtain source review. Run the six synthetic semantic/orchestration cases, retaining the full log; they do not fit a model or use the real corpus.
4. After existing native builds finish naturally and the timing window is coordinated, execute the fixed schedule once.
5. Preserve all pre-spawn claims, process logs, complete journal rows, observations and state/score artifacts; perform the frozen analysis without tuning.
6. Archive complete logical evidence bundles as real binary compressed files below the existing per-file repository limit. Preserve individual raw-file hashes, remote object identities and byte-exact readback. Do not change repository allowlists or spelling/whitespace gates.

This isolated Python qualification changes no production source. A partial source checkout does not provide the full codex-rs workspace for just fmt or native CI; no native integration or full-repository test result is implied by these Python checks. Official repository checks, if run on the research branch, are recorded separately.
