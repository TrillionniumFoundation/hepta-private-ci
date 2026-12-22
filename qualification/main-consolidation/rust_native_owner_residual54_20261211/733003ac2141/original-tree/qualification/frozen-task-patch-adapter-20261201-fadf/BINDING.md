# Evaluation binding stage

`bind_evaluation.mjs` is an executable, synchronous metadata validator. It accepts
actual source bytes, decoded task rows, separate producer patch bytes, a TestSpec,
the generated evaluation script bytes, direct OCI manifest/config bytes, and an
independent meter's declared receipt bytes. It performs no external operation.

The binding covers source SHA256, physical row, instance ID, the declared task-row
projection, base commit, test patch, ordered test lists, TestSpec, evaluation
script, fixed evaluator source, image digest/platform, producer operation and
receipt, arm, and meter receipt. A repeated ID cannot overwrite a task. A message
list or a task's gold patch is never used as a missing producer output. The patch
header check establishes a limited unified-diff shape, not applicability or
correctness. Script bytes must match the pinned official TestSpec script framing.

The evaluator locator fixes SWE-Gym/SWE-Bench-Fork commit
`242429c188fcfd06aad13fce9a54d450470bf0ac` and the actual SHA256 values of its
run_evaluation.py and test_spec.py sources. It does not qualify Python dependency
versions or prove those sources executed. The OCI check supports a direct OCI
image manifest, not an index; it hashes actual supplied manifest and config bytes.
Each layer requires a supported tar/gzip/zstd OCI media type, SHA256 descriptor,
and nonnegative safe-integer byte size. Config rootfs must have type `layers` and
the same number of SHA256 diff IDs. This is the explicit subset of
[OCI image-spec v1.1.1](https://github.com/opencontainers/image-spec/blob/v1.1.1/media-types.md)
used here; deprecated nondistributable types and image indexes are not supported.
It does not fetch or verify layer availability. A mutable image tag is refused.

Receipt fields must bind the same task, patch, scripts, image and operation, use
integer nanoseconds, and name a meter distinct from the producer. Those are
declared identities, not proof of independently authenticated owners or physical
measurement. Prior report bytes require the complete current binding and their
own digest; matching metadata still does not establish a fresh execution.

Every result remains `DENY_ALL`, including complete positive fixtures. Missing or
inconsistent fields produce structured refusal. Complete metadata has status
`BOUND_METADATA_REQUIRES_NATIVE_OWNER`; row-decoding provenance, producer origin,
official TestSpec generation, actual image execution, meter authentication, and
physical costs remain unverified. This module cannot turn gold/reference data or
success-only messages into a legitimate online training trajectory.
