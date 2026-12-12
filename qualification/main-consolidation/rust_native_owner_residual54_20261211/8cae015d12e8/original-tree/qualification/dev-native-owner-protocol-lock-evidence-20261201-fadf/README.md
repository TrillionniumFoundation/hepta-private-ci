# Native owner protocol dependency-lock evidence

The original hosted dependency-lock qualification completed successfully for product `66f5a6f035308c2538fd99fe583629ce8c97aaba`. It ran the actual repository lock generator and checker. The generated `MODULE.bazel.lock` was byte-identical to the original: Git blob `14aa1e84d3f064cbfbec69b528b725740fe21b8c`, 1,758,055 bytes, SHA-256 `e266be1d437792d5713608df41f10d2fa8e58ba5f85681c00cf0a097222e432c`.

## Exact original execution

The qualifier source is `eae8ee4a27bdfeafd2bec3c7417c35c46e44e033` in #7893. Its original run is `46717477827`, job `142893433558`, artifact `15526330963`. The unchanged ZIP is 829,133 bytes, SHA-256 `c2b74317221c9debc7a650305a9ec3293283808cd8b0c1b394c20de35b7e2418`, Git blob `8d2d22e2d3b1a3a813278321f7ed39849172eb2a`.

All nine original commands exited zero: the two tool version observations, the fixed-base source formatter, `just bazel-lock-update`, `just bazel-lock-check`, three actual target queries, and `git diff --check`. The queries resolved the protocol library, the real `native_worker_dev_owner` integration target, and the Worker binary. The full command arguments and individual CPU/wall observations remain in the original readback and `PROVENANCE.json`.

The formatter command was `just fmt --check --base 5cb7302ff404aa8df0421d9109ffd6f11b8b4f64`. It establishes that changed-source formatting gate; it is not a claim that unfiltered repository formatting or native package tests passed.

## Original-byte custody

The original readback checked all 289 ZIP members, 288 manifest files, and 256 selected raw source files against the fixed, nontruncated source Git tree. It checked the original and generated lock bytes and the empty source diff. That earlier complete verification is retained here without executing the reader or generator again.

`ORIGINAL.zip` reuses the already verified immutable Git object. The current custody stage does not redownload it or claim a second complete archive verification. `READBACK.json.gz`, `SOURCE_GIT_INPUT.json.gz`, and `FULL_JOB.log.gz` preserve the original text bytes; `CONTAINERS.json` records both compressed and exact raw identities. `ORIGINAL_NETWORK_READER.py` is the original reader source for inspection, not a program executed by this publication.

The only large-file policy change is the exact `ORIGINAL.zip` path, with its fixed SHA-256 recorded beside it. The default 512,000-byte limit and checker remain unchanged.

## Limits

No native package, privileged owner fixture, model, evaluation task, or training ran in this lock qualification. Its measured wrapper wall time was 48.926706874999994 seconds. The recorded child CPU excludes any unestablished detached service accounting; it is not complete machine, inference, or learning cost.

This dependency result does not replace the separate native failures or later repair qualifications. In particular, the later D2 and D3 record failures remain failures; this archive does not establish a successful Memory ACK, Replay authority, user training permission, or useful-work settlement.
