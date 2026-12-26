"""Summarize every frozen-panel outcome, including failures and budget exhaustion."""
import hashlib
import json
from pathlib import Path
import numpy as np


def run():
    root = Path(__file__).resolve().parent
    raw = json.loads((root/"RESULTS_LOCAL.json").read_text())
    protocol = json.loads((root/"PROTOCOL.json").read_text())
    rows = raw["runs"]
    if not raw["complete"] or len(rows) != protocol["primary_fit_count"]:
        raise ValueError("complete preregistered panel required")
    for name, digest in raw["source_sha256"].items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != digest:
            raise ValueError("post-run source drift: "+name)
    lookup = {(r["seed"], r["train_count"], r["method"]): r for r in rows}
    if len(lookup) != len(rows):
        raise ValueError("duplicate paired fit key")
    failures = [r for r in rows if r["status"] == "execution_failure"]
    groups = []
    for count in protocol["train_sizes"]:
        for method in protocol["methods"]:
            selected = [r for r in rows if r["train_count"] == count and r["method"] == method]
            returned = [r for r in selected if r["status"] != "execution_failure"]
            group = {"train_count": count, "method": method, "attempted": len(selected), "returned": len(returned),
                     "optimizer_success_count": sum(r["optimizer_success"] for r in returned),
                     "statuses": [r["status"] for r in selected]}
            for key in ("test_nll", "test_brier", "elapsed_seconds", "cpu_seconds"):
                aggregate = np.median if key.endswith("seconds") else np.mean
                group[key+("_median" if key.endswith("seconds") else "_mean")] = float(aggregate([r[key] for r in returned])) if returned else None
            groups.append(group)
    pairs = []
    for seed in protocol["seeds"]:
        for count in protocol["train_sizes"]:
            selected = {m: lookup[(seed, count, m)] for m in protocol["methods"]}
            if any(r["status"] == "execution_failure" for r in selected.values()):
                pairs.append({"seed": seed, "train_count": count, "complete_returned_pair": False})
                continue
            a, b = selected["persistent_analytic"], selected["persistent_torch_ad"]
            pairs.append({"seed": seed, "train_count": count, "complete_returned_pair": True,
                "ad_analytic_objective_difference": abs(a["training_objective"]-b["training_objective"]),
                "ad_analytic_weight_max_difference": float(np.max(np.abs(np.array(a["weights"])-b["weights"]))),
                "ad_over_analytic_wall": b["elapsed_seconds"]/a["elapsed_seconds"],
                "ad_over_analytic_cpu": b["cpu_seconds"]/a["cpu_seconds"],
                "restart_minus_persistent_test_nll": selected["restart_analytic"]["test_nll"]-a["test_nll"],
                "fixed_boundary_minus_moving_test_nll": selected["fixed_boundary_analytic"]["test_nll"]-a["test_nll"],
                "em_minus_analytic_test_nll": selected["persistent_marked_em"]["test_nll"]-a["test_nll"],
                "em_over_analytic_wall": selected["persistent_marked_em"]["elapsed_seconds"]/a["elapsed_seconds"]})
    complete = [p for p in pairs if p["complete_returned_pair"]]
    summary = {"schema": "hcsn.persistent_passage.summary.v1", "fits": len(rows), "failures": failures,
               "groups": groups, "paired_results": pairs,
               "ad_over_analytic_wall_median": float(np.median([p["ad_over_analytic_wall"] for p in complete])),
               "ad_over_analytic_cpu_median": float(np.median([p["ad_over_analytic_cpu"] for p in complete])),
               "em_over_analytic_wall_median": float(np.median([p["em_over_analytic_wall"] for p in complete])),
               "all_budget_exhaustion": [{k:r[k] for k in ("seed", "train_count", "method", "status", "full_passes")}
                    for r in rows if "budget" in r["status"]],
               "wall_budget_exceeded_count": sum(r.get("wall_budget_exceeded", False) for r in rows),
               "source_sha256": {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                    for name in ("RESULTS_LOCAL.json", "PROTOCOL.json", "summarize.py")},
               "qualification": ["single CPU FP64 comparison; synthetic teacher belongs to declared persistent family",
                   "endpoint evidence and label sampling use Poisson-tail approximations <=1e-13",
                   "no Transformer, full encoder or multimodal foundation-model comparison in this panel",
                   "different algorithm full-pass accounting does not assert equal arithmetic work"]}
    (root/"SUMMARY_LOCAL.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:summary[k] for k in ("fits", "failures", "ad_over_analytic_wall_median",
        "ad_over_analytic_cpu_median", "em_over_analytic_wall_median", "wall_budget_exceeded_count")}, indent=2))


if __name__ == "__main__":
    run()
