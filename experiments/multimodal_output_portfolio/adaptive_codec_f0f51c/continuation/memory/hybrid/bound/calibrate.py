"""One maximum per validation actor, no access to either assessment panel."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from material_ieo import catalog, read

HERE = Path(__file__).resolve().parent
FILE = HERE / "radius_v1.json"


def rms(x):
    return np.sqrt(np.square(x).reshape(len(x), -1).mean(1))


def baseline(prefix):
    if prefix.dtype != np.uint8 or prefix.shape[1:] != (4, 32, 32, 3):
        raise ValueError("wrong time or shape")
    return 1 + rms(prefix - prefix[:, -1:].astype(float))


def realized(x):
    anchor = x[:, 11].astype(float)
    return rms(x[:, 20] - anchor), rms(x[:, 16:20] - anchor[:, None])


def fit(raw, meta):
    frames = raw["frames"]
    scale = baseline(frames[:, 8:12])
    d0, dv = realized(frames)
    score = np.maximum(d0, dv) / scale
    obs = np.array([score[raw["actor"] == a].max() for a in np.unique(raw["actor"])])
    rank = math.ceil(9 * (len(obs) + 1) / 10)
    if rank != len(obs) or rank != 15 or len(score) != 146:
        raise ValueError("validation cohort")
    return {
        "n": len(obs),
        "entries": len(score),
        "order": rank,
        "factor": float(np.sort(obs)[rank - 1]),
        "roster": meta["panel_sha256"],
        "sources": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (Path(__file__), HERE / "PLAN_ZH.md", HERE / "cap.py")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("repo", "root"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    d = fit(*read(args.root, catalog(args.repo), "validation"))
    print(d["order"], d["factor"])
    with FILE.open("x") as f:
        print(json.dumps(d, sort_keys=True, indent=2), file=f)
