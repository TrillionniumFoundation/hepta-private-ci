# Static proposal: bounded built-in dictionary mapping cache

**Status: design only. The candidate has not been imported, called, tested or timed. This is a second implementation hypothesis in an engineering search on an already observed holdout. It is not an independent generalization experiment or a claim that the first cache worked.** Source review must precede any candidate execution, and a separate frozen protocol/harness is required before performance measurements.

## Evidence that motivates this proposal

The first bounded cache experiment is preserved in [PR7425](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7425), exact result commit 4d90fbe67664717a3463fd45ed96ff1ebeb9b4fa. It completed all 84 cases with identical feature/weight/score bytes and a passing retained-memory bound, but was slower:

| Head | Cached/original paired child CPU | Cached/original paired wall |
| --- | ---: | ---: |
| Ridge | 1.1572842835801898 | 1.1582724600159680 |
| SGD | 1.1238438272490727 | 1.1230440543082230 |

Its 77.45% mapping-cache hit rate did not produce a cost benefit. Per-lookup Python method calls, CRC computation and multiple counter updates are visible differences that could contribute. No ablation measured their separate causal contributions. This proposal changes the implementation based on that negative result, so all earlier unsuccessful costs and qualifications remain part of the search history.

The prior original lexical study also remains intact in [PR7415](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7415). Its full-cold ridge/SGD ratio was about 0.93 and did not meet the 0.90 gate. A later engineering success would not turn either earlier result into a successful first attempt.

## One specific candidate

The candidate is dict_candidate_design.py. It retains the original feature definition and each individual floating operation, while replacing the earlier direct-mapped cache machinery with the built-in dictionary lookup.

| Choice | Proposed fixed value |
| --- | --- |
| Maximum entries | 4096 |
| Maximum token bytes | 64 UTF8 bytes |
| Key | One-byte word/char3/char4 tag plus full token bytes |
| Namespace | Fresh dictionary per features() call, bound to the original seed prefix |
| Lookup | A bound built-in dict.get method inlined into the word and character loops |
| Miss sentinel | None; integer code zero is a valid hit |
| Value | Original bucket/sign packed into an integer from zero through 126 |
| Full dictionary | Account its full generation, clear the same dictionary, then insert the next missing key |
| Long token | Original SHA mapping, without caching |
| Memory limit | 1,048,576 retained object bytes |
| Container budget used in the structural proof | 262,144 bytes |
| Planned Python hash seed | 20261129 for both baseline and candidate worker processes |

There is no Python lookup helper on the hit path, no CRC calculation and no per-hit or per-miss multi-counter update. dict.get itself is still a call to a built-in method and computes the normal bytes hash; this is not a claim that lookups are free. Full bytes equality determines membership, including dictionary hash collisions. The complete original SHA prefix/domain/token input is computed on misses and bypasses.

The dictionary is cleared with cache.clear(), rather than replacing the dictionary object. That preserves the bound getter's reference to the correct object. Clearing occurs when a miss arrives while 4096 entries are already retained, before the new key is inserted; a cache never contains 4097 entries.

Eligible misses are derived from the sum of entries inserted in completed generations plus the final generation. Each generation contains only new-key insertions. There are no overwrites or partial deletions, so this count does not need a per-lookup update. Long-token bypasses are counted only on the bypass branch. Requests and hits are not newly instrumented per lookup. A report must not pretend that an old hit fraction is a newly measured value for this different eviction policy.

Whole-generation clearing can reduce locality and cause bursts of misses. The accounting scans also cost time. Either effect can defeat the expected saving. There is no predicted speed-up, no planned capacity sweep and no permission to change 4096, 64 bytes or the one-MiB limit after results.

## Feature and model invariants

The original source stays at a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0 and old harness SHA256 b13d9b6146ce4e89b662ccce55d5011d155bd3c9312c1bc45f59c1c995b14098. The exact old selection receipt remains independently tied to that old harness.

The candidate uses the same word regex and order, char3/char4 widths and offset order, SHA domain strings, bucket calculation, sign bit, float64 individual additions/subtractions, separate channel norms, bias and final normalization. It does not aggregate repeated tokens. Target construction, labels, roles and source identities keep the original order.

Any future execution must reproduce the old entire-feature, target, ridge/SGD weight and heldout-score hashes. Saved weights/scores must also be compared directly within every paired block. The old condition-number/residual and finite/absolute-weight-eight gates remain unchanged.

The public data source, known encoding exception, canonical rows, duplicate/conflict rules, roles and holdout all remain frozen. There is no new model selection: SGD retains learning rate 0.1, 20 epochs, batch size 32, original decay, seed 20261129 and L2 0.01; ridge keeps the same squared-loss objective. This proposal does not involve MiniLM, native Hepta execution, a real user trajectory or a foundation model.

## Retained-memory proof and planned runtime evidence

The memory scope is the same type of retained-cache object accounting used in the first study. It includes the complete dictionary container, retained bytes keys, integer values, prefix bytes, bound getter and fixed eight-entry unsigned-64-bit accounting array. Values are conservatively counted once per entry even when CPython shares small integer objects. It excludes temporary lookup/report objects, shared module/class objects, allocator fragmentation, input/feature/training arrays and process RSS.

Two facts allow generation-boundary accounting:

