"""Export the two selected seed-13 HX models plus synthetic parity cases."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow

WEIGHTS = {
    "digits": "f248eb0e1671b19d08620feb34de0bc2e5260e8317a50daea12b7e8317486ad7",
    "audio": "1737263789655a83573d90bc2d3dd4825ec8dca895e081f6f43a4e93fd73b53d",
}


def binary(x):
    if not np.isfinite(x).all():
        raise ValueError("finite FP64 inputs required")
    return np.asarray(x, dtype="<f8").tobytes(order="C")


def fixture_inputs(steps, width):
    t, j = np.indices((steps, width))
    return np.stack([np.zeros_like(t), np.sin(t * 0.73 + j * 1.1),
                     np.where(((t // 2 + j) % 2) == 0, -4., 4.)])


def export(checkpoints, dest):
    dest.mkdir(exist_ok=True, parents=True)
    metadata = {}
    if (flow.D, flow.DT, flow.RATE, flow.RHO, flow.SCALE, flow.DRIVE) != (
            .32, .38, .4, .65, .25, .45):
        raise ValueError("HX dynamics changed, review Rust constants")
    for spline in (flow._CALL, flow._PANIC):
        np.testing.assert_array_equal(spline.x, np.arange(5121) / 1024)
    table = np.column_stack((flow._CALL.c.T, flow._PANIC.c.T))
    raw = b"HX16TAB1" + binary([flow.C0, flow.P0]) + binary(table)
    (dest / "table.bin").write_bytes(raw)
    metadata["table_sha256"] = hashlib.sha256(raw).hexdigest()
    for name, digest in WEIGHTS.items():
        src = checkpoints / f"{name}_13_hx.npz"
        if hashlib.sha256(src.read_bytes()).hexdigest() != digest:
            raise ValueError(f"wrong seed-13 checkpoint {src}")
        with np.load(src, allow_pickle=False) as archive:
            p = dict(archive)
        t, d = (8, 8) if name == "digits" else (6, 16)
        expected = dict(win=(d, 16), b=(16,), w=(16, 16), out=(32, 10), bias=(10,))
        if {k: a.shape for k, a in p.items()} != expected:
            raise ValueError("unexpected parameter shapes")
        model = b"HX16MOD1" + struct.pack("<I", d) + b"".join(binary(p[k]) for k in expected)
        (dest / f"{name}.bin").write_bytes(model)
        inputs = fixture_inputs(t, d)
        z, _, _, info = flow.run("hx", p, inputs)
        exact = flow.run("hx", p, inputs, kernel=flow.exact)[0]
        metadata[name] = dict(npz_sha256=digest, model_sha256=hashlib.sha256(model).hexdigest(),
                              steps=t, width=d, items=len(z),
                              numpy_table_vs_exact=float(np.max(abs(z - exact))))
        for i, (x, trajectory, logits) in enumerate(zip(inputs, info["wire"], z)):
            (dest / f"{name}{i}.x").write_bytes(binary(x))
            (dest / f"{name}{i}.y").write_bytes(binary(trajectory) + binary(logits))
    (dest / "fixtures.json").write_text(json.dumps(metadata, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--checkpoints", type=Path, default=HERE.parent / "checkpoints")
    args = parser.parse_args()
    export(args.checkpoints, args.directory)
