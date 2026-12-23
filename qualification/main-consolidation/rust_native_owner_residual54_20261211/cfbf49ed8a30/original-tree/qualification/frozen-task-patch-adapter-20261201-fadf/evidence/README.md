# Frozen task binding: original evidence and independent readback

This stage preserves the exact first read of all 2,438 task rows and the actual
schema-control executions. No model, task, Docker container or training run was
performed. All stages retain `DENY_ALL`, zero admitted tasks, and the existing
science protocol's unfilled fields and retention gates.

| Evidence                                         | Actual result                                                                             |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| First complete task-schema read                  | 2,438 distinct IDs, 2,228 strict schema-valid rows, 210 empty PASS_TO_PASS lists retained |
| Other test-list errors                           | No observed parse/type errors, repeated names, overlap, or duplicate IDs                  |
| A authored schema controls                       | 7 passed, 0 failed                                                                        |
| Original B with the same strengthened C controls | Exit 1; 24 passed, 5 failed, all specific OCI descriptor/rootfs assertions                |
| Corrected B with unchanged C controls            | Exit 0; 29 passed, 0 failed                                                               |
| Independent artifact reader                      | Exit 0; original source/command/outcome identities and all denominators match             |

The five actual baseline failures were null layer descriptor, unsupported layer
media type, malformed layer digest, fractional layer size, and mismatched rootfs
layer count. The original implementation, corrected implementation, unchanged
control source, full logs and command receipts are retained. An environment or
compile error is not counted as the baseline failure. Positive controls are
explicit schema fixtures, not authenticated producer or meter operations.

`EVIDENCE.zip` is 484,874 bytes, SHA256
`edaa7314839f5d7c1be42b358c28a3235ef0f829cc9d0fd7fd006e73a274c13c`.
All 34 members, including all 33 manifest entries, were checked. It is below the
unchanged 512,000-byte default policy; no asset exception is required.
`IDENTITY.json` also records the actual authored source bytes and Git blob IDs.

The A source files were materialized after the initial read from unchanged files
whose bytes match the original SOURCE_BEFORE receipt. PROVENANCE labels those
later source copies explicitly; they are not described as original earlier ZIP
members. Raw Parquet bytes are identified by the original fixed public source and
SHA256; they are not copied into this repository. The gold patch column was not
decoded, and the old consumed digits final was not accessed.

`verify_evidence.py` reads existing artifacts and hashes the original input without
decoding it again. It independently recounts saved reports and checks source and
runtime identity; it is not a second Parquet implementation or a task evaluator.
Its arguments are `--input` for the materialized evidence, `--source` for the
candidate source directory, `--parquet` for the exact original input, `--node` for
the original Node executable, and `--output` for a new result path.

The first read's 3.725617 wall seconds and 4.306516 waited child CPU seconds are
parser costs only. The separate control costs and original failure costs remain
in their receipts. None is a training speed result, full-system cost, or billable
useful-work claim. The 210 empty software regression-test lists say nothing about
Cell performance on an independent old-task retention panel.
