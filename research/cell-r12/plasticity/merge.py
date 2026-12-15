"""Reassemble disjoint execution batches without changing any learning or audit unit."""
import argparse
import hashlib
import json
import pathlib

from experiment import CONDITIONS, LESIONS, source_manifest, unpacked
from model import digest


def add_costs(costs):
    result = {}
    for cost in costs:
        for key, value in cost.items():
            result[key] = result.get(key, 0) + value
    return result


def merge_selection(artifacts):
    allowed = CONDITIONS + LESIONS
    first = artifacts[0]["result"]
    result = dict(first, conditions={}, selection_records=[])
    costs = []
    for artifact in artifacts:
        part = artifact["result"]
        if artifact["phase"] != "selection" or not artifact["complete"]:
            raise ValueError("only complete selection batches can provide a frozen model")
        if any(part[k] != first[k] for k in ("task", "replicate", "profile", "seed_namespace", "root_snapshot_digest")):
            raise ValueError("selection batches have different roots or identities")
        subset = part["condition_subset"]
        if len(subset) != len(set(subset)) or set(subset) != set(part["conditions"]) or not set(subset) <= set(allowed):
            raise ValueError("invalid declared condition subset")
        if set(result["conditions"]) & set(subset):
            raise ValueError("overlapping condition batches; do not count duplicate executions as independent")
        for condition, item in part["conditions"].items():
            if digest(unpacked(item["snapshot"])) != item["snapshot_digest"]:
                raise ValueError("condition snapshot digest mismatch")
            result["conditions"][condition] = item
        result["selection_records"] += part["selection_records"]
        costs.append(part["physical_root_cost"])
    if set(result["conditions"]) != set(allowed):
        raise ValueError("all twelve conditions must be present before sealing")
    result["conditions"] = {c: result["conditions"][c] for c in allowed}
    result["selection_records"].sort(key=lambda row: (allowed.index(row["condition"]), row["generation"]))
    result["condition_subset"] = list(allowed)
    for cost in costs[1:]:
        if {k: v for k, v in cost.items() if k != "seconds"} != {k: v for k, v in costs[0].items() if k != "seconds"}:
            raise ValueError("same-root execution counters differ")
    total = add_costs(costs)
    repeated = {k: v - costs[0].get(k, 0) for k, v in total.items()}
    result["physical_root_cost"] = total
    result["execution_overhead"] = {"root_executions": len(costs), "extra_root_executions": len(costs) - 1,
                                    "repeated_root_cost": repeated}
    return result


