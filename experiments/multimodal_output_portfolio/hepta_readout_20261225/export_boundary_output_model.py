"""Exact HCSNO002 export of a retained all-boundary direct-model transfer.

No training, target access, selection or numerical parameter conversion occurs.
The original direct artifact must be supplied to verify the stored provenance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

import readout_model as model
import infer_qvi_policy as inference
from export_qvi_output_model import f64_words, probe_request, synthetic_observations

LAYOUT = (("observed_fit_mean", (64,)), ("encoder_w", (64, 5)), ("encoder_b", (5,)),
          ("body", (76,)), ("adapter", (8, 6)), ("head_w", (8, 42)), ("head_b", (42,)))
MODEL_BYTES = 7208
OUTPUT_PROFILE = "hepta.hcsn.qvi.output.v2.HCSNO002.f64le.observed-checkerboard-64.encoder-5.reset-deposit.all-boundary-last8.dual-10-32"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_transfer(checkpoint, source_checkpoint):
    with np.load(checkpoint, allow_pickle=False) as data:
        if set(data.files) != set(model.SHAPES) | {
                "observed_fit_mean", "readout_profile", "source_checkpoint_sha256"}:
            raise ValueError("unexpected transferred checkpoint fields")
        if str(data["readout_profile"].item()) != model.PROFILE_ID:
            raise ValueError("mapped checkpoint has another readout profile")
        source_sha = str(data["source_checkpoint_sha256"].item())
        if source_sha != sha(Path(source_checkpoint).read_bytes()):
            raise ValueError("original direct checkpoint identity mismatch")
        parameters = {name: data[name].copy() for name in model.SHAPES}
        mean = data["observed_fit_mean"].copy()
    model.validate_parameters(parameters, model.SHAPES, bound=16.)
    direct, direct_mean = inference.load_model(source_checkpoint, "direct")
    expected = model.transfer_direct(direct, parameters["body"])
    if f64_words(mean) != f64_words(direct_mean):
        raise ValueError("mapped normalizer differs from the original direct model")
    for name in model.SHAPES:
        if f64_words(parameters[name]) != f64_words(expected[name]):
            raise ValueError("mapped parameter differs from frozen transfer: " + name)
    return parameters, mean, direct, source_sha


def export(checkpoint, source_checkpoint):
    parameters, mean, _, source_sha = load_transfer(checkpoint, source_checkpoint)
    arrays = dict(parameters, observed_fit_mean=mean)
    checkpoint_sha = sha(Path(checkpoint).read_bytes())
    blob = (b"HCSNO002" + struct.pack(">II", 2, 1)
            + bytes.fromhex(checkpoint_sha) + bytes.fromhex(source_sha))
    fields = []
    for name, shape in LAYOUT:
        if arrays[name].shape != shape:
            raise ValueError("invalid array shape: " + name)
        raw = f64_words(arrays[name])
        fields.append({"name": name, "shape": shape, "offset": len(blob),
                       "bytes": len(raw), "f64le_sha256": sha(raw)})
        blob += raw
    if len(blob) != MODEL_BYTES:
        raise AssertionError("incorrect HCSNO002 length")
    for field in fields:
        offset = field["offset"]
        if blob[offset:offset+field["bytes"]] != f64_words(arrays[field["name"]]):
            raise AssertionError("changed checkpoint F64 word")
    manifest = {
        "schema": "hepta.hcsn.qvi.boundary-output-export.v2",
        "profile": OUTPUT_PROFILE, "readout_profile": model.PROFILE_ID,
        "checkpoint_sha256": checkpoint_sha, "source_checkpoint_sha256": source_sha,
        "model_sha256": sha(blob), "model_bytes": len(blob), "header_bytes": 80,
        "f64_words": 891, "f64_word_roundtrip": True, "fields": fields,
        "registered_exits": list(model.legacy.DEPTHS), "initial_law": "ResetDeposit",
        "readout": "all eight current normalized boundaries, including depth zero",
        "legacy_type_alias": False, "legacy_HCSNC001_compatible": False,
        "tariff": {"unit": "abstract_encoder_tick_head", "price": .0005,
                   "static_work": "3 + exit_depth",
                   "comparison": "compare direct transfer at equal external cost; no measured speed claim"},
        "authority": "deny_all", "trained_effect_claim": None,
    }
    return blob, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--source-checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    blob, manifest = export(args.checkpoint, args.source_checkpoint)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"model.hcsno").write_bytes(blob)
    (args.output/"requests").mkdir()
    requests = []
    for index, pixels in enumerate(synthetic_observations()):
        for depth in model.legacy.DEPTHS:
            name = f"case{index:02d}_depth{depth:02d}.hcsni"
            raw = probe_request(pixels, depth, .37)
            (args.output/"requests"/name).write_bytes(raw)
            requests.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    manifest["synthetic_requests"] = requests
    manifest["qualification_inputs"] = "four synthetic observed-only images; no dataset rows or targets"
    manifest["source_sha256"] = {name: sha(Path(__file__).with_name(name).read_bytes())
                                for name in ("export_boundary_output_model.py", "readout_model.py")}
    manifest["source_sha256"].update({name: sha((model.BASE/name).read_bytes()) for name in
                                    ("export_qvi_output_model.py", "infer_qvi_policy.py",
                                     "joint_model.py", "qvi_batch.py")})
    (args.output/"EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({"model_sha256": manifest["model_sha256"], "requests": len(requests)}))


if __name__ == "__main__":
    main()
