# Negative result: bounded lexical SHA mapping cache

**The holdout was already observed in PR7415. This experiment tested an engineering change under identical feature, weight and prediction bytes; it provides no new generalization estimate. The fixed cache candidate was slower on both heads and failed all four registered primary cost gates. It is retained as research evidence and is not promoted into production.**

All 84 scheduled cold worker processes completed with exit code zero. Every frozen feature/target/weight/score identity, original numerical gate, software lock and retained-cache memory bound passed. The analyzer also directly compared saved weight and score bytes in all 42 baseline/cache method-block pairs. Correctness and bounded storage therefore passed, while complete cold CPU and wall cost worsened.

The complete analysis is available as [RESULTS_SUMMARY.json](RESULTS_SUMMARY.json). The [independent arithmetic review](INDEPENDENT_VERIFICATION.json) agrees with all eight primary/supplemental ratio-and-interval calculations to a maximum absolute difference of 2.220446049250313e-16.

## 1. Registered decision and observed cost

Ratios are cached encoder divided by the original encoder, paired within each of 21 fixed blocks. A ratio above one means the cached candidate consumed more cost. Each primary component required a geometric ratio at most 0.90 and a 95% paired-bootstrap upper endpoint strictly below one. The global rule required both measures for both heads, together with all correctness gates.

| Head | Primary measure | Geometric ratio | 95% paired bootstrap interval | Registered gate |
| --- | --- | ---: | --- | --- |
| Ridge | Child CPU | 1.1572842835801898 | [1.1309486301568576, 1.1824522731258111] | FAIL |
| Ridge | Parent wall | 1.1582724600159680 | [1.1319911343983680, 1.1836473127237237] | FAIL |
| SGD | Child CPU | 1.1238438272490727 | [1.0959377572814840, 1.1517917216645264] | FAIL |
| SGD | Parent wall | 1.1230440543082230 | [1.0944962810124714, 1.1518456059177218] | FAIL |

The paired geometric child-CPU increase was 15.7284% for ridge and 12.3844% for SGD. Wall cost increased 15.8272% and 12.3044%, respectively. All four intervals lie entirely above one under the frozen bootstrap specification. This is an observed slowdown, not merely failure to reach the requested 10% reduction.

All 21 pairs were retained for each method. There were no extra formal cases, warm-up samples, outlier removals, failed-case replacements or changes to cache size, token length, memory bound, model settings or acceptance thresholds. The earlier first-study failure remains unchanged: its ridge/SGD complete-cold ratio was approximately 0.93, short of the 0.90 requirement. This new study does not revise that earlier outcome.

Supplemental measures are reported separately and do not replace child CPU as the primary criterion:

| Head | Supplemental measure | Geometric ratio | 95% paired bootstrap interval |
| --- | --- | ---: | --- |
| Ridge | Child plus parent CPU | 1.1572511342537104 | [1.1309246631413412, 1.1823979638924174] |
| Ridge | Parent CPU alone | 1.0263834776103353 | [0.9056492266869232, 1.1577335668034798] |
| SGD | Child plus parent CPU | 1.1237958795769820 | [1.0958840418403170, 1.1517374702068826] |
| SGD | Parent CPU alone | 0.9656513495385134 | [0.8322783572721262, 1.1166791717902904] |

The intervals describe resampling these 21 blocks in this shared environment. They do not establish a hardware-independent performance distribution.

## 2. Absolute costs and measured phases

These are medians of the 21 complete runs per combination. Primary qualification used the paired geometric ratios above, not ratios of these medians.

| Head and encoder | Child CPU, seconds | Parent wall, seconds | Encode wall, seconds | Fit wall, milliseconds | Peak RSS, KiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ridge, original | 1.598087 | 1.602824 | 1.279133 | 4.782 | 62,452 |
| Ridge, cache | 1.883363 | 1.887932 | 1.523589 | 5.315 | 62,344 |
| SGD, original | 1.795918 | 1.802980 | 1.268695 | 149.595 | 62,568 |
| SGD, cache | 2.002679 | 2.028514 | 1.499850 | 148.485 | 61,996 |

Encoding itself took longer in the candidate's recorded phase medians. The experiment did not remove or refit any head operations to obtain that result. The candidate's Python method dispatch, CRC calculation, complete-key allocation/comparison and per-lookup counter updates are plausible cost contributors visible in source. No ablation isolated those operations, so these are hypotheses for later engineering work, not measured causal attributions.

Phase medians should not be added together to reconstruct a median total. Interpreter startup, imports, source/software verification and final observation output are inside the complete child boundary but outside the displayed encode/fit phase medians. The raw observations contain every measured phase.

The whole 84-case campaign lasted 153.944361152 seconds, including runner startup, claims and parent log/journal work. The sums of the recorded primary/supplemental per-case intervals were:

| Sum over 84 cases | Seconds |
| --- | ---: |
| Child CPU | 153.206763000 |
| Parent wall around child execution | 153.647043470 |
| Parent CPU around spawn/communicate | 0.041607370 |
| Child plus parent CPU in that interval | 153.248370370 |
| Separately recorded pre-spawn source-check/claim wall | 0.144633439 |
| Separately recorded pre-spawn source-check/claim CPU | 0.144612007 |

