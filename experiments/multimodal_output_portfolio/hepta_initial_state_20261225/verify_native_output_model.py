"""Compare executed native exits to original NPZ words and real QVI reference.

No subprocess is run here, no training/confirmation inputs are generated, and
no labels or reconstruction targets enter this qualification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

import infer_qvi_policy as inference
import joint_model as model
import qvi_batch as q
from verify_native_identity import flat_state, model_bytes, words

TOLERANCE = 2e-11


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify(checkpoint, arm, directory):
    p, mean = inference.load_model(checkpoint, arm)
    manifest = json.loads((directory/"EXPORT_MANIFEST.json").read_text())
    blob = (directory/"model.hcsno").read_bytes()
    checkpoint_sha = sha(checkpoint.read_bytes())
    expected_header = b"HCSNO001" + struct.pack(">II", 1, int(arm == "conditioned")) + bytes.fromhex(checkpoint_sha)
    adapter = p.get("adapter", np.zeros((8, 6)))
    expected_arrays = (mean, p["encoder_w"], p["encoder_b"], p["body"], adapter, p["head_w"], p["head_b"])
    expected_payload = b"".join(np.asarray(a, dtype="<f8", order="C").tobytes() for a in expected_arrays)
    assert blob == expected_header + expected_payload, "original checkpoint words differ from envelope"
    assert len(blob) == 7176 and sha(blob) == manifest["model_sha256"]
    assert checkpoint_sha == manifest["checkpoint_sha256"] and manifest["arm"] == arm
    records, scalar_count, maximum_error, maximum_scaled_error = [], 0, 0., 0.
    initial_by_case = {}

    def compare(actual, expected, name):
        nonlocal scalar_count, maximum_error, maximum_scaled_error
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name
        error = np.abs(a-b)
        scaled = error/(1+np.abs(b))
        maximum_error = max(maximum_error, float(np.max(error)))
        maximum_scaled_error = max(maximum_scaled_error, float(np.max(scaled)))
        scalar_count += a.size
        assert np.max(scaled) <= TOLERANCE, (name, float(np.max(scaled)), TOLERANCE)

    assert len(manifest["synthetic_requests"]) == 16
    assert {r["name"] for r in manifest["synthetic_requests"]} == {
        f"case{i:02d}_depth{depth:02d}.hcsni" for i in range(4) for depth in model.DEPTHS}
    for request in manifest["synthetic_requests"]:
        name = request["name"]
        raw = (directory/"requests"/name).read_bytes()
        assert sha(raw) == request["sha256"] and len(raw) == 564 and raw[:8] == b"HCSNI001"
        depth = struct.unpack(">I", raw[8:12])[0]
        pixels = np.frombuffer(raw, dtype="<f8", count=64, offset=44)
        uniform = struct.unpack("<d", raw[556:564])[0]
        native_path = directory/"native_outputs"/(Path(name).stem+".json")
        native = json.loads(native_path.read_bytes())
        assert native["schema"] == "hepta.hcsn.qvi.output-native-probe.v1"
        assert native["profile"] == "hepta.hcsn.qvi.output.v1.HCSNO001.f64le.observed-checkerboard-64.encoder-5.reset-deposit.dual-10-32"
        assert native["arm"] == {"fixed": "FixedInitial", "conditioned": "ConditionedInitial"}[arm]
        assert native["authority"] == "deny_all" and native["model_f64_roundtrip"] is True
        assert native["model_digest"] == sha(blob) and native["checkpoint_digest"] == checkpoint_sha
        assert native["source_digest"] == raw[12:44].hex() and native["request_digest"] == sha(raw)
        assert native["input_digest"] == sha(b"hepta.hcsn.qvi.observed-checkerboard.v1"+raw[44:556])
        assert np.asarray(native["observed_pixels"], dtype="<f8").tobytes() == raw[44:556]
        assert native["unit_uniform"] == uniform
        assert (native["exit_depth"], native["executed_ticks"], native["charged_units"], native["controller_calls"]) == (depth, depth, 3+depth, 0)
        assert native["unit_price"] == .0005 and native["tariff_unit"] == "abstract_encoder_tick_head"
        assert native["image_mode"] == "L" and native["image_size"] == [8, 8]
        encoded = inference.input_features(p, pixels[None], mean)
        trace = q.rollout(p["body"], encoded, depth, adapter=p.get("adapter"))
        state = trace.state(depth)
        features = trace.features(depth)[0]
        logits = features @ p["head_w"] + p["head_b"]
        tokens, missing_pixels = model.probabilities(logits)
        image = pixels.copy(); image[model.MISSING] = missing_pixels
        image_u8 = np.rint(image*255).astype(np.uint8)
        readout_sum = sum((2*(tick.state.boundary[0, 4:]-q.LOW)/q.SPAN-1
                           for tick in trace.steps), np.zeros(4))
        events = sum((tick.events[0] for tick in trace.steps), np.zeros(8))
        for key in ("boundary", "active", "age", "escape"):
            compare(native["state"][key], getattr(state, key)[0], name+" state "+key)
        for key, reference in (("encoded", encoded[0]), ("readout_sum", readout_sum),
                               ("features", features), ("logits", logits),
                               ("token_probabilities", tokens), ("image", image), ("event_count", events)):
            compare(native[key], reference, name+" "+key)
        assert np.array_equal(np.array(native["image_u8"], dtype=np.uint8), image_u8), name+" serialized pixels"
        assert np.array_equal(np.asarray(native["image"])[model.VISIBLE], pixels[model.VISIBLE])
        assert native["sampled_token"] == min(9, int(np.searchsorted(np.cumsum(tokens), uniform, side="right")))
        assert native["maximum_mass_error"] <= 1e-9
        assert abs(sum(native["token_probabilities"])-1) <= 1e-13
        identity = native["initial_identity"]
        assert identity["source_digest"] == raw[12:44].hex()
        full_model = np.zeros(166); full_model[:76] = p["body"]
        assert identity["model_digest"] == sha(model_bytes(full_model))
        initial_parameters = np.zeros(2400); initial_parameters[:48] = adapter.ravel()
        assert identity["encoder_digest"] == sha(b"hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters\x00"+words(initial_parameters))
        assert identity["features_digest"] == sha(b"hepta.hcsn.qvi.initial-features.v1"+words(native["encoded"]))
        case = name.split("_depth")[0]
        if depth == 0:
            assert identity["state_digest"] == sha(b"hepta.hcsn.qvi.initial-state-words.v1"+words(flat_state(native["state"])))
            initial_by_case[case] = identity
        assert identity == initial_by_case[case]
        records.append({"request": name, "request_sha256": sha(raw), "native_output_sha256": sha(native_path.read_bytes()),
                        "exit_depth": depth, "executed_ticks": depth, "charged_units": 3+depth,
                        "all_image_u8_equal": True, "input_f64_words_equal": True})
    return {"schema": "hepta.hcsn.qvi.output-native-parity.v1", "status": "pass", "arm": arm,
            "checkpoint_sha256": checkpoint_sha, "model_sha256": sha(blob), "model_f64_words_equal": True,
            "numbers_compared": scalar_count, "maximum_absolute_error": maximum_error,
            "maximum_scaled_error": maximum_scaled_error, "tolerance": TOLERANCE, "records": records,
            "scientific_effect_claim": None, "qualification_inputs": "synthetic observed-only; no targets",
            "source_sha256": {name: sha(Path(__file__).with_name(name).read_bytes()) for name in
                ("verify_native_output_model.py", "verify_native_identity.py", "qvi_batch.py",
                 "joint_model.py", "infer_qvi_policy.py")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--arm", choices=("fixed", "conditioned"), required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify(args.checkpoint, args.arm, args.export_dir)
    except Exception as error:
        args.receipt.write_text(json.dumps({"status": "fail", "error": repr(error), "tolerance": TOLERANCE}, indent=2)+"\n")
        raise
    args.receipt.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("status", "numbers_compared", "maximum_scaled_error")}))
