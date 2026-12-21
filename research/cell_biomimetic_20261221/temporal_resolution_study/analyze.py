"""Summarize all frozen outcomes and predeclared paired contrasts."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(directory):
    cfg = json.loads((BASE / "PROTOCOL.json").read_text())
    groups, per_seed = defaultdict(list), {}
    with (directory / "per_seed_metrics.csv").open() as handle:
        for row in csv.DictReader(handle):
            key = tuple(row[k] for k in ("horizon", "grid", "arm", "precision", "target"))
            value = float(row["nmse"])
            groups[key].append(value)
            per_seed[(row["seed"],) + key] = value
    aggregated = []
    for key, values in groups.items():
        aggregated.append({
            **dict(zip(("horizon", "grid", "arm", "precision", "target"), key)),
            "seeds": len(values), "nmse_mean": float(np.mean(values)),
            "nmse_seed_sd": float(np.std(values, ddof=1)),
            "nmse_min": min(values), "nmse_max": max(values),
        })
    contrasts = []
    for first, second, meaning in cfg["contrasts"]:
        for horizon in cfg["test_horizons"]:
            for grid in cfg["grids"]:
                for precision in cfg["precision_modes"]:
                    for target in cfg["targets"]:
                        diffs = []
                        for seed in cfg["seeds"]:
                            prefix = (str(seed), str(horizon), grid)
                            diffs.append(per_seed[prefix + (first, precision, target)] - per_seed[prefix + (second, precision, target)])
                        contrasts.append({
                            "first": first, "second": second, "meaning": meaning,
                            "horizon": horizon, "grid": grid, "precision": precision, "target": target,
                            "nmse_difference_mean": float(np.mean(diffs)),
                            "paired_seed_sd": float(np.std(diffs, ddof=1)),
                            "first_lower_nmse_seed_count": int(np.sum(np.array(diffs) < 0)),
                            "seeds": len(diffs),
                        })
    write_csv(directory / "aggregate_metrics.csv", aggregated)
    write_csv(directory / "paired_contrasts.csv", contrasts)
    rows_by_key = {(r["horizon"], r["grid"], r["arm"], r["precision"], r["target"]): r for r in aggregated}
    lines = ["# 冻结实验全任务结果", "", "全部为 host NumPy reference；NMSE 以精确目标总体方差归一化。下表为八 seed 均值，完整 seed 标准差、Q24 影子与所有预声明对照见 CSV。", ""]
    for horizon in cfg["test_horizons"]:
        for grid in cfg["grids"]:
            lines.extend([f"## 时间 {horizon}，网格 {grid}", "", "| 参考臂 | lowpass | oscillator | delay 2 | first cue |", "| --- | ---: | ---: | ---: | ---: |"])
            for arm in cfg["arms"]:
                values = [rows_by_key[(str(horizon), grid, arm, "float64_reference", target)]["nmse_mean"] for target in cfg["targets"]]
                lines.append("| " + arm + " | " + " | ".join(f"{x:.6g}" for x in values) + " |")
            lines.append("")
    (directory / "ALL_RESULTS_ZH.md").write_text("\n".join(lines) + "\n")
    manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(directory.iterdir()) if p.is_file() and p.name != "ARTIFACT_MANIFEST.json"}
    (directory / "ARTIFACT_MANIFEST.json").write_text(json.dumps({"sha256": manifest}, indent=2) + "\n")
    print(json.dumps({"aggregate_rows": len(aggregated), "paired_contrast_rows": len(contrasts), "evidence_directory": str(directory)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", nargs="?", default="evidence_v1")
    args = parser.parse_args()
    target_directory = (BASE / args.evidence).resolve()
    if target_directory.parent != BASE:
        raise SystemExit("Evidence must be an immediate child of this study directory.")
    main(target_directory)
