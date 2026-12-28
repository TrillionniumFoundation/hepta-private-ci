# Two actual native input-conditioned router executions

This evidence preserves the exact `b45fc28bf5e6c50aeed01f4c3b23578495ee9957` runner and its frozen protocol. Both executions completed; **all 56 candidates failed the unchanged learning gate**. No final data was downloaded or scored, no candidate was selected, and no model was adopted or rewarded.

## Executions and costs

| Item | Independent ai395 execution | GitHub Actions execution |
|---|---:|---:|
| Durable job / run | `1a22efd55ac-4d5a-253` | [46542852977 / 142285784075](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46542852977/job/142285784075) |
| Original crate tests | 239 passed, 0 skipped | 239 passed, 0 skipped |
| Test body / wrapper wall | 0.630 / 11.031919 s | 3.199 / 25.828127 s |
| Release-build wall / child CPU | 22.705256 / 42.922264 s | 21.972001 / 42.698622 s |
| Study wall / child CPU | 0.915070 / 0.675847 s | 1.065925 / 0.995594 s |
| Full runner wall | 42.494570 s | 57.820288 s |
| Native router fits | 4 | 4 |
| Candidates / intervention evaluations | 56 / 224 | 56 / 224 |
| Label-only perturbation | passed | passed |
| Eligible candidates | 0 | 0 |

Study wrapper CPU already includes its synchronous native children. Do not add nested measurements twice. The local preparation record additionally retains exact clone, source fetch, checkout, tool validation and their wall costs. Tool binaries were copied from the separately verified HIA preparation; neither download cost nor already populated Cargo caches are misreported as cold training.

Each candidate used 160 development rows: 60 new and 100 old. Native parent/child models were independently refit and required to equal the predeclared canonical artifact hashes before evaluation. Routing used pixels only; changing report labels left every route and prediction unchanged. All 224 per-candidate prediction vectors matched exactly between the two hosts, as did every router artifact and the actual post-tool source.

## Scientific result

| Candidate | New correct / 60 | Old correct / 100 | Previously correct old rows broken |
|---|---:|---:|---:|
| ridge 10, threshold +Q/4, full child | 37 | 96 | 0 |
| ridge 10, threshold 0, full child | 47 | 95 | 1 |
| ridge 1, threshold -Q/4, full child | 49 | 94 | 3 |
| ridge 0.1, threshold -Q/2, full child | 51 | 91 | 6 |
| ridge 10, threshold -Q/4, new-only child | 54 | 63 | 33 |
| ridge 10, threshold -Q/2, new-only child | 55 | 43 | 53 |

The gate required zero old regressions and at least 48/60 new correct answers. The best zero-regression result was 37/60. Among candidates meeting the new-task threshold, at least three previously correct old answers were broken. These observed failures motivate investigating a different representation; they do not prove that every nonlinear route or neural circuit must fail.

The complete archives retain every candidate, all four interventions (intact, cut-parent, cut-child, fixed mismatched route), full row predictions, artifacts, source identities, subprocess commands, failures and timing records. The fixed mismatch is one diagnostic, not a universal causal proof. All three heads run in each control, so this experiment establishes neither sparse-inference efficiency nor a training advantage over backpropagation. The topology was authored.

## Immutable material

| File | Bytes | SHA-256 |
|---|---:|---|
| `LOCAL_FULL_WITH_ELFS.zip` | 4,563,583 | `22d6ba01428dda77f2bcc121f3119ce5847fb0668fe2dc09650462e695ee7e8b` |
| `CI_ORIGINAL_46542852977.zip` | 1,178,759 | `78a7b7036a4fac2f49d8a8821a92c788ea0c78db61b12f8f15a2bce301d1a2c0` |

Both original ZIPs are tracked as ordered pieces of at most 500,000 bytes in
corresponding `.zip.parts/` directories. The manifests bind all piece hashes and
the complete original ZIP byte count, SHA-256 and Git blob identity. Restore to
new paths outside this checkout before opening the archives:

```bash
python3 scripts/restore_blob_parts.py qualification/dense-router-results-20261201/LOCAL_FULL_WITH_ELFS.zip.parts/manifest.json --output /tmp/hepta-router-local-full.zip
python3 scripts/restore_blob_parts.py qualification/dense-router-results-20261201/CI_ORIGINAL_46542852977.zip.parts/manifest.json --output /tmp/hepta-router-ci-original.zip
```

The restorer verifies all bytes before publishing either output and refuses to
overwrite an existing destination. The existing 512,000-byte file policy and
original Git history remain unchanged.

The local archive has 1,048 files, with 1,047 outer manifest entries verified by rereading ZIP bytes. Its unmodified original execution contains 1,032 files, including a 1,031-entry manifest that was fully checked before packaging. It also preserves the three actual release ELFs, pre-tool and post-tool Rust source, final diff and preparation logs. The original CI ZIP has 1,032 files and all 1,031 manifest entries verified; its GitHub artifact ID is `15437419415`. Neither archive is regenerated from a summary.

Actual local executable SHA-256:

- `digits_head_compare`: `143e1eef1c16c0116e72fd9d8516daaf708ce318d5a31625a0b29fa8ab91b723` (4,087,928 bytes).
- `digits_retention`: `b442a5d2b7587b0260915e11ddd5febda4e2fbd3ab51724ac4f7ace374a3cda2` (3,579,536 bytes).
- `digits_router`: `3bfcea51a63edda3e974c8ee89f6e8cb2933aaf7dff01dabff76d4f911f8a936` (3,871,544 bytes).

The original engine source has SHA-256 `3e61b038e4306b220bd4b180055410c106d121c255950501298ac95586392d7c`. Both runs produced the same formatting-only output: SHA-256 `c2f0c6c1be75c77eccd70defebaed67735e6c581645df7cf7280a4af1bc96376`, Git blob `aba5d12bcbbe93c66bee240b0bf004098b780e72`. That output is committed in engine `3690b694da78f1512f64b0730aa15d147d622986` and runner `6c268010bb34198b89723f32738c968ea856de3e`. Tests preceded scoped fix and explicit-base formatting, with no manual tests afterward. These later commits are a separate source epoch.

Independent ZIP verification jobs `1a22f059e36-4d5a-25c` and `1a22f07b852-4d5a-25e` exited zero with complete durable output. Integrity readback is not a new model run. Public-data research remains DENY_ALL: no authenticated user trajectory, live admission, payment, learned graph discovery, final generalization result or foundation-model claim is implied.
