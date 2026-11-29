# Dictionary cache: complete-cost reductions, global qualification not met

**Global qualification is FALSE.** This second cache implementation produced exactly the original outputs and reduced complete cold-process cost for both fixed heads. Ridge passed its two registered cost gates; SGD did not reach the required 10% reduction, so its two cost gates failed. The candidate remains research evidence and is not promoted into production.

This is an engineering experiment on an already observed public holdout, following two earlier negative cost qualifications. It is not an independent generalization experiment, a new training method or a foundation-model demonstration. No model, encoder definition, hyperparameter, schedule, memory limit or statistical threshold was adjusted after execution.

## Registered results: all four primary gates

Each row uses all 21 paired blocks of candidate/original complete-process measurements. A gate requires a geometric ratio **at most 0.90** and a 95% paired-bootstrap upper limit **strictly below 1.0**. Both heads must pass both CPU and wall gates for global qualification.

| Fixed head | Primary metric | Geometric ratio | 95% paired bootstrap interval | Cost reduction | Gate |
|---|---|---:|---|---:|---|
| Ridge | Child CPU | 0.883603745236701 | [0.8600819804913518, 0.9079369622173301] | 11.6396% | PASS |
| Ridge | Parent wall | 0.8839985811582626 | [0.8595754606340501, 0.9094729815313369] | 11.6001% | PASS |
| SGD | Child CPU | 0.9071209911182827 | [0.8891952059359194, 0.9249544626237863] | 9.2879% | FAIL |
| SGD | Parent wall | 0.9076751584625935 | [0.8888981123592631, 0.9263137894794814] | 9.2325% | FAIL |

SGD's observed reductions are approximately 9.29% CPU and 9.23% wall. They are positive reductions under this experiment, but they fail the preregistered magnitude threshold. Passing the confidence condition does not waive the separate ratio-at-most-0.90 condition. Conversely, ridge's interval upper limit need not be below 0.90: the frozen rule applies the 0.90 threshold to the geometric mean and the 1.0 threshold to the interval's upper limit.

All **84/84** formal workers completed with exit code zero. All source, software, feature, target, model, score, numerical and retained-memory checks passed. All **42** baseline/candidate pairs had equal saved weights and scores. There were no removed observations, additional trials, warmups, replacement cases or retries.

The frozen [PROTOCOL.json](PROTOCOL.json) and [PREREGISTRATION.md](PREREGISTRATION.md) define the qualification. The exact analysis, including all per-block numerators, denominators and ratios, is in [RESULTS_SUMMARY.json](RESULTS_SUMMARY.json), copied byte-for-byte from the frozen analyzer's output.

## The implementation that was actually tested

The only candidate was a new dictionary allocated inside each feature-encoding call. It binds the built-in dictionary getter once, retains complete domain-tagged token bytes, treats only `None` as a miss, and stores the original bucket/sign in an integer. Code zero is a valid hit. At an eligible miss while already holding 4,096 entries, it accounts for the entire generation, clears the same dictionary and inserts the new mapping. It does not replace the dictionary referenced by the bound getter.

Tokens longer than 64 UTF-8 bytes take the original SHA-256 path without retention. Word and character domains, seed prefixes, SHA inputs, bucket selection, signs, per-token float64 update order, normalizations, bias, labels, roles and source identities are unchanged. No token-count regrouping or persistent feature table was introduced.

Memory accounting remains in the timed encoder. Each full generation and the final generation are scanned; those scans are not subtracted from the measured cost. The candidate avoids the first implementation's per-lookup Python method and request/hit counters, but this study does not isolate which individual implementation difference caused the reduction. Claims about dispatch, hashing, allocation, counters or cache behavior as separate causal mechanisms would require a different experiment.

The executable candidate body is byte-identical after its first description line to the previously reviewed design, SHA-256 `90156508dcc72b393b2527741930520cddd547c0c6520836809ef943c4f15425`. [REVIEWED_SOURCE_COMPARISON.json](REVIEWED_SOURCE_COMPARISON.json) records that comparison. The implementation itself is [dict_cache_features.py](dict_cache_features.py).

