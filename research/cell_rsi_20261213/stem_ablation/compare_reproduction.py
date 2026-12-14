"""Compare retained R2 executions without generating data or fitting a policy."""

import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def read_result(path):
    payload = path.read_bytes()
    if path.suffix == ".json":
        result_bytes = payload
    else:
        with tarfile.open(path, "r:gz") as archive:
            result_bytes = archive.extractfile("stem_ablation_results.json").read()
    return json.loads(result_bytes), {
        "container_bytes": len(payload),
        "container_sha256": hashlib.sha256(payload).hexdigest(),
        "result_bytes": len(result_bytes),
        "result_sha256": hashlib.sha256(result_bytes).hexdigest(),
    }


def compare(cloud, local):
    if cloud["protocol"] != local["protocol"]:
        raise ValueError("Protocol differs")
    if cloud["source_sha256"] != local["source_sha256"]:
        raise ValueError("Source identity differs")
    groups = []
    for result in (cloud, local):
        cases = {(row["regime"], row["seed"]): row for row in result["cases"]}
        if len(cases) != 36 or len(result["cases"]) != 36:
            raise ValueError("Expected exactly 36 unique cases per host")
        groups.append(cases)
    if set(groups[0]) != set(groups[1]):
        raise ValueError("Case identity differs")
    hash_matches = {key: 0 for key in next(iter(groups[0].values()))["data_sha256"]}
    policy_names = ("uniform", "raw", "interaction", "sham")
    weight_delta = dict.fromkeys(policy_names, 0.0)
    policy_hash_matches = dict.fromkeys(policy_names, 0)
    formal_delta = dict.fromkeys(("mean_gain", "lower_bound", "radius"), 0.0)
    query_delta = 0.0
    decision_matches = 0
    for key in sorted(groups[0]):
        a, b = groups[0][key], groups[1][key]
        for field in hash_matches:
            hash_matches[field] += a["data_sha256"][field] == b["data_sha256"][field]
        for name in policy_names:
            ap, bp = a["frozen_policies"][name], b["frozen_policies"][name]
            policy_hash_matches[name] += ap["sha256"] == bp["sha256"]
            if len(ap["weights"]) != 8 or len(bp["weights"]) != 8:
                raise ValueError("Unexpected common-bank shape")
            for ar, br in zip(ap["weights"], bp["weights"]):
                if len(ar) != 2 or len(br) != 2:
                    raise ValueError("Unexpected action shape")
                weight_delta[name] = max(weight_delta[name], *(abs(x-y) for x, y in zip(ar, br)))
            aq, bq = a["query_analytic_report_only"][name], b["query_analytic_report_only"][name]
            if set(aq) != set(bq):
                raise ValueError("Query fields differ")
            query_delta = max(query_delta, *(abs(aq[m]-bq[m]) for m in aq))
        for name, af in a["formal_paired_ips"].items():
            bf = b["formal_paired_ips"][name]
            decision_matches += af["decision"] == bf["decision"] and af["reason"] == bf["reason"]
            for field in formal_delta:
                formal_delta[field] = max(formal_delta[field], abs(af[field]-bf[field]))
    counts = {
        host: {regime: value["positive_lcb_count"] for regime, value in result["summary"].items()}
        for host, result in (("kaggle", cloud), ("local", local))
    }
    return {
        "schema": "hepta.cell.stem-r2.cross-host-comparison.v1",
        "protocol_sha256": cloud["protocol_sha256"],
        "identical_source_and_protocol": True,
        "unique_scientific_case_family": 36,
        "formal_comparison_family": 108,
        "executions_compared": 2,
        "data_digest_matches_out_of_36": hash_matches,
        "frozen_policy_digest_matches_out_of_36": policy_hash_matches,
        "maximum_absolute_weight_difference": weight_delta,
        "maximum_absolute_formal_metric_difference": formal_delta,
        "maximum_absolute_query_metric_difference": query_delta,
        "formal_decision_and_reason_matches_out_of_108": decision_matches,
        "positive_lcb_counts": counts,
        "all_positive_lcb_counts_equal": counts["kaggle"] == counts["local"],
        "runtime": {"kaggle": cloud["runtime"], "local": local["runtime"]},
        "independent_scientific_confirmation": False,
        "comparison_scope": "Read retained artifacts only; no data generation, fitting, candidate selection, or numerical tolerance-based acceptance.",
    }


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud", type=Path, default=here / "stem_ablation_results.json")
    parser.add_argument("--local", type=Path, default=here / "local_reproduction.tar.gz")
    parser.add_argument("--output", type=Path, default=here / "REPRODUCTION_COMPARISON.json")
    args = parser.parse_args()
    cloud, cloud_identity = read_result(args.cloud)
    local, local_identity = read_result(args.local)
    result = compare(cloud, local)
    result["artifacts"] = {"kaggle": cloud_identity, "local": local_identity}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
