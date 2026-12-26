"""Archive complete receipts and derive paired summaries without new edits."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path


def summarize(runtime):
    runtime = Path(runtime); here = Path(__file__).resolve().parent; evidence = here/"evidence"
    primary = json.loads((runtime/"full-v1/result.json").read_text())
    equal = json.loads((runtime/"equal-tolerance-v1/result.json").read_text())
    assert len(primary["records"]) == len(equal["records"]) == 324
    archive = {}
    for run in ("smoke-v1", "full-v1", "equal-tolerance-v1"):
        for filename in ("result.json", "strict_traces.jsonl"):
            raw = (runtime/run/filename).read_bytes(); compressed = gzip.compress(raw, mtime=0)
            destination = evidence/(run+"_"+filename+".gz")
            if destination.exists() and destination.read_bytes() != compressed:
                raise ValueError("existing evidence bytes differ")
            destination.write_bytes(compressed)
            archive[destination.name] = dict(sha256=hashlib.sha256(compressed).hexdigest(),
                original_sha256=hashlib.sha256(raw).hexdigest(), original_bytes=len(raw), bytes=len(compressed))
    metrics, cells = {}, []
    for name, run in (("primary", primary), ("equal_tolerance", equal)):
        metrics[name] = dict(wall_seconds=run["elapsed_seconds"], cpu_affinity=run["cpu_affinity"],
            threadpools=run["threadpools"], strict_factor_seconds=sum(f["strict_seconds"] for f in run["factors"]),
            baseline_factor_seconds=sum(f["baseline_seconds"] for f in run["factors"]))
        for method in ("target_only", "strict_output"):
            details = [r["editors"][method] for r in run["records"]]
            assert all(v["status"] == "returned" for v in details)
            metrics[name][method] = dict(converged=sum(v["converged"] for v in details),
                edit_seconds=sum(v["total_edit_seconds"] for v in details),
                max_gap=max(v["gap"] for v in details), min_gap=min(v["gap"] for v in details),
                max_support_violation=max(v["support"]["simplex_violation"] for v in details),
                max_query_violation=max(v["query"]["simplex_violation"] for v in details),
                violated_query_exposures=sum(v["query"]["violated_rows"] for v in details),
                total_query_exposures=sum(r["query_n"] for r in run["records"]),
                max_protected_anchor_drift=max(r["editors"][method]["anchor_drift"] for r in run["records"] if r["protected"]))
    identity = lambda r:(r["group"], r["protected"], r["level"])
    assert [identity(r) for r in primary["records"]] == [identity(r) for r in equal["records"]]
    stability = {method:{panel:sum(a["editors"][method][panel]["hits"] != b["editors"][method][panel]["hits"]
        for a,b in zip(primary["records"], equal["records"])) for panel in ("query", "older")}
        for method in ("target_only", "strict_output")}
    for protected in (False, True):
        for level in ("physical12", "physical16", "physical20", "direct12", "direct16", "direct20"):
            rows = [r for r in equal["records"] if r["protected"] == protected and r["level"] == level]
            difference = [r["editors"]["strict_output"]["query"]["hits"]-r["editors"]["target_only"]["query"]["hits"] for r in rows]
            cells.append(dict(protected=protected, level=level, groups=len(rows), exposures=sum(r["query_n"] for r in rows),
                base_query_hits=sum(r["before"]["query"]["hits"] for r in rows),
                target_only_hits=sum(r["editors"]["target_only"]["query"]["hits"] for r in rows),
                strict_hits=sum(r["editors"]["strict_output"]["query"]["hits"] for r in rows),
                query_difference=sum(difference), gain=sum(d>0 for d in difference), tie=sum(d==0 for d in difference), loss=sum(d<0 for d in difference),
                older_difference=sum(r["editors"]["strict_output"]["older"]["hits"]-r["editors"]["target_only"]["older"]["hits"] for r in rows)))
    result = dict(metrics=metrics, stability=stability, cells=cells, archive=archive,
        all_real_cases_full_row_rank=all(f["strict_feasibility"]["rank_profile"]["rank"]==f["strict_feasibility"]["rank_profile"]["rows"] for f in primary["factors"]),
        zero_feasible_factors=sum(f["strict_feasibility"]["zero_is_feasible"] for f in primary["factors"]))
    (evidence/"PAIRED_SUMMARY.json").write_text(json.dumps(result, indent=2)+"\n")
    rows = ["| 保护 | 区间 | Target-only正确数 | Strict正确数 | Query变化 | 升/平/降组 | 跨域保留变化 |", "|---|---|---:|---:|---:|---|---:|"]
    rows += [f"| {'prior' if c['protected'] else '无'} | {c['level']} | {c['target_only_hits']} | {c['strict_hits']} | {c['query_difference']:+} | {c['gain']}/{c['tie']}/{c['loss']} | {c['older_difference']:+} |" for c in cells]
    (evidence/"RESULT_TABLE.md").write_text("\n".join(rows)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--runtime", required=True); args = parser.parse_args()
    result = summarize(args.runtime)
    print(json.dumps(dict(cells=len(result["cells"]), stability=result["stability"], archives=len(result["archive"]))))