Parent post-exit log/journal writing is excluded from each primary cold interval but is included in the overall campaign wall. The outer campaign wrapper's RUSAGE_CHILDREN reading for the runner tree was 153.545571 seconds. These separate scopes are preserved rather than silently substituted for the registered criterion.

## 3. Cache behavior and retained memory

The unique candidate used 8192 direct-mapped slots and accepted tokens of at most 64 UTF8 bytes. A one-byte word/char3/char4 domain tag plus the entire token forms the equality key. CRC32 chooses a slot; only a full key match is a hit. Misses and bypasses compute the original SHA256 bucket/sign mapping. A fresh cache is constructed inside every features() invocation, with the original seed namespace bound to that instance.

All 42 cached runs produced exactly the same counters and retained-memory report:

| Observation | Value |
| --- | ---: |
| Lookup requests | 1,440,291 |
| Hits | 1,115,522 |
| Misses | 324,769 |
| Bypasses | 0 |
| Replacements after full-key mismatch | 316,578 |
| Occupied slots at completion | 8,191 |
| Hit fraction | 0.7745115396819116 |
| Fixed retained cache objects | 74,126 bytes |
| Final retained keys | 311,068 bytes |
| Peak retained key bytes | 311,093 bytes |
| Final retained cache total | 385,194 bytes |
| Observed retained cache peak | 385,219 bytes |
| Structural maximum for 8192 keys of 65 bytes | 876,942 bytes |
| Registered hard retained-object limit | 1,048,576 bytes |

The approximately 77.45% hit rate is an activity measurement, not a speed benefit. Despite those hits, the measured complete process and encoding phase costs increased.

The object-size accounting includes the instance, prefix bytes, complete list, value bytearray, eight-entry unsigned-64-bit counter array, one None singleton and all retained key objects. The structural bound is checked at construction and the observed high-water key bytes are independently summed and checked at reporting. This is a retained Python object-size bound. It is not a bound on allocator fragmentation, transient lookup/report objects, shared class/module state, feature arrays, training arrays or total RSS.

The RSS medians above belong to complete processes. Their small differences cannot be attributed causally to the cache from this experiment. The retained-object result should not be presented as a process-memory reduction.

## 4. Exact outputs and numerical gates

The fixed input contains 14,262 rows and 64 features: 13,577 retained training examples and 685 retained validation examples that were unseen in the original training source. The earlier development roles remain 10,864 fit and 2,713 development rows; final fitting includes both. There was no new development search or heldout selection.

Every process matched these prior-study identities:

| Object | SHA256 |
| --- | --- |
| Entire feature matrix, little-endian float64 bytes | d0dbef99fed69931ea5e4b642e9f82b356478c3766a6fa6944ff3070a8254dc2 |
| Target matrix bytes | 3796ce71fa3e1bea73266a720877e4333f6cade45d86a8628af8804cbc0c09a0 |
| Ridge weights | a18ff9d15fc8959991b51e7a3d7ffc2fdec4a35837ce469193e16f5686f8e42c |
| Ridge heldout scores | 1f3c69f6f6c2109fcc979d4a4cab292b41dfe39e52354bee0ce202d31dbc91d4 |
| SGD weights | 78a52b04d14de885e07acc0d11c950b59e5eac1645beb64e0730113e6bbe673b |
| SGD heldout scores | 869f93b112872958d13b41e51eb13f6a35a90aa26b63a3a092b7c0041b251c40 |

Full-corpus feature identity was checked by SHA256, without storing 84 duplicate feature matrices. Saved weights and scores were independently reloaded and compared directly as byte arrays in every one of the 42 method/block pairs. All comparisons passed. Float64 finite checks, the absolute-weight limit of eight and the original ridge system/residual gates also passed.

As expected from identical scores, ridge's already observed holdout accuracy remained 0.8408759124087591 and raw squared error remained 0.45020919762470774. SGD remained 0.8350364963503649 and 0.4502644372270105. Their fixed training objectives remained 0.2759502755351825 and 0.27598777521765494. These repeats establish engineering equivalence on this corpus; they are not fresh generalization evidence.

The original per-token floating additions/subtractions, char-width/offset order, channel normalization, bias and final normalization were preserved. The fixed heads retained the original squared-loss objective and L2 coefficient 0.01. SGD retained learning rate 0.1, 20 epochs, batch size 32, the original decay and seed 20261129. No original source file was changed.

## 5. Preserved pre-execution import mistake

The initial source freeze was commit d0dfc121280a1ba8a0ca693e88c4fda1864728a6 with harness SHA256 1a9535188264cb52cff278eb8d560171446a3f5a1605c6125cd1ca14022db46c.

