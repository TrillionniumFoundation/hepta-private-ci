# Matrix actual lock generation

The first qualification of `9444c468baed9ce62e3fc5153d413d6e4d656274` ran the original lock generation and check on Linux, Intel macOS and ARM macOS. All three jobs then failed the unchanged zero-drift assertion. Native tests and Clippy did not execute. This failure remains part of the qualification record.

The three generated MODULE locks are byte-identical. Their only semantic change adds Tokio `rt` to the vendored Matrix dependency fact. Cargo.lock remains byte-identical to the parent. The committed MODULE.bazel.lock is the actual generated output, without manual editing.

`GENERATION.json` binds the source, jobs, original artifacts and resulting lock. Each original ZIP is retained in three consecutive parts below the existing blob-size limit. Concatenate its `part-1`, `part-2`, and `part-3`, then verify the complete ZIP SHA256 before extraction. Each ZIP retains the full Cargo metadata, original locks, generated diff and both lock command logs.

`failure-logs.tar.gz` retains all three complete tool-decoded job logs, original job/step statuses and the extracted artifact member index. The exact native workflow, deadline, KDF, security checks and retry policy remain unchanged. A new source-head workflow must establish zero drift and actual native outcomes; generation alone is not runtime qualification.
