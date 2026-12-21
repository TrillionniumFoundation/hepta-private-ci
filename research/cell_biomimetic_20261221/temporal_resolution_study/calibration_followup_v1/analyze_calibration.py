"""All-outcome summaries; no candidate or weight selection."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

BASE = Path(__file__).resolve().parent


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def stats(values):
    return {"mean": float(np.mean(values)), "seed_sd": float(np.std(values, ddof=1)), "seeds": len(values)}


def main(out):
    cfg = json.loads((BASE / "PROTOCOL.json").read_text())
    with (out / "per_seed_metrics.csv").open() as handle:
        raw = list(csv.DictReader(handle))
    groups, heldout = defaultdict(list), defaultdict(list)
    for row in raw:
        groups[row["horizon"], row["grid"], row["model"], row["target"]].append(row)
        if row["heldout_grid"] == "True" and row["heldout_horizon"] == "True":
            heldout[row["seed"], row["model"], row["target"]].append(row)
    aggregate = []
    for key, rows in groups.items():
        empirical = stats([float(row["nmse"]) for row in rows])
        population = stats([float(row["conditional_population_nmse"]) for row in rows])
        aggregate.append({**dict(zip(("horizon", "grid", "model", "target"), key)), "nmse_mean": empirical["mean"], "nmse_seed_sd": empirical["seed_sd"], "population_nmse_mean": population["mean"], "population_nmse_seed_sd": population["seed_sd"], "seeds": len(rows)})
    heldout_rows, heldout_lookup = [], {}
    for key, rows in heldout.items():
        record = {
            **dict(zip(("seed", "model", "target"), key)), "grid_horizon_cases": len(rows),
            "mean_case_nmse": float(np.mean([float(row["nmse"]) for row in rows])),
            "worst_case_nmse": max(float(row["nmse"]) for row in rows),
            "mean_case_population_nmse": float(np.mean([float(row["conditional_population_nmse"]) for row in rows])),
            "worst_case_population_nmse": max(float(row["conditional_population_nmse"]) for row in rows),
        }
        heldout_rows.append(record)
        heldout_lookup[key] = record
    summary = []
    for model in cfg["models"]:
        for target in cfg["targets"]:
            rows = [heldout_lookup[str(seed), model["name"], target] for seed in cfg["seeds"]]
            summary.append({"model": model["name"], "target": target, "mean_case_nmse": float(np.mean([r["mean_case_nmse"] for r in rows])), "mean_case_seed_sd": float(np.std([r["mean_case_nmse"] for r in rows], ddof=1)), "worst_case_nmse_mean": float(np.mean([r["worst_case_nmse"] for r in rows])), "worst_case_seed_sd": float(np.std([r["worst_case_nmse"] for r in rows], ddof=1)), "population_mean_case_nmse": float(np.mean([r["mean_case_population_nmse"] for r in rows]))})
    contrasts = []
    pairs = [["rot_multigrid", "rot_single"]] + cfg["secondary_contrasts"]
    for first, second in pairs:
        for target in cfg["targets"]:
            for measure in ("mean_case_nmse", "worst_case_nmse"):
                differences = [heldout_lookup[str(seed), first, target][measure] - heldout_lookup[str(seed), second, target][measure] for seed in cfg["seeds"]]
                contrasts.append({"first": first, "second": second, "target": target, "measure": measure, "difference_mean": float(np.mean(differences)), "paired_seed_sd": float(np.std(differences, ddof=1)), "first_lower_seed_count": sum(value < 0 for value in differences), "seeds": len(differences)})
    write_csv(out / "aggregate_metrics.csv", aggregate)
    write_csv(out / "heldout_per_seed.csv", heldout_rows)
    write_csv(out / "heldout_summary.csv", summary)
    write_csv(out / "heldout_paired_contrasts.csv", contrasts)
    by_key = {(row["horizon"], row["grid"], row["model"], row["target"]): row for row in aggregate}
    lines = ["# 全部校准结果", "", "Host float64 reference；八 seed NMSE 均值，完整标准差和条件总体风险见 CSV。没有按测试分数选择权重。", ""]
    for horizon in cfg["test_horizons"]:
        for grid in cfg["grids"]:
            lines.extend([f"## 时间 {horizon}，网格 {grid}", "", "| 模型 | lowpass | oscillator | delay 2 | first cue |", "| --- | ---: | ---: | ---: | ---: |"])
            for model in cfg["models"]:
                values = [by_key[str(horizon), grid, model["name"], target]["nmse_mean"] for target in cfg["targets"]]
                lines.append("| " + model["name"] + " | " + " | ".join(f"{v:.6g}" for v in values) + " |")
            lines.append("")
    (out / "ALL_RESULTS_ZH.md").write_text("\n".join(lines) + "\n")
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file() and p.name != "MANIFEST.json"}
    (out / "MANIFEST.json").write_text(json.dumps({"sha256": files}, indent=2) + "\n")
    print(json.dumps({"aggregate_rows": len(aggregate), "heldout_seed_rows": len(heldout_rows), "heldout_contrast_rows": len(contrasts)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", nargs="?", default="evidence_v1")
    args = parser.parse_args()
    target = (BASE / args.evidence).resolve()
    if target.parent != BASE:
        raise SystemExit("Evidence must be a direct child directory.")
    main(target)