## Complete cold costs and their boundary

The following are descriptive medians over each combination's 21 cases. They are not the paired geometric statistics used for qualification.

| Method / encoder | Cases | Child CPU seconds | Parent wall seconds | Total CPU seconds | Peak RSS KiB, median |
|---|---:|---:|---:|---:|---:|
| ridge/baseline | 21 | 1.619519000 | 1.639691945 | 1.619821321 | 62492 |
| ridge/cache | 21 | 1.425889000 | 1.452630268 | 1.426217939 | 62020 |
| sgd/baseline | 21 | 1.738761000 | 1.745111634 | 1.739069490 | 62600 |
| sgd/cache | 21 | 1.599401000 | 1.606087904 | 1.599932802 | 62132 |

Child CPU is the runner's sequential `RUSAGE_CHILDREN` user-plus-system delta. Parent wall begins immediately before spawning the child and ends after child exit and output collection. Parent CPU over that same interval is measured separately; supplemental total CPU is child CPU plus that parent CPU. The parent is the frozen runner, not the outer execution-record wrapper.

The complete child includes interpreter startup, imports, old and new source checks, the old selection's identity check, software/effective-hash verification, public source loading and derivation, fresh cache construction, encoding and every accounting scan, unchanged model fitting/reduction, evaluation, persistence/fsync/readback and the final observation/stdout. The exclusive pre-spawn claim and its source check are measured separately before the primary interval. Parent log/journal writing after child exit, source acquisition, later analysis, compression and report construction are outside that primary interval.

These are the wall-time phase medians. CPU phase medians are retained alongside them in the exact analysis.

| Method / encoder | Load, verify, derive seconds | Encode including accounting seconds | Fit, transport, reduce seconds | Evaluation seconds | Persist and read back seconds |
|---|---:|---:|---:|---:|---:|
| ridge/baseline | 0.206069 | 1.264708 | 0.004768 | 0.002870 | 0.004648 |
| ridge/cache | 0.206418 | 1.077343 | 0.004941 | 0.002841 | 0.004378 |
| sgd/baseline | 0.204187 | 1.263261 | 0.147397 | 0.003038 | 0.003094 |
| sgd/cache | 0.205321 | 1.102109 | 0.147253 | 0.002947 | 0.002936 |

Phases are nested within a child. They must not be added to the complete child cost, and the sum of separate phase medians is not a median complete-process cost. The frozen heads' work was unchanged. This experiment's registered comparisons are dictionary versus original encoding within each head. A ridge-versus-SGD comparison under the dictionary encoder was **not preregistered** and is not used to replace these four primary gates, the original head study's failed qualification or a broader project gate. No such derived comparison was needed for this report.

Supplemental metrics are reported in full rather than selecting a favorable one:

| Fixed head | Supplemental metric | Geometric ratio | 95% paired bootstrap interval |
|---|---|---:|---|
| Ridge | Total CPU | 0.8835699032075802 | [0.8600064914564, 0.9079864831228991] |
| Ridge | Parent CPU | 0.8626104439152241 | [0.6752128211011035, 1.0583599324692188] |
| SGD | Total CPU | 0.9071364581916288 | [0.8892039826674408, 0.9249488061320039] |
| SGD | Parent CPU | 0.9495169950524757 | [0.846064975763106, 1.056655703555125] |

Parent CPU is a small component and its relative ratios are correspondingly variable. The RSS observations are descriptive process peaks; they do not establish that caching reduced total process memory. The retained-cache bound below has a different, explicitly narrower scope.

## Actual memory accounting

All 42 candidate observations reported the same deterministic cache accounting:

