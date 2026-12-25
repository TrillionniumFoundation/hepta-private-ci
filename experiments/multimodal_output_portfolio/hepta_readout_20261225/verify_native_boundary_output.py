"""Independent HCSNO002 byte, QVI-prefix and depth-zero transfer checks.

Reads retained checkpoints and already executed native JSON. It does not run a
native subprocess, select an exit, train a model or read any dataset target.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

import readout_model as model
import infer_qvi_policy as inference
from verify_native_identity import flat_state, model_bytes, words

TOLERANCE = 2e-11
OUTPUT_PROFILE = "hepta.hcsn.qvi.output.v2.HCSNO002.f64le.observed-checkerboard-64.encoder-5.reset-deposit.all-boundary-last8.dual-10-32"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def raw_words(array):
    value = np.asarray(array)
    assert value.dtype == np.float64 and np.isfinite(value).all()
    return np.asarray(value, dtype="<f8", order="C").tobytes()


def verify(checkpoint, source_checkpoint, directory):
    with np.load(checkpoint, allow_pickle=False) as data:
        assert set(data.files) == set(model.SHAPES) | {
            "observed_fit_mean", "readout_profile", "source_checkpoint_sha256"}
        assert str(data["readout_profile"].item()) == model.PROFILE_ID
        source_sha = str(data["source_checkpoint_sha256"].item())
        p = {name: data[name].copy() for name in model.SHAPES}
        mean = data["observed_fit_mean"].copy()
    model.validate_parameters(p, model.SHAPES, bound=16.)
    direct, direct_mean = inference.load_model(source_checkpoint, "direct")
    assert source_sha == sha(source_checkpoint.read_bytes())
    assert mean.shape == (64,) and raw_words(mean) == raw_words(direct_mean)
    expected = model.transfer_direct(direct, p["body"])
    assert all(raw_words(p[k]) == raw_words(expected[k]) for k in p)
    checkpoint_sha = sha(checkpoint.read_bytes())
    blob = (directory/"model.hcsno").read_bytes()
    header = (b"HCSNO002" + struct.pack(">II", 2, 1)
              + bytes.fromhex(checkpoint_sha) + bytes.fromhex(source_sha))
    arrays = (mean, p["encoder_w"], p["encoder_b"], p["body"], p["adapter"], p["head_w"], p["head_b"])
    assert blob == header + b"".join(raw_words(a) for a in arrays)
    assert len(blob) == 7208
    manifest = json.loads((directory/"EXPORT_MANIFEST.json").read_text())
    assert manifest["model_sha256"] == sha(blob) and manifest["model_bytes"] == len(blob)
    assert manifest["checkpoint_sha256"] == checkpoint_sha
    assert manifest["source_checkpoint_sha256"] == source_sha
    assert manifest["profile"] == OUTPUT_PROFILE and manifest["readout_profile"] == model.PROFILE_ID
    assert manifest["legacy_type_alias"] is False and manifest["legacy_HCSNC001_compatible"] is False
    assert len(manifest["synthetic_requests"]) == 16
    assert {r["name"] for r in manifest["synthetic_requests"]} == {
        f"case{i:02d}_depth{depth:02d}.hcsni" for i in range(4) for depth in model.legacy.DEPTHS}
    records, scalar_count, maximum_error, maximum_scaled_error = [], 0, 0., 0.
    initial_by_case, worst_comparison = {}, None

    def compare(actual, expected, name):
        nonlocal scalar_count, maximum_error, maximum_scaled_error, worst_comparison
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name
        error = np.abs(a-b)
        scaled = error/(1+np.abs(b))
        maximum_error = max(maximum_error, float(np.max(error)))
        if float(np.max(scaled)) > maximum_scaled_error:
            maximum_scaled_error, worst_comparison = float(np.max(scaled)), name
        scalar_count += a.size
        assert np.max(scaled) <= TOLERANCE, (name, float(np.max(scaled)), TOLERANCE)

    for request in manifest["synthetic_requests"]:
        name = request["name"]
        raw = (directory/"requests"/name).read_bytes()
        assert sha(raw) == request["sha256"] and len(raw) == 564 and raw[:8] == b"HCSNI001"
        depth = struct.unpack(">I", raw[8:12])[0]
        assert depth in model.legacy.DEPTHS
        pixels = np.frombuffer(raw, dtype="<f8", count=64, offset=44)
        uniform = struct.unpack("<d", raw[556:564])[0]
        native_path = directory/"native_outputs"/(Path(name).stem+".json")
        native = json.loads(native_path.read_bytes())
        assert native["schema"] == "hepta.hcsn.qvi.boundary-output-native-probe.v2"
        assert native["profile"] == OUTPUT_PROFILE and native["readout_profile"] == model.PROFILE_ID
        assert native["authority"] == "deny_all" and native["model_f64_roundtrip"] is True
        assert native["legacy_model_decoder_rejected"] is True
        assert native["model_digest"] == sha(blob) and native["checkpoint_digest"] == checkpoint_sha
        assert native["source_checkpoint_digest"] == source_sha
        assert native["source_digest"] == raw[12:44].hex() and native["request_digest"] == sha(raw)
        assert native["input_digest"] == sha(b"hepta.hcsn.qvi.observed-checkerboard.v1"+raw[44:556])
        assert raw_words(np.asarray(native["observed_pixels"], dtype=np.float64)) == raw[44:556]
        assert native["unit_uniform"] == uniform
        assert (native["exit_depth"], native["executed_ticks"], native["charged_units"], native["controller_calls"]) == (depth, depth, 3+depth, 0)
        assert native["unit_price"] == .0005 and native["tariff_unit"] == "abstract_encoder_tick_head"
        assert native["image_mode"] == "L" and native["image_size"] == [8, 8]
        cache = model.forward(p, pixels[None]-mean, depths=(depth,))
        trace, state = cache["trace"], cache["trace"].state(depth)
        features, logits = cache["features"][0, 0], cache["outputs"][0, 0]
        tokens, missing_pixels = model.legacy.probabilities(logits)
        image = pixels.copy(); image[model.legacy.MISSING] = missing_pixels
        image_u8 = np.rint(image*255).astype(np.uint8)
        events = sum((tick.events[0] for tick in trace.steps), np.zeros(8))
        for key in ("boundary", "active", "age", "escape"):
            compare(native["state"][key], getattr(state, key)[0], name+" state "+key)
        for key, reference in (("encoded", cache["encoded"][0]), ("boundary_features", features),
                               ("logits", logits), ("token_probabilities", tokens),
                               ("image", image), ("event_count", events)):
            compare(native[key], reference, name+" "+key)
        assert np.array_equal(np.asarray(native["image_u8"], dtype=np.uint8), image_u8)
        assert np.array_equal(np.asarray(native["image"])[model.legacy.VISIBLE], pixels[model.legacy.VISIBLE])
        sampled = min(9, int(np.searchsorted(np.cumsum(tokens), uniform, side="right")))
        assert native["sampled_token"] == sampled
        assert native["maximum_mass_error"] <= 1e-9
        compare(native["maximum_mass_error"], max([trace.initial.validate()]
                + [tick.state.validate() for tick in trace.steps]), name+" maximum mass error")
        assert abs(sum(native["token_probabilities"])-1) <= 1e-13
        identity = native["initial_identity"]
        assert identity["source_digest"] == raw[12:44].hex()
        full_model = np.zeros(166); full_model[:76] = p["body"]
        assert identity["model_digest"] == sha(model_bytes(full_model))
        initial_parameters = np.zeros(2400); initial_parameters[:48] = p["adapter"].ravel()
        assert identity["encoder_digest"] == sha(b"hepta.hcsn.qvi.initial-state.v1.f64.5-features.8-cells.2400-affine-parameters\x00"+words(initial_parameters))
        assert identity["features_digest"] == sha(b"hepta.hcsn.qvi.initial-features.v1"+words(native["encoded"]))
        case = name.split("_depth")[0]
        direct_equal = None
        if depth == 0:
            assert identity["state_digest"] == sha(b"hepta.hcsn.qvi.initial-state-words.v1"+words(flat_state(native["state"])))
            initial_by_case[case] = identity
            direct_cache = model.legacy.forward(direct, pixels[None]-mean, "direct")
            direct_logits = direct_cache["outputs"][0, 0]
            direct_tokens, direct_missing = model.legacy.probabilities(direct_logits)
            direct_image = pixels.copy(); direct_image[model.legacy.MISSING] = direct_missing
            for key, reference in (("boundary_features", direct_cache["features"][0, 0]),
                                   ("logits", direct_logits), ("token_probabilities", direct_tokens),
                                   ("image", direct_image)):
                compare(native[key], reference, name+" original direct "+key)
            assert np.array_equal(np.asarray(native["image_u8"], dtype=np.uint8), np.rint(255*direct_image).astype(np.uint8))
            assert native["sampled_token"] == min(9, int(np.searchsorted(np.cumsum(direct_tokens), uniform, side="right")))
            direct_equal = True
        assert identity == initial_by_case[case]
        records.append({"request": name, "request_sha256": sha(raw),
                        "native_output_sha256": sha(native_path.read_bytes()), "exit_depth": depth,
                        "executed_ticks": depth, "charged_units": 3+depth,
                        "image_u8_exact": True, "input_f64_words_exact": True,
                        "original_direct_at_zero_qualified": direct_equal})
    sources = {name: sha(Path(__file__).with_name(name).read_bytes()) for name in
               ("verify_native_boundary_output.py", "readout_model.py")}
    sources.update({name: sha((model.BASE/name).read_bytes()) for name in
                    ("verify_native_identity.py", "qvi_batch.py", "joint_model.py", "infer_qvi_policy.py")})
    return {"schema": "hepta.hcsn.qvi.boundary-output-native-parity.v2", "status": "pass",
            "checkpoint_sha256": checkpoint_sha, "source_checkpoint_sha256": source_sha,
            "model_sha256": sha(blob), "model_f64_words_exact": True,
            "numbers_compared": scalar_count, "maximum_absolute_error": maximum_error,
            "maximum_scaled_error": maximum_scaled_error, "worst_comparison": worst_comparison,
            "tolerance": TOLERANCE, "records": records, "source_sha256": sources,
            "qualification_inputs": "synthetic observed-only; no targets or dataset rows",
            "scope": "finite forward/interface qualification, no derivative or generalization claim",
            "comparison_cost": "no utility comparison; equal-cost real-function containment only",
            "scientific_effect_claim": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--source-checkpoint", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists():
        raise ValueError("preserve the earlier receipt; use a new attempt filename")
    try:
        result = verify(args.checkpoint, args.source_checkpoint, args.export_dir)
    except Exception as error:
        args.receipt.write_text(json.dumps({"status": "fail", "error": repr(error),
                                           "tolerance": TOLERANCE}, indent=2)+"\n")
        raise
    args.receipt.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({key: result[key] for key in ("status", "numbers_compared", "maximum_scaled_error")}))
