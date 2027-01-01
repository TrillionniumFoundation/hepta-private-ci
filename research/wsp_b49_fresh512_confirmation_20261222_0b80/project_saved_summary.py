"""Presentation-only projection of the sealed statistical result."""
import hashlib
import json
from fractions import Fraction
from pathlib import Path

root = Path(__file__).resolve().parents[1]
raw = (root / "confirmation_execution_v1/recovered/statistics/STATISTICS.json").read_bytes()
assert len(raw) == 655708 and hashlib.sha256(raw).hexdigest() == "d4ddfd591955179b1bb8002f9d88464ae9cdd1aba1e970ebe2855e04d5b231b6"
x = json.loads(raw)
summary = dict(schema="hepta.fresh512.public-saved-summary.v1", source_sha256=hashlib.sha256(raw).hexdigest(),
    presentation_only=True, metric_recomputation=False, counts=x["counts"], interpretation=x["interpretation"],
    world_axis_sha256=x["world_axis_sha256"], contrasts=[])
table = ["| 组 / law | 基线 | Δmean | 描述性 mean ±1.96SE | Δpooled loss CVaR95 | mean 负/同/正 |",
         "|---|---|---:|---|---:|---:|"]
for c in x["contrasts"]:
    p = c["pooled_distribution"]
    r = {k: c[k] for k in ("group", "law", "candidate", "baseline", "family")}
    r["pooled"] = {k: p[k] for k in ("mean_delta_interval", "cvar95_delta_interval", "mean_status", "risk_status", "joint_nonregression_proved")}
    r["kappa_grid_statuses"] = [{k: v[k] for k in ("kappa", "status")} for v in p["fixed_risk_utility_grid"]]
    r["scalar"] = {k: dict(mean=v["approximate_descriptive"]["mean"],
        interval_1_96=v["approximate_descriptive"]["interval_1_96"],
        negative=v["negative_count"], equal=v["equal_count"], positive=v["positive_count"])
        for k, v in c["scalar"].items()}
    summary["contrasts"].append(r)
    if c["family"] == "primary":
        m = c["scalar"]["mean"]; a = m["approximate_descriptive"]; lo, hi = a["interval_1_96"]
        # Decimal formatting of an already saved endpoint; no mixture or interval recomputation.
        risk = float(Fraction(p["cvar95_delta_interval"][0]))
        table.append(f"| {c['group']} / {c['law']} | {c['baseline']} | {a['mean']:+.9f} | [{lo:+.9f}, {hi:+.9f}] | {risk:+.9f} | {m['negative_count']}/{m['equal_count']}/{m['positive_count']} |")
(root / "public_delivery/PUBLIC_SUMMARY.json").write_text(json.dumps(summary, sort_keys=True, indent=2) + "\n")
(root / "public_delivery/PRIMARY_18_TABLE.md").write_text("\n".join(table) + "\n")
print(json.dumps(dict(contrasts=len(summary["contrasts"]), primary_table_rows=len(table)-2,
    model_calls=0, DP_or_PMF_calls=0, statistical_metrics_recomputed=0)))