def merge_audit(artifacts, plan):
    first = artifacts[0]["result"]
    result = dict(first, rows=[])
    grouped = {}
    for artifact in artifacts:
        part = artifact["result"]
        if artifact["phase"] != "audit" or any(part[k] != first[k] for k in
                ("task", "replicate", "n_per_comparison", "selection_sha256", "plan_sha256", "plan_total_trials", "episode_operation_bounds")):
            raise ValueError("incompatible audit executions")
        execution_id = artifact.get("execution_id")
        if not isinstance(execution_id, str) or not execution_id:
            raise ValueError("physical execution identity is required")
        start, stop = part["trial_interval"]
        if not 0 <= start < stop <= len(plan["trials"]) or len(part["rows"]) > stop-start:
            raise ValueError("invalid execution interval")
        if artifact["complete"] and len(part["rows"]) != stop-start:
            raise ValueError("complete execution lacks terminal rows")
        for i, row in enumerate(part["rows"], start):
            expected = plan["trials"][i]
            if any(row[k] != expected[k] for k in ("episode_id", "coin", "seed", "comparison")):
                raise ValueError("receipt changed its immutable plan position")
            if set(row["op_counts"]) != set(part["episode_operation_bounds"]):
                raise ValueError("receipt resource vector is incomplete")
            if any(type(v) is not int or not 0 <= v <= part["episode_operation_bounds"][k]
                   for k, v in row["op_counts"].items()):
                raise ValueError("receipt resource count exceeds one-episode bounds")
        grouped.setdefault(execution_id, []).append(artifact)
    logical, executions, physical_costs, unknown_tails = {}, [], [], []
    stable = lambda row: {k: v for k, v in row.items() if k != "seconds"}
    elapsed_observed, reported_count, unknown_count = 0., 0, 0
    for execution_id, checkpoints in sorted(grouped.items()):
        chosen = max(checkpoints, key=lambda a: (len(a["result"]["rows"]), a["complete"], a["elapsed_seconds"]))
        part = chosen["result"]
        start, stop = part["trial_interval"]
        for old in checkpoints:
            previous = old["result"]
            if previous["trial_interval"] != part["trial_interval"] or any(
                    stable(a) != stable(b) for a, b in zip(previous["rows"], part["rows"])):
                raise ValueError("same execution has inconsistent checkpoints")
        cost = add_costs(row["op_counts"] for row in part["rows"])
        cost = {k: cost.get(k, 0) for k in part["episode_operation_bounds"]}
        missing = stop-start-len(part["rows"])
        upper_tail = {k: missing*v for k, v in part["episode_operation_bounds"].items()}
        physical_costs.append(cost)
        unknown_tails.append(upper_tail)
        reported_count += len(part["rows"])
        unknown_count += missing
        elapsed_observed += max(a["elapsed_seconds"] for a in checkpoints)
        executions.append({"execution_id": execution_id, "trial_interval": [start, stop],
            "reported_rows": len(part["rows"]), "unreported_tail_trials": missing,
            "physical_cost_lower": cost, "physical_cost_upper": add_costs([cost, upper_tail]),
            "reported_rows_digest": digest(part["rows"]), "checkpoint_count": len(checkpoints)})
        for row in part["rows"]:
            key = row["episode_id"]
            if key in logical and stable(row) != stable(logical[key]):
                raise ValueError("physical replay differs; it cannot close the original logical trial")
            logical.setdefault(key, row)
    if first["plan_total_trials"] != len(plan["trials"]):
        raise ValueError("audit denominator changed")
    result["rows"] = [logical[r["episode_id"]] for r in plan["trials"] if r["episode_id"] in logical]
    result["trial_interval"] = [0, len(plan["trials"])]
    result["missing_planned_trials"] = len(plan["trials"]) - len(logical)
    result["physical_cost_lower"] = add_costs(physical_costs)
    result["physical_cost_upper"] = add_costs(physical_costs + unknown_tails)
    result["physical_executions"] = executions
    result["execution_overhead"] = {"physical_execution_count": len(grouped), "input_checkpoints": len(artifacts),
        "duplicate_reported_trials": reported_count-len(logical), "unknown_attempt_tail_trials": unknown_count,
        "elapsed_seconds_observed": elapsed_observed, "elapsed_seconds_upper": None if unknown_count else elapsed_observed}
    return result, len(logical) == len(plan["trials"])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=("selection", "audit"))
    p.add_argument("inputs", nargs="+", type=pathlib.Path)
    p.add_argument("--plan", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path, required=True)
    args = p.parse_args()
    artifacts, provenance = [], []
    for path in args.inputs:
        raw = path.read_bytes()
        artifacts.append(json.loads(raw))
        provenance.append({"file": path.name, "sha256": hashlib.sha256(raw).hexdigest()})
    first = artifacts[0]
    if any(a["sources"] != source_manifest() or a["numpy"] != first["numpy"] for a in artifacts):
        raise ValueError("source or numerical versions changed between batches")
    if args.phase == "selection":
        result, complete = merge_selection(artifacts), True
    else:
        raw = args.plan.read_bytes()
        plan = json.loads(raw)
        if hashlib.sha256(raw).hexdigest() != first["result"]["plan_sha256"] or plan["selection_sha256"] != first["result"]["selection_sha256"]:
            raise ValueError("wrong frozen audit plan")
        result, complete = merge_audit(artifacts, plan)
    elapsed = (sum(a["elapsed_seconds"] for a in artifacts) if args.phase == "selection"
               else result["execution_overhead"]["elapsed_seconds_observed"])
    output = dict(first, complete=complete, result=result, execution_batches=provenance,
                  elapsed_seconds=elapsed, execution_python_versions=sorted({a["python"] for a in artifacts}))
    args.output.write_text(json.dumps(output, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "complete": complete, "batches": len(artifacts)}))


if __name__ == "__main__":
    main()
