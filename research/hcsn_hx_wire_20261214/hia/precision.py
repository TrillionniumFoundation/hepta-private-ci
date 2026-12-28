"""Diagnostic sensitivity to fractional bits on the same development panels.

The fixed Q24 test checkpoint replay is independent of this exploratory sweep.
Only the Q24 ABI is submitted as HIA Core. Other bit depths are NumPy experiments.
"""
import argparse
from functools import partial
import json
from pathlib import Path

import numpy as np

import experiment
import flow
from .check_network import evaluate, integer_pair


def sweep(checkpoints, audio):
    out = []
    for dataset in ("audio", "digits"):
        x, y, _ = experiment.load_data(dataset, audio)[1]
        for kind in ("hx", "excitable"):
            for seed in experiment.SEEDS:
                stem = f"{dataset}_{seed}_{kind}"
                with np.load(checkpoints / f"{stem}.npz", allow_pickle=False) as f:
                    model = dict(f)
                a, ga, _ = evaluate(kind, model, x, y, flow.exact)
                for bits in (4, 8, 12, 16, 20, 24):
                    kernel = partial(integer_pair, scale=1 << bits)
                    b, gb, _ = evaluate(kind, model, x, y, kernel)
                    out.append(dict(checkpoint=stem, fractional_bits=bits, n=len(y),
                                    shifted_labels=int((a.argmax(1) != b.argmax(1)).sum()),
                                    max_logit_error=float(np.max(abs(a - b))),
                                    relative_gradient_error=float(np.linalg.norm(gb - ga)
                                                                  / np.linalg.norm(ga))))
    summary = []
    for bits in sorted({r["fractional_bits"] for r in out}):
        rows = [r for r in out if r["fractional_bits"] == bits]
        summary.append(dict(bits=bits, n=sum(r["n"] for r in rows),
                            shifted_labels=sum(r["shifted_labels"] for r in rows),
                            worst_logit_error=max(r["max_logit_error"] for r in rows),
                            worst_relative_gradient_error=max(r["relative_gradient_error"]
                                                              for r in rows)))
    return dict(split="development", method="numpy_integer_emulation",
                summary=summary, individual=out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoints", type=Path, default=Path("../ckpts"))
    p.add_argument("--audio", default="../audio")
    args = p.parse_args()
    print(json.dumps(sweep(args.checkpoints, args.audio), indent=2, allow_nan=False))
