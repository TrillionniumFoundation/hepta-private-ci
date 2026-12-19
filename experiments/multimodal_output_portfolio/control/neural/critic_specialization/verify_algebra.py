#!/usr/bin/env python3
"""Verify affine feature folding with actual old weights and an independent R map.

This CPU check uses arbitrary compact vectors, not generated model states.
It does not establish GPU float32 action equivalence.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "v2"))
from checkpoint_numpy import load_checkpoint, state_hash


def main(args):
    folder = Path(args.residual_results)
    report_path = folder / "result.json"
    expected = "fe8c5da8b87159b3039b8548dbce55947c6d9113be51036b8c8b15571cd9d850"
    if hashlib.sha256(report_path.read_bytes()).hexdigest() != expected:
        raise ValueError("frozen weights receipt mismatch")
    report = json.loads(report_path.read_text())
    rng, checks = np.random.default_rng(941001), []
    for run in report["runs"]:
        checkpoint_path = folder / f"controllers_{run['seed']}_{run['mode']}_{run['arm']}.pt"
        checkpoint = load_checkpoint(checkpoint_path)
        if state_hash(checkpoint["terminal"]) != run["frozen_terminal_sha256"]:
            raise ValueError("old terminal tensor hash mismatch")
        for first in (-1, 0, 1, 2, 3):
            old = checkpoint["root" if first < 0 else "terminal"]
            width = 68 if first < 0 else 128
            mapping = np.zeros((255, width))
            # Independent coordinate map from semantic branch/state positions.
            for branch in range(4):
                block = 0 if first < 0 or branch == first else 60
                for coordinate in range(12):
                    mapping[12 * branch + coordinate, block + coordinate] = 1
                for state_coordinate in range(48):
                    mapping[48 + 48 * branch + state_coordinate, block + 12 + state_coordinate] = 1
            mapping[240:248, width - 8:] = np.eye(8)
            constant = np.zeros(255)
            if first >= 0:
                constant[248 + first] = .5
            left = 25184 - 10368 - (0 if first < 0 else 2080 + (3504, 3504, 3600, 5328)[first])
            constant[252:] = np.asarray([np.float32(left) / np.float32(25184), 1. if first < 0 else .5, np.float32(.01)])
            w, bias = old["0.weight"].astype("float64"), old["0.bias"].astype("float64")
            new_w, new_bias = w @ mapping, bias + w @ constant
            vectors = rng.normal(size=(256, width))
            expanded = vectors @ mapping.T + constant
            original_pre = expanded @ w.T + bias
            compact_pre = vectors @ new_w.T + new_bias
            second, second_bias = old["2.weight"].astype("float64"), old["2.bias"].astype("float64")
            original = np.tanh(original_pre) @ second.T + second_bias
            compact = np.tanh(compact_pre) @ second.T + second_bias
            error = float(np.abs(original - compact).max())
            assert error < 2e-13
            x32, full32 = vectors.astype("float32"), expanded.astype("float32")
            old32 = np.tanh(full32 @ old["0.weight"].T + old["0.bias"]) @ old["2.weight"].T + old["2.bias"]
            new32 = np.tanh(x32 @ new_w.astype("float32").T + new_bias.astype("float32")) @ old["2.weight"].T + old["2.bias"]
            checks.append({**{k: run[k] for k in ("seed", "mode", "arm")}, "first_action": first,
                           "width": width, "vectors": len(vectors), "float64_score_max_error": error,
                           "numpy_float32_score_max_error": float(np.abs(old32 - new32).max()),
                           "numpy_float32_argmax_disagreements": int(np.count_nonzero(old32.argmax(1) != new32.argmax(1)))})
    output = {"schema": "critic-specialization-algebra-witness-v1", "complete": True,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "frozen_report_sha256": expected, "checks": checks,
              "scope": "Independent affine R/c identity using actual frozen weights,60 parameterizations and15360 arbitrary vectors. CPU NumPy arithmetic, not full generated-state or GPU equivalence evidence."}
    Path(args.output).write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "parameterizations": len(checks),
                      "max_float64_error": max(c['float64_score_max_error'] for c in checks),
                      "numpy_float32_argmax_disagreements": sum(c['numpy_float32_argmax_disagreements'] for c in checks)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--residual-results", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
