"""Recalculate quality and paired full-clock claims from 18 cold child archives."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics

import numpy as np
from scipy.special import logsumexp


SEEDS = (71, 137, 263)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(root, seed):
    run = json.loads((root / "result.json").read_text())
    assert run["seed"] == seed and run["cold_processes"] == 6
    rows = []
    for rep in range(1, 4):
        order = ["direct", "lbfgs"] if (SEEDS.index(seed) + rep - 1) % 2 == 0 else ["lbfgs", "direct"]
        trials = [trial for trial in run["trials"] if trial["rep"] == rep]
        assert [trial["arm"] for trial in trials] == order
        candidate = {}
        for trial in trials:
            arm = trial["arm"]
            assert trial["exit"] == 0
            path = root / f"rep-{rep}-{arm}"
            summary = json.loads((path / "child.json").read_text())
            assert trial["summary"] == summary
            seal = json.loads((path / "pre_held_seal.json").read_text())
            for k in seal:
                assert seal[k] == summary[k]
            assert sha((path/"encoder.pt").read_bytes()) == seal["encoder"]
            assert sha((path/"head.npz").read_bytes()) == seal["head"]
            assert sha((path/"held.npz").read_bytes()) == summary["held_sha256"]
            with np.load(path/"held.npz", allow_pickle=False) as saved:
                y, scores, pred = saved["labels"], saved["logits"], saved["predicted"]
                assert np.array_equal(y, np.repeat(np.arange(10), 220))
                assert np.array_equal(scores.argmax(1), pred)
                correct = int(np.sum(pred == y))
                nll = (logsumexp(scores, axis=1) - scores[np.arange(len(y)), y]).mean()
                assert correct == summary["correct"] and abs(nll - summary["nll"]) < 1e-11
                assert sha(pred.astype("<i8").tobytes()) == summary["predicted_labels_sha256"]
                candidate[arm] = (trial, scores, pred)
        d, d_scores, d_pred = candidate["direct"]
        l, l_scores, l_pred = candidate["lbfgs"]
        s, u = d["summary"], l["summary"]
        time_diff = l["outer_seconds"] - d["outer_seconds"]
        obj_gap = abs(s["objective"] - u["objective"])
        nll_gap = abs(s["nll"] - u["nll"])
        shared = all(s[k] == u[k] for k in ("indices_sha256", "training_features_sha256", "held_features_sha256"))
        mismatch = np.count_nonzero(d_pred != l_pred)
        grad = max(s["max_abs_full_gradient"], u["max_abs_full_gradient"])
        good = shared and mismatch == 0 and obj_gap <= 1e-10 and nll_gap <= 1e-6 and grad <= 1e-6
        good = bool(good and s["solver"]["success"] and u["solver"]["success"])
        assert good == run["pairs"][rep-1]["quality_pass"]
        assert time_diff == run["pairs"][rep-1]["lbfgs_minus_direct_seconds"]
        rows.append({"seed": seed, "repetition": rep, "first": order[0], "quality": good, "mismatches": int(mismatch),
            "correct": s["correct"], "nll_direct": s["nll"], "nll_lbfgs": u["nll"], "objective_direct": s["objective"],
            "objective_lbfgs": u["objective"], "objective_abs_gap": obj_gap, "nll_abs_gap": nll_gap,
            "max_abs_held_logits_gap": float(np.max(np.abs(d_scores-l_scores))), "max_full_gradient": grad,
            "lbfgs_iterations": u["solver"]["iterations"], "lbfgs_calls": u["solver"]["function_calls"],
            "direct_full_seconds": d["outer_seconds"], "lbfgs_full_seconds": l["outer_seconds"],
            "lbfgs_minus_direct_seconds": time_diff, "lbfgs_over_direct_ratio": l["outer_seconds"]/d["outer_seconds"],
            "direct_solve_seconds": s["stage_seconds"]["solve"], "lbfgs_solve_seconds": u["stage_seconds"]["solve"]})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs=3)
    args = parser.parse_args()
    rows = [row for path, seed in zip(args.paths, SEEDS) for row in replay(path, seed)]
    medians = {seed: statistics.median(r["lbfgs_minus_direct_seconds"] for r in rows if r["seed"] == seed) for seed in SEEDS}
    positive = sum(r["lbfgs_minus_direct_seconds"]>0 for r in rows)
    negative = sum(r["lbfgs_minus_direct_seconds"]<0 for r in rows)
    quality = all(r["quality"] for r in rows)
    direction = "unresolved"
    if quality and positive >= 8 and min(medians.values()) > 0:
        direction = "direct faster in this panel"
    elif quality and negative >= 8 and max(medians.values()) < 0:
        direction = "L-BFGS faster in this panel"
    print(json.dumps({"quality_all_pairs": quality, "consistent_direction": direction,
                      "pairs_with_direct_faster": positive, "within_seed_median_lbfgs_minus_direct": medians,
                      "mean_paired_seconds": statistics.mean(r["lbfgs_minus_direct_seconds"] for r in rows),
                      "means": {k: statistics.mean(r[k] for r in rows) for k in ("direct_full_seconds",
                          "lbfgs_full_seconds", "direct_solve_seconds", "lbfgs_solve_seconds")},
                      "rows": rows}, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
