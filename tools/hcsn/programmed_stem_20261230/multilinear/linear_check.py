"""Supplementary raw-waveform affine controls. Does not modify the prior comparison."""
import argparse
import json
from pathlib import Path

import numpy as np

from experiment import HERE, load, readback, real, reference, human_precision
from polynomial import S, check, sha


def design(x):
    return x.astype(float)/S


def fit(x, y):
    # An exact dual fit on the 80 source waveforms. Coefficients are round-tripped
    # through their saved representation before evaluating the other splits.
    gram = x @ x.T
    rank = int(np.linalg.matrix_rank(gram))
    check(rank == len(x), "expected independent waveforms")
    dual = np.linalg.solve(gram, y)
    check(np.max(abs(gram @ dual-y)) < 1e-12, "dual interpolation")
    return {"dual_coefficients": [[float(f"{v:.12g}") for v in r] for r in dual],
            "fit_rank": rank, "fit_means": [float(f"{v:.12g}") for v in y.mean(axis=0)]}


def run(root, dest, new):
    if new:
        dest.mkdir()
    program = json.loads((HERE/"PROGRAM.json").read_text())
    x, _ = load(root, "fit")
    train = design(x)
    target = real(*reference(x, program))
    weights = readback(dest, "DUAL.json", fit(train, target), new)
    dual = np.array(weights["dual_coefficients"])
    mean = np.array(weights["fit_means"])
    odd = np.array([name == "third" for name in program["outputs"]])
    report = {}
    for split in ("fit", "validation", "test"):
        p, _ = load(root, split)
        y = real(*reference(p, program))
        pred = (design(p) @ train.T) @ dual
        data = {}
        for key, guess in {"zero": np.zeros_like(y), "fit_mean": mean,
                           "all_coordinates": pred, "sign_augmented": np.where(odd, pred, mean)}.items():
            errors = guess-y
            data[key] = {name: {"mae": float(np.mean(abs(e))), "rmse": float(np.sqrt(np.mean(e**2)))}
                         for name, e in zip(program["outputs"], errors.T)}
        report[split] = data
    sources = {k:sha((HERE/k).read_bytes()) for k in ("linear_check.py", "PROGRAM.json", "experiment.py")}
    sources["DUAL.json"] = sha((dest/"DUAL.json").read_bytes())
    summary = {"sources": sources, "results": human_precision(report)}
    readback(dest, "LINEAR_RESULTS.json", summary, new)
    print("Verified waveform-level controls, including the no-intercept interpolating model.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--new-dir", type=Path)
    args = parser.parse_args()
    run(args.data, args.new_dir or HERE, args.new_dir is not None)
