"""Require exact replay on the initial holdout before reporting intensity retrieval."""

import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import torch
import numpy as np

from av import run, split_views


def load(path, info):
    with np.load(path, allow_pickle=False) as raw:
        data = dict(raw)
    reference = json.loads(info.read_text())["digests"]
    if {k: sha256(v.tobytes()).hexdigest() for k, v in data.items()} != reference:
        raise ValueError("input digest changed")
    return data


def experiment(cache, seed):
    torch.set_num_threads(1)
    root = Path(__file__).parent
    data = load(cache / "panel.npz", root / "av_input.json")
    new = load(cache / "intensity.npz", root / "ieo_input.json")
    parts = split_views(data, ["motion"])
    assert not set(new["actor"]) & set(data["actor"][data["group"] < 2])
    assert np.array_equal(new["actor"], np.unique(new["actor"]).repeat(15))

    def transform(key):
        train = data[key][data["group"] == 0]
        mu = train.mean(0)
        sd = ((train - mu) ** 2).mean((0, 1)) ** 0.5
        assert sd.min() > 1.0e-5
        return torch.from_numpy((new[key] - mu) / sd).double()

    third = transform("motion"), transform("audio")
    with (root / "av.csv").open() as ref:
        for row in csv.DictReader(ref):
            if row["views"] != "motion" or int(row["seed"]) != seed:
                continue
            current = run(parts, row["mode"], row["method"], seed, intensity=third)
            for k, value in current.items():
                if not k.startswith("ieo_") and k not in ("mode", "method", "seconds"):
                    if not math.isclose(
                        value, float(row[k]), rel_tol=0.0, abs_tol=1.0e-11
                    ):
                        raise ArithmeticError((k, value, row[k]))
            yield {
                k: v
                for k, v in current.items()
                if k.startswith("ieo_") or k in ("mode", "method", "seed", "epoch")
            }


if __name__ == "__main__":
    writer = None
    for record in experiment(Path(sys.argv[1]), int(sys.argv[2])):
        if writer is None:
            writer = csv.DictWriter(sys.stdout, list(record), lineterminator="\n")
            writer.writeheader()
        writer.writerow(record)
