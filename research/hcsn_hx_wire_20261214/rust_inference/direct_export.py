"""Export deterministic, no-backpropagation HX classifiers to the unchanged HX16 ABI."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from export import HERE, binary, fixture_inputs, flow

SOURCE = HERE.parent / "active_edit.json"
SHA = "2240cbd3fc442e5d7c413bf4edb384bb54e33f8a0cbbd372ba295eb88ccec4fb"
TASKS = {"digits": (8, 8), "audio": (6, 16)}


def load(name):
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("unexpected active design source")
    data = json.loads(raw)[name]
    params = {k: np.asarray(v, dtype=np.float64) for k, v in data["weights"].items()}
    d = TASKS[name][1]
    expected = dict(win=(d, 16), b=(16,), w=(16, 16), out=(32, 10), bias=(10,))
    if {k: v.shape for k, v in params.items()} != expected:
        raise ValueError("unexpected direct weight layout")
    model = b"HX16MOD1" + struct.pack("<I", d) + b"".join(binary(params[k]) for k in expected)
    return params, model, data


def export(dest):
    dest.mkdir(exist_ok=True, parents=True)
    if any(dest.iterdir()):
        raise ValueError("choose an empty directory separate from the original BP fixtures")
    table = np.column_stack((flow._CALL.c.T, flow._PANIC.c.T))
    raw = b"HX16TAB1" + binary([flow.C0, flow.P0]) + binary(table)
    digest = hashlib.sha256(raw).hexdigest()
    if digest != json.loads((HERE / "results.json").read_bytes())["fixtures"]["table_sha256"]:
        raise ValueError("original Rust HX Hermite table changed")
    (dest / "table.bin").write_bytes(raw)
    meta = dict(table_sha256=digest, active_edit_sha256=SHA)
    for name, (steps, width) in TASKS.items():
        p, model, _ = load(name)
        (dest / f"{name}.bin").write_bytes(model)
        x = fixture_inputs(steps, width)
        z, _, _, info = flow.run("hx", p, x)
        exact = flow.run("hx", p, x, kernel=flow.exact)[0]
        meta[name] = dict(model_sha256=hashlib.sha256(model).hexdigest(),
                          steps=steps, width=width, items=len(x),
                          numpy_table_vs_exact=float(np.max(np.abs(z-exact))))
        for i, (sample, wire, logits) in enumerate(zip(x, info["wire"], z, strict=True)):
            (dest / f"{name}{i}.x").write_bytes(binary(sample))
            (dest / f"{name}{i}.y").write_bytes(binary(wire) + binary(logits))
    (dest / "fixtures.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    export(parser.parse_args().directory)
