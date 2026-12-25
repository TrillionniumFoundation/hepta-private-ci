# Portable source and saved-evidence reproduction

This event executes no subject model, decoder, optimizer, DP or world generator. The bundle retains the complete original training tar.gz, its Git parts/member indices, E6 bytes, all audit code/output, and the separate Pocket4 geometry input archive. Every packaged member is bound in MANIFEST.json.

## Training calibration recovery

1. Verify `joint_formal_attempt2_training.tar.gz` SHA256 is `87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124`, 14316376 bytes.
2. In a fresh audit directory, copy `recover_training_evidence.py`, `CHECKPOINT_METADATA.json`, and the two `source/JOINT_TRAINING_*.json` files.
3. Split the verified archive in the exact order/sizes recorded by JOINT_TRAINING_PARTS.json, writing `gitparts/<git_blob_sha>`; verify each Git blob identity `sha1(b'blob '+decimal_length+b'\0'+bytes)`.
4. Run the recovery script in that fresh directory. The archive output name must not already exist there. It reconstructs the tar, checks every member, retains calibration/source model evidence, verifies all 64 packet hashes, recounts recorded predictions, and compares the smoothed confusion with E6 metadata.
5. The expected counts are [[32,0],[0,32]], source data hash `621dc94bb126aca8822037c5b8dafcbf2c7a34bc3f9eb8cd4f9960d59e5b4bbd`. No decoder inference is repeated.

The failed-local-git script is preserved only as a failed recovery event; immutable Git blobs were subsequently fetched as base64 and byte-verified. Do not silently use it as the successful path.

## Pocket4 saved geometry review

Extract the nested original geometry zip in a fresh directory. Import `review_pocket4_saved_bound` as a Python module without calling main automatically; set its `E` to the extracted evidence directory containing RESULT.private.json and FP32_NORM_BOUND.json, `ADAPTER` to the saved child safetensors, and `HERE` to a new output directory, then call main(). These globals select saved files only. The independent review rereads and verifies input hashes and recomputes all Fraction geometry/rounding bounds. No Torch/model import occurs.

The source remains byte-identical to the executed review. The original numerical evidence stays unchanged; the new review receives a new output identity and environment.

## Statistical bound

CALIBRATION_COVERAGE_ARITHMETIC.json stores exact rational lower/upper endpoints. Verify `(1-u_upper)^32 <= delta <= (1-u_lower)^32` with Fraction. The main next-stage proposal uses delta=1/200 per row; delta=1/40 is only the fixed-fit theoretical comparison. It is not necessary to replay an Actor to check these inequalities.

## Subsequent scientific experiments

No new candidate qualification is included in this source audit. The six-arm 241-development/new64 plan must be frozen separately, including all information/numeric/cost contracts, before any new numerical result is interpreted as that experiment.
