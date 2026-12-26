"""Summarize every registered fit, including all caps and failed processes."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np


def summary(values):
    values = np.asarray(values, dtype=np.float64)
    if not values.size: return dict(count=0)
    return dict(count=len(values), minimum=float(values.min()), median=float(np.median(values)),
                maximum=float(values.max()), sum=float(values.sum()))


def quality(records, field, dataset):
    rows = [record[field][dataset] for record in records]
    n = sum(row["n"] for row in rows)
    return dict(exposures=n, hits=sum(row["hits"] for row in rows),
                nll=sum(row["n"]*row["mean_nll"] for row in rows)/n,
                brier=sum(row["n"]*row["mean_brier"] for row in rows)/n)


def run(path):
    path = Path(path)
    result = json.loads(path.read_text())
    groups = []
    for variant in result["protocol"]["variants"]:
        raw = [row for row in result["records"] if row["case"]["variant"] == variant]
        rows = [row["result"] for row in raw if "result" in row]
        target = [sum(row["audit"]["counters"][name]["seconds"] for name in
                       ("target_projection", "target_linear", "target_validation")) for row in rows]
        protected = [row for row in rows if row["protected"]]
        groups.append(dict(variant=variant, attempted=len(raw), returned=len(rows),
                           statuses=dict(Counter(row["audit"]["status"] for row in rows)),
                           converged=sum(row["audit"]["converged"] for row in rows),
                           process_wall_seconds=summary([row["process_wall_seconds"] for row in raw]),
                           solve_seconds=summary([row["cost"]["solve_seconds"] for row in rows]),
                           factor_setup_solve_seconds=summary([sum(row["cost"][name] for name in
                                                                   ("constructor_seconds", "domain_seconds", "solve_seconds")) for row in rows]),
                           peak_rss_bytes=summary([row["memory"]["peak_process_rss_bytes"] for row in rows]),
                           target_seconds=summary(target),
                           relative_gap=summary([row["audit"]["gap"]/max(1., abs(row["audit"]["upper"])) for row in rows]),
                           protected_probability_drift=max(row["anchor"]["probability_drift"] for row in protected),
                           quality={key:quality(rows, "quality", key) for key in ("query", "older")},
                           before={key:quality(rows, "before", key) for key in ("query", "older")}))
    pairs = []
    for speaker in result["protocol"]["speakers"]:
        for protected in result["protocol"]["protected"]:
            selected = {row["case"]["variant"]:row for row in result["records"]
                        if row["case"]["speaker"] == speaker and row["case"]["protected"] == protected}
            if not all("result" in row for row in selected.values()):
                pairs.append(dict(speaker=speaker, protected=protected, available=False)); continue
            old, batch = selected["row"]["result"], selected["batch"]["result"]
            pairs.append(dict(speaker=speaker, protected=protected, available=True,
                              row_status=old["audit"]["status"], batch_status=batch["audit"]["status"],
                              both_converged=old["audit"]["converged"] and batch["audit"]["converged"],
                              row_over_batch_process=selected["row"]["process_wall_seconds"]/selected["batch"]["process_wall_seconds"],
                              row_gap=old["audit"]["gap"], batch_gap=batch["audit"]["gap"],
                              row_outer=len(old["audit"]["history"])-1, batch_outer=len(batch["audit"]["history"])-1,
                              batch_minus_row_upper=batch["audit"]["upper"]-old["audit"]["upper"],
                              query_hits_delta=batch["quality"]["query"]["hits"]-old["quality"]["query"]["hits"],
                              retention_hits_delta=batch["quality"]["older"]["hits"]-old["quality"]["older"]["hits"],
                              query_nll_delta=batch["quality"]["query"]["mean_nll"]-old["quality"]["query"]["mean_nll"]))
    return dict(schema="hcsn.batch-targets.summary.v1", complete=result["complete"], fits=len(result["records"]),
                process_failures=sum(row["exit_code"] != 0 or row["timed_out"] for row in result["records"]),
                groups=groups, pairs=pairs, elapsed_seconds=result["elapsed_seconds"],
                both_converged_speed_ratio=summary([row["row_over_batch_process"] for row in pairs if row.get("both_converged")]),
                result_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), repeated_exposures=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--result", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.result)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(fits=result["fits"], groups=[dict(variant=g["variant"], statuses=g["statuses"]) for g in result["groups"]])))
