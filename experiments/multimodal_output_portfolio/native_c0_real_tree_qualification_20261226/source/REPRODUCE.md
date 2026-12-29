# Pending first execution

Only root publication with `ndu.native-c0.real-tree.publication.v1` can authorize the fixed `first_qualification_q1` output. Required fields: commit, source_manifest_sha256, executor_manifest_sha256, source_full_readback_passed=true, paired372_train_only_original_success_verified=true, authorize_once="first_qualification_q1".

Normal host: rog. Outer: /usr/bin/python3.14 -I -S -B execution/supervise.py --source ABS/source --output ABS/first_qualification_q1 --commit ACTUAL_COMMIT --source-manifest SOURCE_SHA --executor-manifest EXECUTOR_SHA --publication ABS/ROOT_ACTUAL_PUBLICATION.json.

One normal durable job, fixed key, nice15, CPUQuota100, MemoryMax2GiB, timeout240, four thread variables=1 and PYTHONDONTWRITEBYTECODE=1. The child uses -I -B and frozen NumPy, while the outer and static builder use -I -S -B. The offline locked Cargo build targets only the new numeric bin, not tests. Existing Cargo cache absence is a retained failure, never an install/network fallback.

The actual source/controls/result/archive or failed prefix remains separate from previous25/10 tests and from later full-initial-law work. Static AST is not compilation or scientific qualification.