The first synthetic command completed at 16:39:23.336869 UTC and printed six passing tests. Inspection of the actual fully qualified names exposed a module-selection error: four were the intended new cache semantic tests, while two came from the old baseline's same-named test_case_claim module. The log remains intact, SHA256 acfaabc126c51470dbabc5a4a564771262c7e96be1a589092eedc267f3a8ef68. It is not relabeled as six new-harness passes.

[PREEXECUTION_CORRECTION.md](PREEXECUTION_CORRECTION.md) records the cause and limited correction. The new claim fixture was renamed without changing its bytes. An explicit selector checks source paths and all six full names before executing tests, and rejects the presence of the old claim module or old runner.

The corrected freeze is commit 268eb26ae269c72631f339a555e5c25839be9208 with harness SHA256 eccca870ac5a6a8e38c9501f637f130febe0873153af83bf4fe44b22354fdfe2. The corrected synthetic invocation genuinely passed all six intended checks at 16:45:00.416425 UTC. Its log contains the module-source proof and has SHA256 63101a2be41b8fb5c04118b81f1534c70786ae541c1d2ffedbd628674cc352ee.

No formal case, real-corpus encoding or model fit ran before this correction. The encoder, original 17 source files, model settings, schedule and numerical/cost/memory thresholds were unchanged. The two synthetic invocations belong to their separate harness identities and remain separate from the 84 formal samples.

## 6. Environment, timing window and limits

The formal campaign began at 2026-11-29T16:46:13.834233+00:00 and ended at 2026-11-29T16:48:47.778634+00:00. The frozen analysis ran once at 16:49:49 UTC after the measurement window had been released.

The runtime was Python 3.12.14, NumPy 2.3.5 and the pinned OpenBLAS 0.3.30 build, on Linux x86_64 with glibc 2.41. The full NumPy/BLAS/SIMD and zlib identities were checked. All six declared thread variables were one. Observed CPU affinity was CPUs zero through eight. The queried cgroup CPU/memory limit files were unavailable; no unobserved resource limit is inferred.

Data and results were on tmpfs. File/directory fsync and readback were performed, but these are not evidence of durable storage across a machine failure. The full public raw input was loaded, hashed and derived in every child. Network acquisition of the already pinned public corpus was not repeated; its original receipt remains in PR7415.

Other collaborators agreed to pause native builds before the window and were notified immediately after it ended. Small source, GitHub and record work could continue. Instantaneous process inventories did not show native builds, but those observations are not proof of exclusive hardware or continuous isolation. This remains a shared-container measurement with ordinary OS cache.

This experiment uses a frozen lexical reference on a derived seven-class intent task. It is one local cell and contains no real concurrent network execution. It does not validate MiniLM, native production owners, user-agent trajectories, useful-work reward integrity, a replacement for backpropagation, emergent neural circuits or a foundation model. The result rejects this precise Python cache implementation for the stated cost objective. It does not prove that every cache or every implementation language would have the same result.

## 7. Complete evidence and reproduction

The original algorithm source is pinned at a5f11ad7d1d68ba8f864a7e3a05d0ed2298b1ab0, and its old harness/selection identities remain independently checked. The final first-study results are at 6feb91546c97db12ebc3408a53ee0051ed73bb07. The current timing uses only corrected source freeze 268eb26ae269c72631f339a555e5c25839be9208 and harness eccca870ac5a6a8e38c9501f637f130febe0873153af83bf4fe44b22354fdfe2.

The evidence archive contains all 437 raw result files, totaling 6,964,418 uncompressed bytes. It retains both synthetic logs, their claims/receipts, the complete 84-case process journal, every formal claim/log/observation, every saved state and heldout-score file, campaign/analysis receipts and the independent review.

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| Complete process journal, inside archive | 650,042 | f2fd455757a60288afb473e249a47e52716f5150e88cd219f8ca534d9a9decc6 |
| Frozen analysis / readable RESULTS_SUMMARY.json | 68,327 | 2f8a0271449d8ac205b2d57413b0e840d71696b2b70d9e5dd504e9614177ef38 |
| Raw binary tar.xz archive | 153,192 | 07ed88625e6579974d02eb3001fd14191f40705afb875d7df8fc1e42a59fa61b |
| Raw-file manifest | See file | b7d7e0ff8497073838ab13395a13e2ba047e2d8fab1322e6f48878734f6de6d9 |

[RAW_EVIDENCE_MANIFEST.json](RAW_EVIDENCE_MANIFEST.json) pins every individual raw byte sequence. [BUNDLE_INDEX.json](BUNDLE_INDEX.json) pins the real binary archive and complete member list. The earlier four small pre-execution records also remain separately published at the correction commit; their archived copies have identical bytes. No repository size allowance, spelling rule or whitespace gate was relaxed.

Run the read-only [verify_evidence.py](verify_evidence.py) to verify archive bytes, all 437 decoded members, exact coverage and readable analysis/review copies. It does not invoke an encoder, fit a model or create a new performance sample. HARNESS_README.md documents the frozen execution commands; existing recorded or UNKNOWN cases must never be replayed.

The scientific outcome is retained in full: output equivalence and the declared memory bound pass; the sole cache candidate makes complete cold execution slower and fails qualification.