| Observation | Value |
|---|---:|
| Maximum entries | 4,096 |
| Maximum retained token bytes, excluding domain tag | 64 |
| Full table clears | 113 |
| Generations including the final generation | 114 |
| Inserted mappings, derived from generation sizes | 466,603 |
| Final entries | 3,755 |
| Long-token bypasses on this corpus | 0 |
| Fixed retained accounting/prefix/getter objects | 277 bytes |
| Maximum observed dictionary-container size | 147,544 bytes |
| Maximum observed conservative retained graph | **417,367 bytes** |
| Structural retained upper bound | **778,517 bytes** |
| Frozen hard retained limit | **1,048,576 bytes** |

The retained graph includes the complete dictionary container, keys, integer values counted conservatively once per entry, the seed prefix, bound getter and fixed eight-element unsigned-64 accounting array. Shared integer objects are deliberately overcounted. The bound excludes transient locals, observation-report construction, allocator fragmentation, feature arrays, the interpreter and process RSS. It is not a whole-encoder or whole-process 1 MiB claim.

Within a generation, the dictionary is insertion-only: no deletion or value replacement occurs before the full clear. On the pinned CPython layout, full/final generation scans bound retained container/key/value storage. The implementation checks actual key types/lengths, packed integer ranges, capacity, container size, structural ceiling and hard limit. The CPython source pins and the scope of that argument are retained in [DESIGN_SOURCE_PINS.json](DESIGN_SOURCE_PINS.json) and [REVIEWED_DESIGN.md](REVIEWED_DESIGN.md). Upstream source inspection is not a vendor-binary build attestation.

This candidate did not instrument per-lookup request or hit counters. The earlier implementation's measured hit rate is not substituted here as a newly measured quantity.

## Inputs, model identity and software lock

The unchanged baseline source belongs to commit `a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0`, old harness SHA-256 `b13d9b6146ce4e89b662ccce55d5011d155bd3c9312c1bc45f59c1c995b14098`. All 17 original source files are checked by size, SHA-256 and Git blob identity. The old selection remains tied to that old harness, separately from this study's new manifest.

The public source is Sonos `nlu-benchmark` at commit `b86ac7f1577868c42158d0dec77db50956046696`, with the original 14 raw JSON files and byte handling preserved by the first study. The original benchmark was designed around slot filling; this work uses the previously defined derived seven-class intent task. The same normalization, duplicate/conflict handling, split exclusions and row order are retained: 13,577 training rows and 685 previously observed holdout rows. Nothing about this run restores that holdout's blindness.

The feature matrix is the same 14,262-by-64 float64 matrix, SHA-256 `d0dbef99fed69931ea5e4b642e9f82b356478c3766a6fa6944ff3070a8254dc2`. Target, ridge/SGD weight and heldout-score hashes match the independently pinned original observations. [EXPECTED_IDENTITIES.json](EXPECTED_IDENTITIES.json) preserves the complete identities. The frozen analysis checks array-byte identity and saved readback; the independent reviewer also compared the complete saved files in each pair.

Ridge and SGD retain the same square-loss plus L2 objective, L2 value 0.01, one cell and seed 20261129. SGD retains its original learning rate 0.1 and 20 epochs. The original finite, solver residual, condition-number and absolute-weight-at-most-eight checks are still active. The unchanged observed accuracies, approximately 0.840876 for ridge and 0.835036 for SGD, are identity observations on an already seen holdout, not new estimates from a blind model selection.

The software lock retains CPython 3.12.14, NumPy 2.3.5, the exact NumPy/OpenBLAS 0.3.30 build metadata, zlib identity and a 64-bit process. All six thread variables are 1 in both arms. Both arms receive `PYTHONHASHSEED=20261129`; the frozen effective marker is the exact decimal string `7585402716813630310`. Every child checks this software identity. The canonical software digest is `a184b9cfa7f250dabf5868b59d2519bffc42449a2af2aff4a9447d09b01b0f17`. [SOFTWARE_PREFLIGHT.json](SOFTWARE_PREFLIGHT.json) records the pre-candidate inspection.

