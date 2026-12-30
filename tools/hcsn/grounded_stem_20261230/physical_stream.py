"""Rebuild physical signed child and run the previous unrefreshed full backbone."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from . import scale_replay as r
from . import causal_pairs
from .scale_cold import load_manifest
from .scale_signed import signed_child
from .scale_visit import SCALES
from .scale_visit_dense import dense_history

HERE = Path(__file__).resolve().parent


def streams():
    # Three unchanged matched streams, plus independent lifecycle examples.
    a = causal_pairs.prolonged()[:, :80].copy()
    x = np.concatenate([a, a[1:2], a[1:2]])
    x[3, [0, 24, 66, 76], 0] = 0.25
    x[3, [20, 50], 0] = -0.25
    x[4, [0, 18], 0] = 0.25
    x[4, [24, 60], 0] = -0.25
    return x


def controls():
    # Zero-based clock positions. Scope replacement is an external operation.
    return {(3, 40): "reset", (3, 65): "revoke", (3, 70): "reset", (3, 75): "new_scope",
            (4, 12): "skip", (4, 23): "reset", (4, 58): "reset"}


def load_child(folder, scale, report):
    p = r.program_for(scale)
    parent, _ = load_manifest(folder / scale, report, p)
    w = signed_child(parent, p.config)
    h = hashlib.sha256()
    for spec in p.specs:
        h.update(w[spec.name])
    old = json.loads((HERE / "scale_signed_results.json").read_bytes())
    r.require(h.hexdigest() == old["scales"][scale]["child_sha256"], "wrong signed child")
    return p, w, h.hexdigest()


def evaluate(folder, scale, report):
    program, w, parent_id = load_child(folder, scale, report)
    x = streams()[:3]
    h = dense_history(w, program.config, x)
    scores = h @ w["heads.ACT.weight"][0] + w["heads.ACT.bias"][0]
    return dict(parent_id=parent_id, input_sha256=r.digest(x),
                full_65_80=causal_pairs.score(x, scores, 65),
                full_scores=scores.tolist())


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("weights", type=Path)
    p.add_argument("report", type=Path)
    p.add_argument("--export", type=Path)
    args = p.parse_args()
    report = json.loads(args.report.read_bytes())
    r.require(report["source_pins"] == r.source_gate(r.HCSN), "parent source")
    return args, report


if __name__ == "__main__":
    args, report = arguments()
    print(json.dumps(dict(source_sha256=r.digest(Path(__file__).read_bytes()), scales={
        scale: evaluate(args.weights, scale, report["scales"][scale]) for scale in SCALES}),
        allow_nan=False, indent=2))