1. Between clears, only a previously absent immutable bytes key and a valid integer value are inserted. Hits do not modify the dictionary. No individual entry is deleted or replaced.
2. On the pinned 64-bit CPython layout, the container grows with insertions and does not shrink within such a generation. The key/value contribution also only increases. A completed full generation or the final partial generation therefore bounds the preceding retained states in that generation.

The dictionary implementation was inspected statically at upstream CPython commit [2abcf904b8dac8c999d2b3aac76681abb333798a](https://github.com/python/cpython/tree/2abcf904b8dac8c999d2b3aac76681abb333798a), tag v3.12.14. The relevant primary sources are:

- [Objects/dictobject.c](https://github.com/python/cpython/blob/2abcf904b8dac8c999d2b3aac76681abb333798a/Objects/dictobject.c), blob 7337e290e89c1027d286d493500c8016c726037b: lookup, insertion growth, clear and size accounting.
- [Include/internal/pycore_dict.h](https://github.com/python/cpython/blob/2abcf904b8dac8c999d2b3aac76681abb333798a/Include/internal/pycore_dict.h), blob 6253e0841ad3492eabdddf710b37e069a6a4e0fa: general-key entry and index layout.

In this implementation, general-key tables use a two-thirds occupancy rule and grow by rounding the existing-used-count growth target to a power of two. With no deletions and at most 4096 entries, the largest table size is 8192 slots. Its 8192 two-byte indices and 5461 general entries fit within the deliberately conservative 262,144-byte container ceiling. The code checks actual container size at every full/final boundary. This ceiling is a fixed design bound, not an observed size or a performance-tuned parameter.

At invocation start, the code computes a structural upper bound using that container ceiling, 4096 maximum-size 65-byte keys, 4096 maximum valid integer-value sizes, and the actual fixed object sizes. If that sum exceeds one MiB, it fails before lookup work. At every full/final boundary it scans the retained entries, verifies types/lengths/value range, adds actual container/key/value sizes and rejects any bound violation. The accounting itself stays inside the future cold-process cost.

The code rejects unsupported CPython versions, non-64-bit processes and a missing declared hash seed. The full future worker must also retain the prior Python/NumPy/BLAS/thread software lock. The inspected upstream source supports the design argument; it does not prove that an unverified runtime binary was built without vendor changes. The actual proposed dictionary and accounting have not been executed. Boundary, capacity, container and byte-equality checks must pass after source review before this bound can be reported as qualified for a run.

Peak RSS would still be recorded separately. No dict construction probe or timing was performed to choose the capacity or the container budget.

## Proposed validation before any performance sample

The known first-study same-name test import mistake must not recur. Future synthetic modules will have distinct names; the explicit selector must print and validate sys.modules source paths and the full case-name list before running any test.

The planned semantic coverage is:

- Direct full-array byte equality on repeated tokens, Unicode, empty normalized text and 64/65-byte word boundaries, for both the original seed and an alternate synthetic seed.
- A fixture large enough to exceed 4096 distinct eligible keys, checking whole-generation reset, the retained limit and equality with the original feature bytes.
- A fixture where the valid packed code is zero, verifying that None is the only miss sentinel.
- Repeated invocations proving fresh per-call cache state and no cross-seed reuse.
- Existing explicit completed/UNKNOWN claim tests targeting the new runner's exact source path.

These are proposed tests, not claimed passes. No real-corpus candidate call, synthetic candidate call, import or memory probe has occurred. Only syntax parsing of the written file and static reading of pinned source were allowed for this proposal.

## Proposed experiment, contingent on review

A separate registration would preserve one candidate and 84 new cold workers: 21 prebalanced blocks with all four method/encoder combinations. The original baseline would be called unchanged from the same new wrapper as the candidate. A fixed Williams schedule, six thread settings, full software identity and PYTHONHASHSEED=20261129 would be published before execution. The new Python hash seed is an interpreter configuration for reproducible dictionary placement, not a change to the original feature or model seed; it applies equally to both arms.

The four original cache-engineering primary gates would be retained: for each of ridge and SGD, cached/original child CPU and parent wall geometric ratios must each be at most 0.90 with a 95% paired-bootstrap upper endpoint below one. Use all 21 pairs, 10,000 bootstrap samples and seed 20261130. The global result requires both heads and both measures plus all identity/numerical/software/memory gates. Supplemental parent/total CPU stays separate. No observed case may be replaced or dropped.

Every fresh process would still include imports, source/selection/software verification, raw-data loading/hashing/derivation, cache construction and generation accounting, encoding, identical fitting, evaluation and persistence/fsync/readback. The previous negative experiment's cache would not be imported or used as an alternative baseline. A contemporaneous unchanged baseline is required; the second candidate cannot be compared with a convenient older timing window.

Cases need a new, frozen study identity. Exclusive pre-spawn claims and durable full journals must prevent UNKNOWN replay. Known completed failures stay in the evidence. The full initial and corrected harness-test history from PR7425, the initial 129-case study, and the first cache's 84-case negative cost result remain linked and unchanged.

Known local native work must finish naturally before a separately coordinated future measurement window. No source/gate/timeout changes, extra trials, parameter search or production promotion are implied by this static proposal. This document and the readable source are the reviewable deliverable; a later execution would require a new explicit source/protocol freeze.
