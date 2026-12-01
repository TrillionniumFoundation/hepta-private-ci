# Native Cauchy router: complete executions and post-hoc threshold diagnosis

## Recorded outcome

The original frozen seven-threshold experiment has **56 candidates and zero eligible candidates**. Both actual executions agree on every prediction. No final dataset was scored, no model was adopted, and no reward was authorized.

This evidence-only PR preserves the failed original experiment and a separate retrospective diagnostic. The diagnostic finds two feasible integer-threshold ranges between the original grid points. It does not replace an original candidate, select a winner, or convert the original failure into a success. Any calibration or independent final evaluation is a new experiment with a separate protocol.

Original native source: 1f53dbb7b34b622ea68947f21635201d868cb665 ([PR #7744](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7744)). Earlier linear source: b45fc28bf5e6c50aeed01f4c3b23578495ee9957. The implementation-control history, including its initial compile failure, is separately retained in [PR #7748](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7748).

## What actually ran

| Execution | Actual identity | Crate tests | Example controls | Post-format diff | Original candidates |
|---|---|---:|---:|---:|---:|
| Independent ai395 run | job 1a22f2e84a3-4d5a-284 | 239 passed, 0 skipped | 3 passed, 0 skipped | 0 bytes | 56, all ineligible |
| GitHub Actions | run 46551858486, job 142316969235 | 239 passed, 0 skipped | 3 passed, 0 skipped | 0 bytes | 56, all ineligible |

[Original CI run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46551858486) and [artifact 15442265585](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46551858486/artifacts/15442265585) are retained inside the archive. The original CI ZIP has 1,315,245 bytes, 1,060 members and SHA256 e654a0642e0e6d79f9ff682a4f8e94c883d7e057a1b3f35a837f240462bfdcfa.

The readback verified both complete 1,059-entry execution manifests, all artifact and input bindings, every receipt relation, and every original score. All **224 modes × 160 rows = 35,840 prediction rows** are exactly equal between hosts, including row identity, actual label, parent and child prediction, signed Q24 margin, route decision and final prediction. This is prediction equality, not equality of elapsed times or whole result files.

The controls actually establish:

- Changing training labels leaves the prepared encoder bytes unchanged.
- Changing evaluation labels leaves every feature-dependent prediction and route unchanged.
- A valid encoder with substituted training row identities is specifically rejected with "kernel router encoder identity", exit 1 and no RESULT.
- Noncanonical encoder bytes are specifically rejected with "kernel canonical profile", exit 1 and no RESULT.
- All original head/encoder identities, source hashes, canonical cold artifacts and cost counters pass the additional offline readback.

Parent SHA256 is 0f818635e2ecdc63f7cdd180564eed7f0d929335a9cba3480d889d031d7ff500; child SHA256 is b2a34d0f0230c94601a9755a5979e59c11f9d078be176102f917232b453dd3c2. Encoder SHA256 is 1e5d0a0afa6304a31c80ba987717e9b547578ac8b02db1252a43dc0ba11a20e2.

## Original grid frontier

The gate requires zero regressions on development rows the full ten-way parent originally classified correctly, and at least 48 correct new-class rows out of 60.

| Representation and original grid point | Old regressions | Old correct /100 | New correct /60 |
|---|---:|---:|---:|
| Linear: ridge 10, threshold Q/4, full child | 0 | 96 | 37 |
| Cauchy: ridge 1, threshold 0, full child | 0 | 96 | 47 |
| Cauchy: ridge 0.01, threshold 0, full child | 1 | 95 | 50 |
| Cauchy: ridge 0.1, threshold 0, new-only child | 2 | 94 | 51 |
| Cauchy: ridge 0.01, threshold 0, new-only child | 3 | 93 | 53 |
| Cauchy: ridge 0.1, threshold −Q/4, new-only child | 15 | 81 | 54 |
| Cauchy: ridge 0.01, threshold −Q/2, new-only child | 28 | 68 | 55 |

Here Q = 16,777,216. The full original reports retain every candidate and intervention, including dominated and failed candidates.

## All-integer threshold diagnosis

Only existing original prediction rows were used. No new fit or model forward was performed.

The deployed comparison is child iff integer margin > integer threshold. For every old row whose parent is correct and whose child is wrong, zero regression requires threshold >= that row's margin. Their maximum is the exact retention lower bound. The analysis also enumerates every constant-decision interval, treating equal margins as one group, so it remains valid when a parent can correctly classify a new-class row.

All 16 fit/variant groups were examined over all integers, signed i64 integers, and the original threshold range [-Q,Q]. The full 2,576 intervals are retained. A Python event sweep and an independent V8 BigInt direct enumeration agree on 176 explicitly compared summary fields. V8 independently read and SHA-checked the 16 original t=0 result files (2,560 rows); the Python verifier checked all 448 original linear and kernel modes (71,680 rows). These coverage counts are different.

Maximum new correct while retaining every originally correct old prediction:

| Ridge | Linear/full | Linear/new-only | Cauchy/full | Cauchy/new-only |
|---:|---:|---:|---:|---:|
| 0.01 | 0 | 0 | 47 | 45 |
| 0.1 | 9 | 9 | 49 | 46 |
| 1 | 36 | 18 | 50 | 45 |
| 10 | 41 | 27 | 45 | 34 |

For all eight linear groups, **no integer scalar threshold** can satisfy this gate with the already fitted margins and fixed branches. This is a statement about those margins, not an impossibility theorem for all linear learners or representations.

Two Cauchy groups have retrospective feasible intervals:

| Group | Inclusive threshold interval | New correct /60 | Old correct /100 | Old regressions |
|---|---|---:|---:|---:|
| 0.1/full | [1,089,809, 2,281,693] | 49 | 96 | 0 |
| 0.1/full | [2,281,694, 2,468,311] | 48 | 96 | 0 |
| 1/full | [−611,399, −477,854] | 50 | 96 | 0 |
| 1/full | [−477,853, −326,063] | 49 | 96 | 0 |
| 1/full | [−326,062, −159,620] | 48 | 96 | 0 |

The table combines adjacent intervals only when displaying their identical aggregate score. The archive retains every constant-decision interval, including internal decision changes. These post-hoc ranges lie between original grid points. They show a grid omission for two fixed learned margins. They are not independent development validation and do not authorize final scoring.

FEASIBLE_WITNESSES.json preserves the original t=0 row schema and boundary rows with their full source-result SHA256. At 0.1/full, old row 563 has parent=1, child=6 and margin=1,089,809; new row 612 has parent=1, child=8 and margin=2,468,312. At 1/full, old row 151 has parent=1, child=9 and margin=−611,399; new row 612 has margin=−159,619. The stored rows retain their original t=0 predictions. They are not relabeled as observations from new thresholds.

## Perfect-branch oracle

Branches are exactly the same across both representations and all four fitted routers.

| Branch variant | Parent old/new correct | Child old/new correct | Label-aware oracle old/new correct |
|---|---|---|---|
| Full child | 96/100, 0/60 | 88/100, 51/60 | 97/100, 51/60 |
| New-only child | 96/100, 0/60 | 0/100, 55/60 | 96/100, 55/60 |

The oracle uses the answer label to choose a correct branch if one exists. It is an upper bound for these fixed branches, not an implementable router or a learned circuit. The Cauchy representation changes margin ordering; it does not improve either branch's own predictions.

## Costs and scope

| Measured scope | ai395 wall seconds | CI wall seconds |
|---|---:|---:|
| Entire native verification/study/fix/format wrapper | 47.559010 | 63.717836 |
| Crate-test command, including build preparation | 12.385162 | 25.679407 |
| Explicit example-test command | 1.115676 | 1.367028 |
| Release build | 22.202681 | 25.275651 |
| Entire 238-command native study driver | 2.018682 | 2.267253 |
| Sum of native child wall intervals within study | 1.779397 | 1.966422 |
| Scoped fix | 7.729705 | 7.982210 |
| Format | 0.314585 | 0.414778 |

Study child CPU is 1.351957 seconds locally and 1.936676 seconds in CI. Its nested native-only CPU subtotals are 1.071783 and 1.601237 seconds; **do not add nested levels twice**. Original source/tool acquisition is retained separately in local/outer/PREPARATION.json and the unedited logs. The earlier linear study took 0.915070 seconds wall locally; these measurements provide no training-speed advantage for this kernel.

Each encoder preparation records 645,120 distance terms; each cold validation records 129,024 terms. Each input forward records 4,096 distance terms and 64 integer divisions. Each 160-row evaluation executes all three heads and all three encoders, with 655,360 router distance terms and 10,240 divisions. Centers occupy 32,768 word bytes; this is not process RSS. Decoder, process, build, fit and repeated preparation costs are retained.

The original diagnostic output was actually read back and source-hash verified, but its original process-start acknowledgement and exact-key reconciliation timed out without returning a job ID. This package does not invent a durable job success. That output records exit 0, 0.364815 seconds wall and 0.327859 CPU. Independent V8 validation and the later accepted PTY archive recovery verified its numerical results.

The separate accepted CI readback took 3.612619 seconds wall (3.332953 seconds downloading) and 0.299971 CPU. Archive construction took 6.867317 seconds wall and 6.849957 CPU. Independent archive recovery took 0.837604 seconds wall and 0.837167 CPU. These are evidence-processing costs, not model-training costs.

The representation has 64 centers chosen from the original 160 training inputs without labels, uses an integer Cauchy kernel, and binds the immutable canonical encoder to the original SharedEncoderDriver/Owner and Cell heads. The topology was authored. Nothing here establishes real-user training rights, autonomous circuit discovery, multi-teacher foundation-model transfer, general backpropagation replacement, or proof-of-useful-work reward eligibility.

## Recover the complete evidence

complete-kernel-router-evidence.tar.xz is 3,170,924 bytes with SHA256:

bc5dcff3d1933ca6b22327bae5ec2bf0624d49dd1b7fc7abde4c9393369e8442

It contains 2,258 regular-file members, a 2,257-entry byte manifest, and 33,125,959 uncompressed bytes. It preserves complete original local and linear execution directories, the original CI ZIP and full job log, 96 pinned source files, the three exact local ELF files, all diagnostic source/results and the independent BigInt reports. The outer packaging metadata includes transport-part hashes; the repository stores the reconstructed binary archive directly.

Run with Python standard library only:

~~~sh
python3 recover_verify.py complete-kernel-router-evidence.tar.xz PACKAGING.json /tmp/hepta-kernel-router-recovered
~~~

This verifies every archive byte, the three original execution inventories, all 672 recorded modes and 107,520 raw prediction rows, cross-host equality, and all 2,576 threshold intervals. It executes no native model and reads no final pool. The supplied script was actually executed with the recorded archive and passed; its full terminal receipt is RECOVERY_PTY.json.

For an independent Node/V8 interval reproduction after recovery:

~~~sh
node /tmp/hepta-kernel-router-recovered/diagnostic_v8/reproduce.js /tmp/hepta-kernel-router-recovered
~~~

The original BigInt implementation and result were actually evaluated in the tool V8 environment. This Node wrapper is provided for reproduction; a separate Node subprocess execution is not claimed.

No workflow or runtime default is changed by this results PR.

## Published-byte readback

The GitHub contents reader returns no body for this binary above its inline-content limit; no empty-body result was counted as verification. A separate accepted ai395 PTY performed an isolated bare Git fetch of published commit ff0bd1f9e671caf560e0c92c694f83592f3414ab and a Git show of the archive. All 3,170,924 published bytes have the exact SHA256 stated above. The readback took 9.797036 seconds wall and executed no model. PUBLISHED_ARCHIVE_READBACK.json, its complete terminal receipt, and the exact downloader source are supplied. The follow-up receipt commit leaves archive blob 62c81fd968741e927a56e81e5c0718bb08a66ec7 unchanged.
