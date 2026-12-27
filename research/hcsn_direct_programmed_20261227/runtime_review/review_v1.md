# Independent runtime session review

Reviewed file: `tools/hcsn/direct_programmed_stem_20261227/runtime.py`.

Reviewed SHA-256: `2d9ec4abfe7312108ef4347a82b647f3c70eeedd5139be50722b7cd53a078049`.

This review concerns an isolated explicit-feature inference/session replay API. It does not treat the adapter as a CellOwner, authorization boundary, production owner, or general RSI capability. No runtime source was edited by the reviewer. Root's independent GPU roundtrip qualification remains separate.

## Three reproduced defects

1. **Mixed Python boolean inputs evade the declared numeric contract.** `run()` first calls `np.asarray(features)`, then `validate_inputs(raw)`. A mixed list containing `True` and floats becomes a float array, so the validator loses the original boolean coordinate. The direct validator rejects that same original list. In the actual session wrapper with a numeric-free stand-in model, the invalid input reached the model and advanced revision to 1. Validate the original object before coercion, while retaining the 2D and 1..4096 step limits and post-FP32 validation.

2. **Snapshot generation has equality checking but no strict type check.** The constructor requires `type(generation) is int`, but restore only compares the stored value with the session value. JSON `false` compares equal to integer 0, and the malformed snapshot was accepted. Require a nonnegative exact integer for the restored generation before comparison.

3. **Checksum and decoding can consume different state bytes.** Restore hashes `state.npz` with a separate file read and subsequently reopens it through `np.load(path)`. The fixture overwrote the NPZ immediately after hashing; restore accepted boundary 0.875 although the manifest pinned the prior boundary 0.25, and the final disk checksum differed from the pinned value. Read the state once into a bounded bytes buffer, hash that exact buffer, and decode with `np.load(io.BytesIO(payload), allow_pickle=False)`. A single open descriptor prevents rename/reopen replacement but does not prevent an in-place writer changing the same inode between hashing and decoding.

Reproduction observations are in `runtime_contract_review_20261227.json`. They use CPU session-contract fixtures with numeric-free stand-ins, not Torch, real model weights, or GPU inference. They test the actual wrapper's validation and restore methods at the exact source hash above. These observations do not describe any later root revision.

## Positive findings within the reviewed scope

- Construction manifest identity, known preset/config, semantic rule contract and source-file hashes are checked before use. The runtime requires the exact construction-source inventory.
- Parameter names, duplicates, shapes, scalar dtype, element counts and total count are matched against the executable graph. Tensor bytes are hashed, object loading is disabled, and finite values are required.
- Weights are loaded once and shared by inference sessions; recurrent state is cloned into each session. The current pinned backbone uses out-of-place recurrence and does not mutate the supplied old state during forward.
- Invalid revision/input checks precede forward. Hidden/rule nonfinite checks precede the wrapper's state/revision commit. Restore stages state parts locally and commits only after its validations complete.
- Snapshot inventory, per-layer state shapes, float32 dtype, finite/unit-range constraints, principal/run/cell scope, model identity and runtime source identity are checked.
- Outputs and saved snapshots explicitly state no effect authority and no native Cell port adoption. The implementation does not infer execution authority from numeric rules or from possession of a model/snapshot hash.

The checksums are content identities for replay. They do not authenticate an external principal or provide production ownership. Python import/module-cache consistency, the selected Torch/runtime build, and serialized use of one session remain execution-environment assumptions unless separately constrained. This review does not introduce a production approval or claim a complete security proof.
