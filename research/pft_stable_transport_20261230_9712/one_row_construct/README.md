# Single original base-row construction

This source implements the fixed ONE_ROW_CONSTRUCTION_PROTOCOL.json. It has two predefined row choices, each stored as an absolute F32 row and an absolute F16 row reloaded as F32. It does not select a winner, add a radius constraint, retune, retry, or modify production files.

## Numerical scope

The prescribed gauges imply y >= 1 over the reals. The program computes z0 and f0 with the original full F64 scorer on captured H1, then forms c from those rounded values. This is not an exact-real bound for the original stored-coefficient graph. The constructed and stored rows are evaluated again through the complete F64 graph; no anchored difference replaces that evaluation.

A positive computed y slightly below 1 is retained and reported without clipping or changing the gauge. The positive-branch real bracket [y,2y] holds for all y > 0. Both endpoint residuals are checked in F64 before and after exactly 64 bisections and retained privately. Nonpositive/nonfinite y, bracket failure, or overflow is a structured failure. No interval-bound claim is made.

One thin SVD is shared by both choices. All 42 singular values must exceed eps_float64*max(shape)*sigma_max; no directions are truncated and no ridge is introduced. Minimum norm refers only to the selected gauge and selected positive-branch preactivation targets. Missing signs produce unavailable records without replacements.

The full original physical body norm is the Frobenius norm of base_w1 after adding its original four-row LoRA. The previous block scale is the bound input body_scale. These scales are reported and impose no radius.

## Running

Set OPENBLAS_NUM_THREADS=1 and OMP_NUM_THREADS=1. Use the original Torch 2.13.0+cpu environment and the task-isolated SciPy 1.17.0 path. The external supervisor must enforce 120 seconds separately for construction and replay, retaining timeout/failure receipts.

Common arguments:
--inputs PRIVATE_NPZ --input-manifest INPUT_MANIFEST --protocol PROTOCOL
--protocol-sha256 PROTOCOL_SHA --source-manifest SOURCE_MANIFEST
--source-manifest-sha256 SOURCE_MANIFEST_SHA --source-root SOURCE_ROOT

Construction:
python one_row_construct.py --stage construct COMMON_ARGUMENTS --out FRESH_DIR

Outputs: ONE_ROW_CONSTRUCTION_RESULTS.json, ONE_ROW_CANDIDATES.private.npz, ONE_ROW_CANDIDATE_MANIFEST.json, ONE_ROW_CONSTRUCTION_SEAL.json. Verify the seal and all three bound output hashes before replay.

Replay:
python one_row_construct.py --stage native COMMON_ARGUMENTS --out FRESH_DIR
--construction-seal VERIFIED_SEAL --construction-seal-sha256 VERIFIED_SEAL_SHA

Outputs: ONE_ROW_NATIVE_RESULTS.json and ONE_ROW_NATIVE_ARRAYS.private.npz. Private arrays retain baseline/candidate logits and selected native preactivations. The original per-group [1,7,768] graph is used. Qualification requires baseline_all_bitwise_equal and fixed_base_biases_and_lora_unchanged as well as finite candidate outputs; status=replayed alone is insufficient.

The public candidate manifest exposes the planned name, row index, NPZ keys, storage dtype/shape, original F32 row SHA, stored SHA, and exact reloaded-F32 SHA. All original rows and profiles are independent private arrays. This permits a separate later 768-word patch/rollback check, without claiming HIA semantics here.

The ten synthetic tests use generated tensors only, including width-768 serialization, zero/minimum-norm/nullspace controls, both signs, ties/missing signs, rank/shape/nonfinite/bracket guards, F16 overflow, and input-tampering rejection. Native Torch was not exercised by local tests. The two new Python files total 459 lines; reference files are unchanged provenance.

All real results concern six exposed groups from three historical TRAIN examples. There is no new holdout, unseen-input retention claim, unknown-weight recovery, global minimum-norm claim across gauges, decentralized efficiency claim, or production admission.
