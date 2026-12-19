"""Paired seed effects; noisy repetitions are not independent semantic tasks."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean


def summarize(path):
    raw = Path(path).read_bytes()
    result = json.loads(raw)
    if result.get("complete") is not True:
        raise ValueError("experiment incomplete")
    runs = result["runs"]
    if len({(r["seed"], r["mode"]) for r in runs}) != len(runs):
        raise ValueError("duplicate seed/mode")
    rows, contrasts = [], []
    for mode in sorted({r["mode"] for r in runs}):
        subset = sorted((r for r in runs if r["mode"] == mode), key=lambda r: r["seed"])
        splits = set.intersection(*(set(r["evaluation"]) for r in subset))
        for split in sorted(splits):
            policies = set.intersection(*(set(r["evaluation"][split]) for r in subset))
            for policy in sorted(policies):
                values = [r["evaluation"][split][policy] for r in subset]
                row = {"mode": mode, "split": split, "policy": policy,
                       "seeds": [r["seed"] for r in subset],
                       "mean_net": mean(v["net"] for v in values),
                       "mean_utility": mean(v["utility"] for v in values)}
                if all("dense_macs" in v for v in values):
                    row["mean_dense_macs"] = mean(v["dense_macs"] for v in values)
                    row["max_dense_macs"] = max(v["max_dense_macs"] for v in values)
                rows.append(row)
            planned = [("feedback", "fixed"), ("causal_two_stage", "privileged_two_stage"),
                       ("causal_two_stage", "fixed"), ("privileged_two_stage", "fixed")]
            for left, right in planned:
                if left not in policies or right not in policies:
                    continue
                pairs = [{"seed": r["seed"], "delta_net":
                          r["evaluation"][split][left]["net"] - r["evaluation"][split][right]["net"]}
                         for r in subset]
                deltas = [r["delta_net"] for r in pairs]
                contrasts.append({"mode": mode, "split": split, "contrast": f"{left}-{right}",
                                  "paired_seeds": pairs, "mean_delta": mean(deltas),
                                  "min_delta": min(deltas), "max_delta": max(deltas),
                                  "positive_seeds": sum(d > 0 for d in deltas),
                                  "negative_seeds": sum(d < 0 for d in deltas)})
    keyed = {(r["seed"], r["mode"]): r for r in runs}
    architecture = []
    seeds = sorted({r["seed"] for r in runs if (r["seed"], "hepta") in keyed and (r["seed"], "ordinary") in keyed})
    if seeds:
        for split in keyed[seeds[0], "hepta"]["evaluation"]:
            policies = set(keyed[seeds[0], "hepta"]["evaluation"][split]) & set(keyed[seeds[0], "ordinary"]["evaluation"][split])
            for policy in sorted(policies - {"offline_oracle"}):
                deltas = [keyed[s, "hepta"]["evaluation"][split][policy]["net"] -
                          keyed[s, "ordinary"]["evaluation"][split][policy]["net"] for s in seeds]
                architecture.append({"split": split, "policy": policy, "contrast": "hepta-ordinary",
                                     "seeds": seeds, "delta_by_seed": deltas,
                                     "mean_delta": mean(deltas), "min_delta": min(deltas),
                                     "max_delta": max(deltas)})
    return {"schema": "hepta.neural.paired-descriptive-summary.v1",
            "input_sha256": sha256(raw).hexdigest(), "complete_run_count": len(runs),
            "scope": "Descriptive paired seed effects; evaluation cases shared across seeds. No independent-task count, confidence interval or significance claim.",
            "metrics": rows, "controller_contrasts": contrasts,
            "architecture_contrasts": architecture}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.input)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))
