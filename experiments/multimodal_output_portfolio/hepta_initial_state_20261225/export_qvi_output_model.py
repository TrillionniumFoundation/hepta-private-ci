"""Export exact checkpoint F64 words; no training, targets or policy selection."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

import infer_qvi_policy as inference
import joint_model as model

LAYOUT = (("observed_fit_mean", (64,)), ("encoder_w", (64, 5)), ("encoder_b", (5,)),
          ("body", (76,)), ("adapter", (8, 6)), ("head_w", (8, 42)), ("head_b", (42,)))
MODEL_BYTES = 7176


def sha(data):
    return hashlib.sha256(data).hexdigest()


def f64_words(array):
    value = np.asarray(array)
    if value.dtype.kind != "f" or value.dtype.itemsize != 8 or not np.isfinite(value).all():
        raise ValueError("export requires existing finite F64 words, without precision conversion")
    return np.asarray(value, dtype="<f8", order="C").tobytes(order="C")


def export(checkpoint, arm):
    if arm not in ("fixed", "conditioned"):
        raise ValueError("HCSNO001 contains real QVI dynamics only")
    parameters, mean = inference.load_model(checkpoint, arm)
    arrays = dict(parameters, observed_fit_mean=mean)
    if arm == "fixed":
        arrays["adapter"] = np.zeros((8, 6), dtype=np.float64)
    checkpoint_digest = bytes.fromhex(sha(Path(checkpoint).read_bytes()))
    blob = b"HCSNO001" + struct.pack(">II", 1, int(arm == "conditioned")) + checkpoint_digest
    fields = []
    for name, shape in LAYOUT:
        if arrays[name].shape != shape:
            raise ValueError(f"wrong shape for {name}")
        raw = f64_words(arrays[name])
        fields.append({"name": name, "shape": shape, "offset": len(blob), "bytes": len(raw),
                       "f64le_sha256": sha(raw)})
        blob += raw
    if len(blob) != MODEL_BYTES:
        raise AssertionError("incorrect native envelope length")
    for field in fields:
        start = field["offset"]
        decoded = np.frombuffer(blob[start:start+field["bytes"]], dtype="<f8").reshape(field["shape"])
        if f64_words(decoded) != f64_words(arrays[field["name"]]):
            raise AssertionError("F64 word roundtrip changed checkpoint")
    manifest = {"schema": "hepta.hcsn.qvi.output-export.v1", "arm": arm,
                "checkpoint_sha256": checkpoint_digest.hex(), "model_sha256": sha(blob),
                "model_bytes": len(blob), "f64_word_roundtrip": True, "fields": fields,
                "registered_exits": list(model.DEPTHS), "initial_law": "ResetDeposit",
                "tariff": {"unit": "abstract_encoder_tick_head", "price": .0005,
                           "static_work": "3 + exit_depth"},
                "authority": "deny_all", "trained_effect_claim": None}
    return blob, manifest


def probe_request(pixels, depth, unit_uniform):
    pixels = np.asarray(pixels)
    if (pixels.shape != (64,) or not np.isfinite(pixels).all() or np.any(pixels < 0)
            or np.any(pixels > 1) or np.any(pixels[model.MISSING] != 0)
            or depth not in model.DEPTHS or not np.isfinite(unit_uniform) or not 0 <= unit_uniform < 1):
        raise ValueError("invalid target-free probe request")
    raw = f64_words(pixels)
    source = hashlib.sha256(b"hepta.synthetic.observed-image.v1" + raw).digest()
    return b"HCSNI001" + struct.pack(">I", depth) + source + raw + struct.pack("<d", unit_uniform)


def synthetic_observations():
    rows = np.zeros((4, 64), dtype=np.float64)
    rows[1, model.VISIBLE] = (np.arange(64)[model.VISIBLE] % 17) / 16.
    rows[2, model.VISIBLE] = 1.
    rows[3, model.VISIBLE] = np.linspace(0, 1, 32)
    rows[3, 0], rows[3, 2] = .5 / 255., 1.5 / 255.
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--arm", choices=("fixed", "conditioned"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    blob, manifest = export(args.checkpoint, args.arm)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"model.hcsno").write_bytes(blob)
    (args.output/"requests").mkdir()
    requests = []
    for index, pixels in enumerate(synthetic_observations()):
        for depth in model.DEPTHS:
            name = f"case{index:02d}_depth{depth:02d}.hcsni"
            raw = probe_request(pixels, depth, .37)
            (args.output/"requests"/name).write_bytes(raw)
            requests.append({"name": name, "bytes": len(raw), "sha256": sha(raw)})
    manifest["synthetic_requests"] = requests
    manifest["qualification_inputs"] = "synthetic observed-only images, no dataset rows or targets"
    (args.output/"EXPORT_MANIFEST.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({"model_sha256": manifest["model_sha256"], "requests": len(requests)}))


if __name__ == "__main__":
    main()
