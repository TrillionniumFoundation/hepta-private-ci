# Native64 Q24 ABI and batch research — frozen compiler / inputs

This is the first review stage of an execution diagnostic. It freezes two existing native CellHead artifacts, 64 already-used parent-training inputs, the two explicit HIA lowering paths, and the success / refusal criteria before model execution. A following runner stage will compare fresh HIA output with the actual Rust codec and evaluation owner.

## Sources and selection

The source artifacts came from retention workflow 46534932207 at `3d33174a7d2d50c80b666f86000c10c3aec736f3`. Their original byte hashes are in `PROTOCOL.json` and `FROZEN_INPUTS.json`; the bytes were copied unchanged. Parent and weight-0 child each have 64 features, 10 action outputs, value, and uncertainty.

`TRAINING_PREFIX.json` contains the first 64 rows of the existing 125-row parent-training array, in its existing order. Labels are omitted. Pixel normalization is exactly the original integer formula `pixel * (2^24 / 16)`. Inputs originated in [UCI Optical Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits), via sklearn's existing 1,797-example source. These rows are previously used training inputs and provide no independent accuracy evidence. No UCI 3,823-example final partition is opened or scored.

## Two concrete paths

1. `compile_native64.py` is a scoped derivative of the corrected scalar compiler from #7711 at `844f2272620510b06f08fdc9d5551bb8a65e6fc9`. It admits exactly 64 input coordinates. Each of the 12 row functions accepts 64 signed-i64 arguments; immutable weights remain constants. Each complete head requires all rows to succeed.
2. `compile_bytebatch.py` uses the separate borrowed-byte ABI actually implemented in external Hepta `f33d8da316de8fdf27b504371f1a5310997ff548`. It emits one weights/bias/features/output buffer function for batches of 1..64 examples. The same program can evaluate both parent and child without rebuilding constants. The existing Core only provides u8 memory loads and stores, so little-endian i64 assembly is explicit. No typed tensor or SIMD operation is assumed.

Both paths use checked signed arithmetic and exactly one division toward zero after each complete affine accumulation. They reject input / weight / bias values outside ±8Q, outputs outside ±8Q, and negative uncertainty. The symbolic absolute bound includes bias and every intermediate prefix: `8Q*Q + 64*(8Q)^2 = 1155173304420532224 < i64::MAX`. No general i128-to-i64 lowering is claimed.

The buffer function first checks exact buffer shapes and the fixed batch bound. The native wrapper separately checks per-buffer extent, null pointers, address overflow and mutable overlap. Pointers are supplied by the pinned disposable runner's owned allocations; numeric checks alone do not authenticate pointer liveness. If a later output traps, earlier bytes may have been written; the entire call is rejected and partial output is diagnostic only.

## Frozen observations to collect

Batches are fixed at 1, 8, 32 and 64, for both heads. Each has one first pass, one warmup and five measured repeats. Exact cardinalities, eight negative cases, four ingress-binding cases, byte hashes and limits are listed in `PROTOCOL.json`.

The primary comparison is exact Q24 / digest / abstain correspondence to the actual original Rust owner. Cost records must include compile/link, buffer preparation and hashing, child wall, FFI calls, and Rust codec/encoder/owner scopes. An efficient call boundary is a hypothesis; the byte-loop implementation may be slower. No training benefit, statistical speedup, full-model equivalence or production adoption is claimed.

## Actual source-only precheck

The pinned f33 verifier and machine emitter accepted the borrowed program. `PRECHECK_RESULT.json` records:

- Core SHA256 `2335c53265f8e86fd928ea805fef6647fa0a23e706cec4c6f168c2ccdb66171f`, 26,600 canonical bytes.
- Frames: read_i64 576 bytes; store_i64 448; evaluate_batch 1,520.
- Relocatable object: 10,408 bytes.
- 0.040665 seconds for this verifier/emitter scope.

This precheck did **not** link or execute native code and did not obtain Rust-reference outputs. It is not a test pass for the numerical diagnostic.

The small 396-line compiler stage is separate from orchestration. The larger generated input diff consists of fixed public-data coordinates, with explicit original-role and artifact pins. Production and runtime authority remain DENY_ALL.
