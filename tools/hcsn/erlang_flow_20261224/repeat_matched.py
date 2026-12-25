"""One additional alternating CPU run. Always include all validation times."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch
from data import tensors
from spatial import local_channels
from matched import measure


def run(path):
    torch.set_num_threads(1)
    if (
        hashlib.sha256(path.read_bytes()).hexdigest()
        != "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"
    ):
        raise ValueError("MNIST archive mismatch")
    with np.load(path, allow_pickle=False) as data:
        raw = torch.from_numpy(np.concatenate((data["x_train"], data["x_test"])))
        y = np.concatenate((data["y_train"], data["y_test"])).astype(np.int64)
    order = np.random.default_rng(8283).permutation(60000)
    x = torch.cat([local_channels(v) for v in raw.split(2000)])
    parts = tensors(
        x.numpy(), y, [order[:55000], order[55000:], np.arange(60000, 70000)]
    )
    refs = json.loads(Path(__file__).with_name("matched_cpu.json").read_text())["rows"]
    arms = [("dense", "bp"), ("dual", "write"), ("attention", "bp"), ("dual", "bp")]
    for mode, method in arms:
        measure([(x[:500], y[:500]) for x, y in parts], mode, method, 87, 1)
    out = []
    for mode, method in arms:
        r, _ = measure(parts, mode, method, 703, 8)
        ref = next(
            v
            for v in refs
            if v["seed"] == 703 and v["mode"] == mode and v["method"] == method
        )
        assert r["accuracy"] == ref["accuracy"] and r["epoch"] == ref["epoch"]
        assert [v[:2] for v in r["curve"]] == [v[:2] for v in ref["curve"]]
        out.append(r)
        print(mode, method, r["seconds"], file=sys.stderr, flush=True)
    return out


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
