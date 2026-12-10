# Second empty-patch harness: original failure evidence

The second fixed harness attempt **failed before container creation**. This capsule preserves the original failure, exact selected source and the successful partial-custody behavior. It does not contain an official 46-test result, model prediction, useful-work claim or scientific admission.

| Identity                         | Original value                                                                                                        |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Source / parent of this evidence | `aad98e5ba3d79943068a750979c1524b905b2403`                                                                            |
| Source tree                      | `72f4c79b944a5e24baf8fa89dcb68f3178e9189b`                                                                            |
| Source PR                        | [#7910](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7910)                                         |
| Run / job / attempt              | [46743927452](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46743927452) / 142988297439 / 1 |
| Artifact                         | `15538764461`, `official-empty-patch-e2-46743927452-attempt-1`                                                        |
| Complete ZIP                     | 207,234,378 bytes; SHA256 `5a9b2253cc0c4b84cd36e802900786deb1e74a1df5e89ca4915232bd68025c23`                          |
| Complete original inventory      | 624 file members, 623 manifest entries                                                                                |

## Actual failure and reached phase

The original resource check observed 88,868,515,840 free bytes on the Docker filesystem, exceeding the frozen 32 GiB minimum. The next two actual host commands were:

| Original command                                 | Actual return code | Complete merged stdout/stderr |
| ------------------------------------------------ | ------------------ | ----------------------------- |
| Exact-name `systemctl list-units` inventory      | 0                  | 0 bytes                       |
| Exact-name `systemctl list-unit-files` inventory | 1                  | 0 bytes                       |

The actual supervisor error was `RuntimeError: actual command failed: unit-file-inventory`. Its original command receipts and complete exception trace stop in `CgroupOwner.start`, before any creation intent, image pull or worker invocation. This reached-phase statement is derived from the fixed source and retained trace. The outer result's original **`task_calls: "UNKNOWN"` remains unchanged**, and the actual supervisor return code remains 1. Neither missing tests nor the empty output are relabeled as successful task outcomes.

Official [systemd v255 unit-file listing](https://github.com/systemd/systemd/blob/v255/src/systemctl/systemctl-list-unit-files.c) returns `-ENOENT` when its successfully produced result has zero rows. The [main-function macro](https://github.com/systemd/systemd/blob/v255/src/shared/main-func.h), selected by [systemctl](https://github.com/systemd/systemd/blob/v255/src/systemctl/systemctl.c), maps negative returns to exit 1. That provides a concrete compatibility explanation; it does not establish the unrecorded host version or make arbitrary empty exit-1 output authoritative absence. No compatibility fix or subsequent qualification is included in this evidence branch.

## What was actually preserved and checked

The complete original ZIP was downloaded once and matched its whole length and SHA256. `read_original.py` then verified all 624 names and every one of the 623 original manifest entries without executing archived code. `bind_source.py` independently matched all **35** selected source files to fixed Git identities and verified that the recorded source before and after the run was identical and clean.

The new partial-custody path operated as intended on this failure. It retained two actual loaded-code reports, explicitly marked `OBSERVED_CODE_BYTES_PARTIAL`, and named the missing `execution/worker/loaded-code/FILES.json`. The second reader verified 291 actual retained runtime objects totaling 234,554,957 uncompressed bytes, ten observed candidate source files and 166 wheel-payload observations: all 467 recorded file origins. The 6,682 installed-payload entries are original before/after observed hashes. This reader did not independently recover all 6,682 original installed byte files.

The original engineering reports recorded 53 packages, 6,682 installed payloads, four installed script bodies, twelve wheel controls and six owned-process controls. These reports are preserved as engineering outcomes. Hosted final formatting and blob-policy commands were not reached; no scoped container CPU result or complete physical-cost claim follows.

`ORIGINAL/` contains 25 selected original members in standard gzip containers. Decompression restores their exact original bytes; their raw and gzip identities are indexed in `SOURCE_READBACK.json.gz`. Full original job text, API metadata, reader returns, the single-download receipts and the source pins are also retained. The two readers are the exact code used for the actual readbacks and perform no model, task or archive execution.

`SOURCE_FORMAT_ORIGINAL.zip` preserves the e2 source-preparation driver, original receipt and twelve original formatter logs: 15 members and 14 manifest entries. `PUBLICATION_ORIGINAL.zip` preserves the original creation/readback responses and local I/O note: 19 members and 18 manifest entries. These are original source/publication history, not additional harness attempts.

`DEVELOPMENT_EXPOSURE_IDENTITIES.json.gz` is an identity-only projection of the already frozen eleven-repository panel. All eleven generated official TestSpec/script text in the earlier generation run; they are development-exposed and cannot be reused as an untouched final pool. The projection prints no task, test or patch bodies and performs no new Parquet decoding.

## Full-archive custody limit

The complete 207 MB ZIP is **not committed to this Git tree**. It remains the original GitHub Actions artifact with its original 90-day retention, plus verified transient local copies. One standard long-term-file upload returned `failed`, `transfer_failed`, `file transfer failed`, with no file or library ID. Both original upload intent and failure receipt are retained. No upload retry, alternate upload route or claimed successful long-term attachment is substituted for that failure.

After the initial artifact reader succeeded, a metadata-write process failed to start because the local executor transport disconnected. A later read-only directory check confirmed the metadata files were absent; only the already received original text was then written with create-only file operations. The archive download, original reader and qualification were not restarted. `IO_RECOVERY.json.gz` records that boundary.

`PROVENANCE.json` binds this capsule's source, original results and retained files. The complete archive custody limitation, raw unknowns and original failed run remain open facts. Task, image, patch, budgets, official test panel, old source refs and consumed final data are unchanged by this evidence-only addition.
