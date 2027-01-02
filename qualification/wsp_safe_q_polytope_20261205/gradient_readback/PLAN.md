# Exact retained-gradient patch readback

Read the completed FISTA and Adam training and native outputs. Derive each
candidate's 147 exact little-endian binary64 word changes relative to trained
608e, verify all 4,177 protected words and all other JSON fields by reconstructing
the full serialized candidate byte-for-byte, and retain both failures. Do not
run any model, optimizer, source preparation, sampling or owner action.

Bind the existing 3bc9b4 training RESULT and e5a9eb native RESULT plus both
candidate SHAs before collection. Inventory both complete retained experiment
directories without copying raw request/response streams. This manifest is a
readback snapshot, not a new scientific evaluation or claim of crash durability.

One CPU, 512 MiB address space, 45 CPU seconds, 60-second outer allowance.
The original training and native source/results remain immutable. No result is
used to select another candidate. All outputs use a new create-only directory.
