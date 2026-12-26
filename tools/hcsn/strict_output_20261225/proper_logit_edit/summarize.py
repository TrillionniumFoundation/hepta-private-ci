"""All-condition summary for the frozen proper-logit comparison."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


def summarize(result):
    rows = result["records"]
    if not result["complete"] or len(rows) != 12:
        raise ValueError("the complete registered 12-condition panel is required")
    summary = dict(schema="hcsn.proper-logit.summary.v1", conditions=12, methods={}, comparisons={}, panels=[],
                   total_wall_seconds=result["elapsed_seconds"], shared_setup=result["shared_setup"], scope=result["scope"])
    for method in ("target_only", "strict_output", "proper_logit"):
        entries = [row["methods"][method] for row in rows]
        returned = [entry for entry in entries if "evaluation" in entry]
        factor_seconds = sum(row[method] for row in result["factors"])
        edit_seconds = sum(entry["edit_seconds"] for entry in entries)
        method_summary = dict(returned=len(returned), execution_failures=len(entries)-len(returned),
                              converged=sum(bool((entry.get("audit") or {}).get("converged")) for entry in entries),
                              status_counts=dict(Counter((entry.get("audit") or {}).get("status", entry["status"])
                                                         for entry in entries)),
                              factor_seconds=factor_seconds, edit_seconds=edit_seconds,
                              factor_plus_edit_seconds=factor_seconds+edit_seconds,
                              median_edit_seconds=float(np.median([entry["edit_seconds"] for entry in entries])),
                              evaluation_seconds=sum(entry.get("evaluation_seconds", 0.) for entry in entries))
        for panel in ("query", "older"):
            values = [entry["evaluation"][panel] for entry in returned]
            count = sum(value["n"] for value in values)
            method_summary[panel] = dict(exposures=count, hits=sum(value["hits"] for value in values),
                                         mean_nll=sum(value["n"]*value["mean_nll"] for value in values)/count,
                                         mean_brier=sum(value["n"]*value["mean_brier"] for value in values)/count,
                                         maximum_mass_error=max(value["mass_error"] for value in values),
                                         probability_argmax_mismatches=sum(value["probability_argmax_mismatch"]
                                                                         for value in values))
        protected = [row["methods"][method]["evaluation"]["anchor"] for row in rows if row["protected"]
                     and "evaluation" in row["methods"][method]]
        method_summary["protected_anchor"] = dict(maximum_logit_drift=max(row["logit_drift"] for row in protected),
                                                   maximum_probability_drift=max(row["probability_drift"] for row in protected))
        if method == "proper_logit":
            method_summary["maximum_wall_overrun_seconds"] = max(max(0., entry["audit"]["solve_seconds"] - 20.)
                                                                  for entry in returned)
            method_summary["outer_iterations"] = [len(entry["audit"]["history"])-1 for entry in returned]
            method_summary["maximum_relative_gap"] = max(entry["audit"]["gap"] / max(1., abs(entry["audit"]["upper"]))
                                                          for entry in returned)
        else:
            method_summary["all_primary_counts_match"] = all(all(entry["matches_primary"].values()) for entry in returned)
        summary["methods"][method] = method_summary
    for comparator in ("target_only", "strict_output"):
        comparison = {}
        for panel in ("query", "older"):
            comparison[panel] = {}
            for metric in ("hits", "mean_nll", "mean_brier"):
                delta = [row["methods"]["proper_logit"]["evaluation"][panel][metric] -
                         row["methods"][comparator]["evaluation"][panel][metric] for row in rows
                         if "evaluation" in row["methods"]["proper_logit"] and "evaluation" in row["methods"][comparator]]
                sign = 1 if metric == "hits" else -1
                comparison[panel][metric] = dict(pairs=len(delta), proper_better=sum(sign*value > 0 for value in delta),
                                                 same=sum(value == 0 for value in delta), proper_worse=sum(sign*value < 0 for value in delta),
                                                 minimum_delta=min(delta), maximum_delta=max(delta))
        summary["comparisons"][comparator] = comparison
    for row in rows:
        summary["panels"].append(dict(group=row["group"], k=row["k"], protected=row["protected"], level=row["level"],
                                      before=row["before"], methods={method: dict(evaluation=entry.get("evaluation"),
                                      status=(entry.get("audit") or {}).get("status", entry["status"]),
                                      converged=(entry.get("audit") or {}).get("converged", False),
                                      seconds=entry["edit_seconds"], gap=(entry.get("audit") or {}).get("gap"))
                                      for method, entry in row["methods"].items()}))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path = Path(args.result)
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    result = summarize(json.loads(raw))
    result["result_sha256"] = hashlib.sha256(raw).hexdigest()
    Path(args.output).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key not in ("panels", "shared_setup")}, indent=2))
