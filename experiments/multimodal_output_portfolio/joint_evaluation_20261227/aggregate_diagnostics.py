"""Pool all predeclared descriptive groups by row count; no new inference."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from collection_audit import SEEDS, STARTS, STRATEGIES

GROUPS = ("all", "noise_0.05", "noise_0.2", "noise_0.4") + tuple("label_" + str(k) for k in range(10))
ROUTES = ("STOP", "T", "TI", "I", "IT")
MEANS = ("token_accuracy", "mean_weighted_pixel_mse_all_outputs", "mean_joint_quality", "mean_actual_net", "mean_selected_linear_macs")

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def pool(records, strategy):
    if any(set(record[strategy]) != set(GROUPS) for record in records):
        raise ValueError("A predeclared group is missing or added")
    result = {}
    costs = (5792, 8992, 13920, 10720, 13920) if strategy.startswith("static_") else (5992, 9292, 14220, 11020, 14220)
    for group in GROUPS:
        chunks = [record[strategy][group] for record in records]
        if any(type(chunk["rows"]) is not int or not 0 <= chunk["rows"] <= 1000 for chunk in chunks):
            raise ValueError("Malformed diagnostic count")
        count = sum(chunk["rows"] for chunk in chunks)
        if any(set(chunk) != {"rows"} for chunk in chunks if chunk["rows"] == 0):
            raise ValueError("Empty chunks contain unexpected metrics")
        item = {"rows": count}
        if count:
            active = [chunk for chunk in chunks if chunk["rows"]]
            if any(set(chunk) != {"rows", "route_counts", *MEANS} for chunk in active):
                raise ValueError("Diagnostic metric fields changed")
            if any(not math.isfinite(chunk[key]) for chunk in active for key in MEANS):
                raise ValueError("Nonfinite descriptive metric")
            for key in MEANS:
                item[key] = math.fsum(chunk[key] * chunk["rows"] for chunk in active) / count
            correct = []
            for chunk in active:
                if any(not 0 <= chunk[key] <= 1 for key in ("token_accuracy", "mean_weighted_pixel_mse_all_outputs", "mean_joint_quality")):
                    raise ValueError("Chunk bounded metric is outside its range")
                if chunk["mean_joint_quality"] > chunk["token_accuracy"] + 2e-12:
                    raise ValueError("Joint quality exceeds token correctness")
                expected = chunk["token_accuracy"] * chunk["rows"]
                if abs(expected - round(expected)) > 1e-9:
                    raise ValueError("Token accuracy disagrees with an integer count")
                correct.append(round(expected))
                if (set(chunk["route_counts"]) != set(ROUTES)
                        or any(type(v) is not int or v < 0 for v in chunk["route_counts"].values())
                        or sum(chunk["route_counts"].values()) != chunk["rows"]):
                    raise ValueError("Route counts do not cover the subgroup")
            item["correct_tokens"] = sum(correct)
            item["token_accuracy"] = item["correct_tokens"] / count
            item["route_counts"] = {route: sum(c["route_counts"][route] for c in active) for route in ROUTES}
            total = sum(item["route_counts"][route] * cost for route, cost in zip(ROUTES, costs))
            if abs(item["mean_selected_linear_macs"] - total / count) > 1e-8:
                raise ValueError("Pooled routes and MAC means disagree")
            item["selected_linear_macs_total"] = total
            item["mean_selected_linear_macs"] = total / count
            if abs(item["mean_actual_net"] - item["mean_joint_quality"] + 5e-6 * total / count) > 2e-12:
                raise ValueError("Pooled net accounting disagrees")
            if any(not -1e-12 <= item[key] <= 1 + 1e-12 for key in ("token_accuracy", "mean_weighted_pixel_mse_all_outputs", "mean_joint_quality")):
                raise ValueError("Pooled bounded metric is outside its range")
        elif any(set(chunk) != {"rows"} for chunk in chunks):
            raise ValueError("An empty subgroup contains metrics")
        result[group] = item
    if result["all"]["rows"] != 10000:
        raise ValueError("The complete fixed population is required")
    for partition in (GROUPS[1:4], GROUPS[4:]):
        if sum(result[group]["rows"] for group in partition) != 10000:
            raise ValueError("Subgroup partition does not cover all rows")
        for route in ROUTES:
            if sum(result[g].get("route_counts", {}).get(route, 0) for g in partition) != result["all"]["route_counts"][route]:
                raise ValueError("Subgroup routes do not sum to the full population")
        for key in MEANS:
            mean = math.fsum(result[g].get(key, 0) * result[g]["rows"] for g in partition) / 10000
            if abs(mean - result["all"][key]) > (1e-8 if key == "mean_selected_linear_macs" else 2e-12):
                raise ValueError("Subgroup means fail whole-population consistency")
    return result

def aggregate(audit_path):
    audit = json.loads(audit_path.read_text())
    if not audit["complete"] or audit["complete_scientific_shards"] != 60 or audit["complete_pairs"] != 30:
        raise ValueError("A complete independent collection audit is required")
    chunks = {(study, seed): {} for study in STRATEGIES for seed in SEEDS}
    reconstruction = {"quality": 0.0, "utility": 0.0}
    for source in audit["diagnostics"]:
        path = Path(source["path"])
        if digest(path) != source["sha256"]:
            raise ValueError("Audited diagnostic bytes changed")
        record = json.loads(path.read_text())
        key, first = (source["study"], source["seed"]), source["row_start"]
        if first in chunks[key] or first not in STARTS:
            raise ValueError("Duplicate or unregistered diagnostic shard")
        if set(record["diagnostics"]) != set(STRATEGIES[key[0]]):
            raise ValueError("Diagnostic model set changed")
        for metric in reconstruction:
            value = record[metric + "_reconstruction_max_error"]
            if not math.isfinite(value) or value > 2e-12 or value < 0:
                raise ValueError("Recorded sampled-output reconstruction failed")
            reconstruction[metric] = max(reconstruction[metric], value)
        chunks[key][first] = record["diagnostics"]
    result = {}
    for study, names in STRATEGIES.items():
        result[study] = {}
        reference_counts = None
        for seed in SEEDS:
            if set(chunks[study, seed]) != set(STARTS):
                raise ValueError("Incomplete descriptive shard coverage")
            records = [chunks[study, seed][first] for first in STARTS]
            result[study][str(seed)] = {name: pool(records, name) for name in names}
            for name in names:
                counts = {group: result[study][str(seed)][name][group]["rows"] for group in GROUPS}
                if reference_counts is not None and counts != reference_counts:
                    raise ValueError("Model/checkpoint descriptive populations differ")
                reference_counts = counts
    left = result["r2"]["1103"][STRATEGIES["r2"][0]]
    right = result["r3"]["1103"][STRATEGIES["r3"][0]]
    if any(left[group]["rows"] != right[group]["rows"] for group in GROUPS):
        raise ValueError("R2/R3 descriptive populations differ")
    return {"schema": "hepta.ndu.complete-descriptive-aggregation.v1", "rows_per_checkpoint": 10000,
            "checkpoint_seeds": list(SEEDS), "groups": list(GROUPS), "diagnostics": result,
            "maximum_output_reconstruction_errors": reconstruction,
            "audit_sha256": digest(audit_path), "source_sha256": digest(__file__),
            "conditional_iid_family": audit["conditional_iid_family"], "inferential_or_selection_use": False,
            "baseline_actual_sampling_streams_differ_between_studies": True,
            "interpretation": "Row-count weighted actual-output diagnostics for all14 groups and every fixed checkpoint. No subgroup confidence intervals, candidate selection, new contrast family or independent-writer claim. Full-law root CE uses the separately frozen scientific scripts."}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = aggregate(args.audit)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"completed": True, "output": str(args.output)}), flush=True)
