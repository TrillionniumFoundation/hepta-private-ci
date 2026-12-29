"""Independently re-read saved synthetic losses; never regenerate them."""

import csv
import datetime
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys


root = Path(sys.argv[1])
output = Path(sys.argv[2])
data = root / "results_new_mac_v1"
plan = json.loads((data / "PLAN.json").read_text())
inventory = json.loads((data / "ARTIFACT_INVENTORY.json").read_text())
trials = json.loads((data / "trials.json").read_text())
summary = json.loads((data / "SUMMARY.json").read_text())
failures = []
checks = 0


def check(name, value):
    global checks
    checks += 1
    if not value:
        failures.append(name)


def close(a, b):
    return abs(a - b) <= 1e-14


digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
source_digest = digest(root / "experiment.py")
check("source-bound-to-plan", source_digest == plan["generator_source_sha256"])
for name, metadata in inventory["files"].items():
    p = data / name
    check("inventory:" + name, p.stat().st_size == metadata["bytes"] and digest(p) == metadata["sha256"])
weights = list(map(F, plan["domain_weights"]))
risks = [list(map(F, row)) for row in plan["risk_matrix"]]
seeds = plan["seeds"]
prefixes = plan["counts"]
k_count, m_count = len(weights), len(risks[0])
check("weights-probability", sum(weights) == 1 and min(weights) >= 0)
check("fixed-trial-count", len(trials) == len(seeds) * len(prefixes) == plan["trials"])
check("familywise-budget", F(plan["familywise_per_trial_delta"]) * len(trials) == F(plan["nominal_delta"]))
cumulative = {(seed, k): [0] * m_count for seed in seeds for k in range(k_count)}
seen_count = {key: 0 for key in cumulative}
saved = {}
row_count = 0
with gzip.open(data / "raw_component_losses.csv.gz", "rt", newline="") as stream:
    rows = csv.DictReader(stream)
    check("csv-schema", rows.fieldnames == ["seed", "domain", "component_index", "loss_expert_0", "loss_expert_1", "loss_expert_2"])
    for row in rows:
        seed, k, i = (int(row[name]) for name in ("seed", "domain", "component_index"))
        key = (seed, k)
        losses = [int(row[f"loss_expert_{m}"]) for m in range(m_count)]
        check("raw-row-identity-range", key in cumulative and i == seen_count.get(key, 0) + 1 and i <= max(prefixes) and all(x in (0, 1) for x in losses))
        if key not in cumulative:
            continue
        seen_count[key] = i
        cumulative[key] = [a + b for a, b in zip(cumulative[key], losses)]
        if i in prefixes:
            saved[(seed, k, i)] = cumulative[key][:]
        row_count += 1
check("all-components-present", row_count == len(seeds) * k_count * max(prefixes) and all(n == max(prefixes) for n in seen_count.values()))
oracle_policy = [min(range(m_count), key=lambda m: (risks[k][m], m)) for k in range(k_count)]
oracle = sum(weights[k] * risks[k][oracle_policy[k]] for k in range(k_count))
global_risk = min(sum(weights[k] * risks[k][m] for k in range(k_count)) for m in range(m_count))
check("summary-oracles", F(summary["conditional_oracle_risk"]["exact"]) == oracle and F(summary["best_global_risk"]["exact"]) == global_risk and summary["conditional_oracle_policy"] == oracle_policy)
recomputed = {}
for t in trials:
    seed, n = t["seed"], t["independent_components_per_domain"]
    counts = [saved[(seed, k, n)] for k in range(k_count)]
    means = [[F(x, n) for x in row] for row in counts]
    policy = [min(range(m_count), key=lambda m: (means[k][m], m)) for k in range(k_count)]
    risk = sum(weights[k] * risks[k][policy[k]] for k in range(k_count))
    excess = risk - oracle
    empirical_conditional = sum(weights[k] * min(means[k]) for k in range(k_count))
    empirical_global = min(sum(weights[k] * means[k][m] for k in range(k_count)) for m in range(m_count))
    gap = empirical_global - empirical_conditional
    mean_error = max(float(abs(means[k][m] - risks[k][m])) for k in range(k_count) for m in range(m_count))
    key = (seed, n)
    check("unique-trial", key not in recomputed)
    check("prefix-counts-and-means", counts == t["sum_losses"] and [[str(x) for x in row] for row in means] == t["empirical_mean_losses"])
    check("selected-risk", policy == t["selected_experts"] and risk == F(t["true_risk"]["exact"]) and excess == F(t["true_oracle_excess"]["exact"]))
    check("empirical-gap", gap == F(t["empirical_routing_gap"]["exact"]) and close(mean_error, t["maximum_empirical_mean_error"]))
    conditions = {}
    for tag, delta in [("pointwise", F(plan["nominal_delta"])), ("familywise", F(plan["familywise_per_trial_delta"]))]:
        radius = math.sqrt(math.log(2 * k_count * m_count / float(delta)) / (2 * n))
        sufficient = float(gap) > 2 * radius
        conditions[tag] = sufficient
        check(tag + "-radius-and-bound", close(radius, t[tag + "_radius"]) and close(min(1, 2 * radius), t[tag + "_oracle_excess_bound"]))
        check(tag + "-decisions", t[tag + "_bound_holds"] == (float(excess) <= min(1, 2 * radius)) and t[tag + "_uniform_event"] == (mean_error <= radius) and t["empirical_" + tag + "_sufficient_condition"] == sufficient)
    check("global-comparison", t["true_router_beats_best_global"] == (risk < global_risk))
    recomputed[key] = {"risk": risk, "excess": excess, "conditions": conditions}
for group in summary["results_by_component_count"]:
    n = group["n_per_domain"]
    current = [recomputed[(seed, n)] for seed in seeds]
    check("group-mean", close(group["mean_oracle_excess"], float(sum(r["excess"] for r in current) / len(current))))
    check("group-maximum", close(group["maximum_oracle_excess"], float(max(r["excess"] for r in current))))
    check("group-beats-global", group["best_global_beaten_count"] == sum(r["risk"] < global_risk for r in current))
    for tag in ("pointwise", "familywise"):
        check("group-condition:" + tag, group[tag + "_empirical_condition_count"] == sum(r["conditions"][tag] for r in current))
reversals = []
for seed in seeds:
    for a, b in zip(prefixes, prefixes[1:]):
        if recomputed[(seed, b)]["risk"] > recomputed[(seed, a)]["risk"]:
            reversals.append((seed, a, b))
check("all-reversals-retained", reversals == [(x["seed"], x["from_n"], x["to_n"]) for x in summary["realized_nonmonotone_paths"]])
check("source-still-unchanged", source_digest == digest(root / "experiment.py"))
record = {"schema": "hepta.circuit-selection.independent-saved-data-review.v1", "observed_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "checks": checks, "failure_count": len(failures), "failures": failures, "raw_components_read": row_count, "trials_recomputed": len(recomputed), "reversals_retained": reversals, "generator_source_sha256": source_digest, "reviewer_source_sha256": digest(Path(__file__)), "new_samples_generated": False, "real_user_independence_established": False, "scope": "Source and proof review plus independent reconstruction from retained raw CSV; not repetition of model training or statistical coverage measurement."}
with output.open("x") as stream:
    json.dump(record, stream, indent=2)
    stream.write("\n")
print(json.dumps(record, indent=2))
raise SystemExit(bool(failures))