## Frozen chronology, execution and ambiguity control

The branch base is the first-cache result commit `4d90fbe67664717a3463fd45ed96ff1ebeb9b4fa`. The subsequent history is `4d90fbe` → `ef0fcfc` → `dd894c9` → `d60deba` → `9d58da6`. The complete source freeze is `d60debac8b728d7f940eada6c3ef509e79092531`, whose **direct parent** is `dd894c9448ab9380b843e24f12407ef535ddfa41`. Its tree is `c4712301984f556cf66cc3acc8be7d3328f01a27`; its new harness SHA-256 is `5c90b2930e61e321cf3d6a9207d4a0eeb0ac4d8d98c0f119a2c6538a8abc6597`. All 24 frozen files and the remote ref were read back byte-exact before candidate execution.

Six explicitly named synthetic checks then ran once from **2026-11-29 17:38:24.946580 UTC** to **17:38:25.237298 UTC**. The selector printed actual module paths and full case names before invoking a test, rejected the earlier studies' claim/cache modules and checked the software lock. All six passed: two-seed Unicode/boundary equality, a forced full-generation clear, packed-zero hit behavior, fresh per-call recomputation, completed-claim replay refusal and interrupted-claim refusal. No public corpus or model was used by those fixtures. Their 2,804-byte complete log has SHA-256 `8a4eddec3e6abeb1d82b76b984168a05aaf7a768cbf778b15762eafeed234fed`.

The synthetic claim/log/receipt were published in `9d58da621ebd47612ec5dd43342d894f97462418`, whose direct parent is the source freeze. Their execution time is provenance, not a formal cost sample. The first cache study's earlier import-selection mistake remains preserved in that earlier study; it was not carried forward or relabeled.

After source and actual synthetic-result review, the coordinator authorized one complete formal campaign. Existing native builds and regressions ended naturally before the measurement window. The other agents paused native work and large local processing; small remote publication/read work was allowed. This coordination does **not** make the shared container a dedicated or isolated machine.

The fixed 84-case campaign ran from **2026-11-29 17:54:18.680642 UTC** to **17:56:34.681472 UTC**, with no warmups. The sole frozen analysis ran afterward from **17:57:04.140476 UTC** to **17:57:04.398692 UTC**. Original native work was released after analysis completion. Each of the 21 blocks contains all four method/encoder combinations in the unchanged balanced Williams schedule.

The runner source-checks and exclusively creates/fsyncs each case claim before spawning. Claims bind the schedule item, argv, new harness and fixed worker environment. Before resuming, `read_prior` rejects any claim lacking a completed journal record. When a particular scheduled case is about to launch, `launch` rejects an existing claim, process log or output directory for that case. An unmatched claim therefore stops the remaining schedule immediately; unclaimed log/output state is detected when that scheduled case reaches `launch`. All 84 cases here have complete receipts. Nothing was rekeyed, retried or replaced.

| Complete campaign accounting | Seconds |
|---|---:|
| Outer campaign wall | 136.000480617 |
| Sum of 84 primary parent-wall intervals | 135.766723393 |
| Sum of child user CPU | 129.979979000 |
| Sum of child system CPU | 5.228191000 |
| Sum of child CPU | 135.208170000 |
| Sum of per-case parent CPU | 0.040600896 |
| Sum of supplemental total CPU | 135.248770896 |
| Separate pre-spawn claim wall | 0.107842172 |
| Separate pre-spawn claim CPU | 0.107823312 |
| Outer execution-record wrapper CPU | 0.000532833 |
| Subsequent fixed-analysis wall | 0.258068852 |
| Subsequent fixed-analysis child CPU | 0.257477000 |

The outer campaign interval includes orchestration between children. It is not interchangeable with the sum of primary intervals. Wrapper CPU and later analysis remain separate provenance; they do not change the registered per-case metric. Raw receipts retain these exact boundaries.

## Independent verification and complete archive

