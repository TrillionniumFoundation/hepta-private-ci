"""Distinguish numerical zero crossings from resolved excursions."""

import json
from pathlib import Path
import torch
import numpy as np
from restart_phase import OFFSETS, NAMES, test
from restart_phase_box import run as critical
import restart_wire as w


@torch.no_grad()
def drift(reset):
    g = critical()["values"]["critical"][0]
    q = torch.tensor([0.24, g + 0.001, 1.45], dtype=torch.double)
    s = torch.zeros_like(q)
    y = torch.zeros_like(q)
    origin = w.boundary(torch.zeros_like(q))
    ref = w.channels(origin)
    largest = torch.zeros_like(q)
    for _ in range(55000):
        out = w.boundary(y)
        c, p = w.channels(out)
        if reset:
            c = c - ref[0]
            p = p - ref[1]
        s = 0.875 * s + 0.125 * c
        y = q * p - 0.25 * s
        largest = torch.maximum(largest, abs(w.normalize(out)))
    return largest.tolist()


if __name__ == "__main__":
    torch.set_num_threads(1)
    g = critical()["values"]["critical"][0]
    print("drift")
    off, on = drift(False), drift(True)
    print(off, on)
    d = test(g, 180000, 12000, threshold=1e-6)
    prior = json.loads(Path("restart_phase.json").read_text())
    counts = []
    for t, u in zip(d["entries"], prior["entries"], strict=True):
        assert abs(t["amplitude"] - u["amplitude"]) < 1e-8
        counts.append(t["crossings"])
    control = {k: v["crossings"] for k, v in d["controls"].items()}
    print(counts, control)
    Path("restart_drift.json").write_text(
        json.dumps(
            dict(unadjusted=off, adjusted=on, controls=control, threshold=1e-6, entries=counts),
            allow_nan=False,
            indent=2,
        )
        + "\n"
    )
