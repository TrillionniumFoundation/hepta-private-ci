"""Compile positive lower bounds and enumerate all binary histories up to 16.
Run as a package module with arguments WEIGHTS LOCAL_REPORT.json.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from . import scale_replay as r
from .scale_cold import load_manifest
from .scale_visit import SCALES, Visit


def compile_one(folder, scale, report):
    prog = r.program_for(scale)
    w, _ = load_manifest(folder / scale, report, prog)
    binary = np.zeros((2, 32), dtype=np.float32)
    binary[:, 1] = 1
    binary[1, 0] = 1
    features = binary @ w["input_projection.weight"].T + w["input_projection.bias"]
    normalized = features / np.sqrt(np.mean(features**2, axis=1, keepdims=True)
                                    + prog.config.rms_eps)

    def pre(name):
        site = "blocks.0." + name
        return normalized @ w[site + ".weight"].T + w[site + ".bias"]

    lam = 0.5 + r.rates(pre("drive"))[2].astype(np.float64)
    dt = 0.05 + 0.95 * r.sigmoid(pre("time").astype(np.float64))
    alpha = np.exp(-lam * dt)
    beta = -np.expm1(-lam * dt) * (0.5 / lam)
    zero = 0.5
    jumps = []
    for t in range(16):
        jump = (alpha[1] - alpha[0]) * zero + beta[1] - beta[0]
        jumps.append(jump * alpha[0] ** (15 - t))
        zero = alpha[0] * zero + beta[0]
    bounds = np.stack((np.min(jumps, axis=0), np.min(-np.asarray(jumps), axis=0)))
    sign_index, index = np.unravel_index(np.argmax(bounds), bounds.shape)
    lower = float(bounds[sign_index, index])
    r.require(0.001 < lower <= 1, "no robust positive separation")
    cfg = dict(parent_sha256=report["ordered_f32_sha256"], layer=0, index=int(index),
               alpha=alpha[:, index].tolist(), beta=beta[:, index].tolist(),
               polarity=(1, -1)[sign_index], threshold=lower / 2, lower=lower)
    # Evaluate the scalar recurrence for every word, indexed by the binary word.
    a = np.array([0.5])
    correct = total = single = absent = 0
    for t in range(1, 17):
        a = (a[:, None] * np.asarray(cfg["alpha"]) + np.asarray(cfg["beta"])).ravel()
        predictions = cfg["polarity"] * (a - a[0]) > cfg["threshold"]
        r.require(not predictions[0] and predictions[1:].all(), "prefix failed")
        correct += len(a)
        total += 2**t
        single += t
        absent += 1
    # Cross-check actual browser adapter on every position and the all-zero stream.
    for pos in range(-1, 16):
        runtime = Visit(scale, config=cfg)
        for t in range(16):
            r.require(runtime.step(int(t == pos)) == int(0 <= pos <= t), "adapter")
    bank = Visit(scale, config=cfg)
    known = set()
    for address in (0, 31, 0, 5, 7, 7, 31, 8, 8, 7, 7, 5, 1, 2, 1, 3):
        bank.tick(address)
        known.add(address)
        r.require(all(bank.seen(i) == (i in known) for i in range(32)), "bank")
    cfg.update(correct=correct, total=total, single=single, absent=absent,
               repeated=total - single - absent)
    return cfg


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    r.require(report["source_pins"] == r.source_gate(r.HCSN), "version mismatch")
    scales = {s: compile_one(args.weights, s, report["scales"][s]) for s in SCALES}
    print(json.dumps(dict(scales=scales, compiler_sha256=r.digest(Path(__file__).read_bytes())),
                     indent=2, allow_nan=False))