The independent reviewer checked all 84 claim/log/observation identities, 168 saved artifact files, finite values and weight bounds, and 42 pairs of complete saved state/score file bytes. It recomputed all eight paired cost metrics without using the study's `paired_ratio` function: geometric means used `math.fsum`, quantiles used an independent linear-quantile implementation, and only the registered PCG64 bootstrap index generation was shared. The maximum floating-point difference was **4.440892098500626e-16**; all four primary decisions and GLOBAL FALSE matched.

[INDEPENDENT_VERIFICATION.json](INDEPENDENT_VERIFICATION.json) is the exact reviewer result. The reviewer script and its provenance are included in the archive, unchanged. This checks the arithmetic and preserved local evidence; it is not a new experimental replication.

The archive contains **435 raw files totaling 7,015,113 bytes**, including every case claim, process log, observation, saved state/score, the complete journal, exact frozen analysis, execution/coordination receipts, synthetic evidence and independent reviewer source/results. [RAW_EVIDENCE_MANIFEST.json](RAW_EVIDENCE_MANIFEST.json) lists every size, SHA-256 and Git blob identity. [BUNDLE_INDEX.json](BUNDLE_INDEX.json) maps the complete archive membership.

| Evidence | Exact identity |
|---|---|
| Complete 84-row process journal | 658,458 bytes; SHA-256 `b590233e7a42b7b8c5bcff31ddc8757c6c4232443646b9a2c05c0bb0a1c6fde6` |
| Frozen analysis / readable summary | 72,760 bytes; SHA-256 `6abbf6634a999d75fc968f3852a0ef9b2e1dd8f9e87cc83a769ab1a05adb7988` |
| Raw manifest | SHA-256 `e6e04c7c0e5d4c440f2701b1d2bd516108c1ea8e0fe0be4acd1508387685c28b` |
| [raw-evidence.tar.xz](raw-evidence.tar.xz) | 153,128 bytes; SHA-256 `4c0f28747f09bf73a00f5e5a43b3b8cb254aa2b2d5d0d53b675076bc75ae8321`; Git blob `976c0d1ad6f6723195b95d9a040aabb59e398ba1` |

The archive is an actual binary file, not base64 prose, and remains below the existing 512,000-byte repository limit. Its verifier checked every member and both readable result copies without running an encoder or model:

```sh
python verify_evidence.py
```

The result is retained in [EVIDENCE_VERIFICATION.json](EVIDENCE_VERIFICATION.json). To inspect the original journal and saved files, extract the archive into an empty directory. Its members use relative regular-file paths under `results/` and `evidence/`. The original public source inputs remain preserved in the first study at its referenced commit, instead of duplicating them here.

## Search history and the remaining claim

[PR 7415](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7415) preserved the original fixed-feature head comparison. Its complete CPU ridge/SGD ratio was 0.9296774195377047, which failed the registered 10% threshold despite a much shorter local ridge fit phase. [PR 7425](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7425) preserved the first cache candidate, whose within-study CPU ratios were 1.1572842835801898 for ridge and 1.1238438272490727 for SGD: both slower, with all four cost gates failed.

This dictionary implementation is the subsequent attempt. Its own paired controls support narrower complete-cost reductions, but its registered global gate still fails. These historical ratios come from their respective controlled campaigns; raw timings across separate windows are not used as an unregistered causal comparison. The earlier failed attempts and their costs remain visible. No favorable head is selected after the fact to claim global success, and no additional sample is proposed as part of this frozen study.

The experiment demonstrates preservation of local feature/model bytes and a bounded object graph under one exact software configuration. It does not establish MiniLM encoding, imitation of real users' agent trajectories, true concurrent networked cells, honest sufficient statistics, proof of useful work, emergent neural circuits or a new foundation model. Official repository CI has a separate scope; failures or pending platform gates cannot be relabeled as successful native qualification. Production source, permission policies and CI thresholds were not changed by this study.
