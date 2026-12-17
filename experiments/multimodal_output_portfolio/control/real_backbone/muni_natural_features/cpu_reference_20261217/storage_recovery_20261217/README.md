# ROG task storage observations

Observed on 2026-12-17; these are normal tool responses, not a scientific run.

A create-only write of a few hundred bytes beneath the existing natural-quality task returned `OSError: [Errno 28] No space left on device`. No successful publication was confirmed. This establishes ENOSPC for that operation. Capacity bytes, inode availability, and the exact historical cause of the earlier source-stage launch remain unmeasured.

The one previously identified disposable formatter wheel `/tmp/hepta-ci-partition-format-20261217-v1/ruff.whl` now returns FileNotFound for its containing directory. No cleanup was performed or credited. Two normal registered-alias directory reads returned SSH 255 / connection closed. An explicit-account variant was refused because registered aliases prohibit account/port overrides; no override was applied or retried.

One independent read-only capacity/inventory request was submitted with stable key `ndu-natural-storage-readonly-20261217-v1`. Its immutable identity is job `1a2854ffefd-774e-2c0e`, request digest `f1d60cd0b4bd67f9c572648b6bd0caade191d8f906826b99e7ef912d6ada95c4`. Launch is unknown. The normal status endpoint cannot find the remote job directory. No statvfs or file-size inventory was obtained. This job must not be resubmitted under a new key; subsequent reconciliation must use the original identity.

The earlier source-stage job `1a285340b86-774e-2b4a` remains historically unknown, and its future-launch retirement fence has not been confirmed. Its same-identity source-stage request must not be replayed. None of these observations is a natural-model admission, forward pass, training result, or proof that any unknown historical process did not run. The canonical MUNI/CLIP checkpoints and source files were not modified. There was no manual rewrite of existing runtime history or permissions; normal job admission added its own durable records.

The primary workspace separately reported reconnecting and then offline during this interval. Existing Git evidence remains available. New local execution validation awaits a working execution surface; static review and Git publication continued.

## Later normal native search observation

A bounded native file-name search under the already-known `muni-natural-assets-v1` root used the configured `rog` host, 15-second worker budget, 2,000-entry/128-result limits and artifact-name filters. Its retained search identity is `564178649bb01c33702bddecc0466b1d4dc386d993439b994ce59d891043dfc2`. Admission reported start_unknown/launch_uncertain. Same-identity search_results returned `native search helper unavailable or refused; receipt retained, do not relaunch uncertain starts`. No file inventory or deletion was obtained. This search must be reconciled through its existing identity, not relaunched automatically.
