"""Aggregate frozen SHD result records without refitting or rerunning editors."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

METHODS = ("box","sum","probability")

def summarize(path):
    path=Path(path)
    with (gzip.open(path,"rt") if path.suffix==".gz" else path.open()) as stream:
        result=json.load(stream)
    records=result["records"]
    if len(records)!=324 or result["groups"]!=27 or tuple(result["methods"])!=METHODS:
        raise ValueError("incomplete registered panel")
    cells=[]
    for protected in (False,True):
        for level in result["levels"]:
            rows=[r for r in records if r["protected"]==protected and r["level"]==level]
            if len(rows)!=27:raise ValueError("incomplete cell")
            cell={"protected":protected,"level":level,"groups":len(rows),
                "query_exposures":sum(r["query_n"] for r in rows),
                "baseline_query_hits":sum(r["before"]["query"]["hits"] for r in rows),
                "older_exposures":sum(r["older_n"] for r in rows),
                "baseline_older_hits":sum(r["before"]["older"]["hits"] for r in rows),
                "methods":{}}
            for method in METHODS:
                chosen=[r["editors"][method] for r in rows]
                versus=[r["editors"][method]["query"]["hits"]-r["editors"]["box"]["query"]["hits"] for r in rows]
                common=[v["common_guarantee"] for v in chosen]
                cell["methods"][method]={
                    "query_hits":sum(v["query"]["hits"] for v in chosen),
                    "older_hits":sum(v["older"]["hits"] for v in chosen),
                    "wins_vs_box":sum(v>0 for v in versus),
                    "losses_vs_box":sum(v<0 for v in versus),
                    "ties_vs_box":sum(v==0 for v in versus),
                    "converged":sum(v["converged"] for v in chosen),
                    "fallback":sum(v["fallback"] for v in chosen),
                    "worst_sum":sum(v["worst"] for v in chosen),
                    "actual_sum":sum(v["actual"] for v in chosen),
                    "gap_max":max(v["gap"] for v in chosen),
                    "solver_seconds":sum(v["solver_seconds"] for v in chosen),
                    "evaluation_seconds":sum(v["evaluation_seconds"] for v in chosen),
                    "fixed_common_guarantee_sum":sum(v["fixed_common_guarantee"] for v in common),
                    "reference_common_credit_sum":sum(v["normalization_reference_common_credit"] for v in common),
                    "common_gap_max":max(v["common_optimality_gap"] for v in common),
                    "common_update_error_max":max(v["common_update_max_error"] for v in common),
                    "contrast_worst_sum":sum(v["contrast_worst"] for v in common) if method!="box" else None,
                    "teacher_contrast_actual_sum":sum(v["actual"]-v["common_guarantee"]["normalization_reference_common_credit"] for v in chosen),
                    "anchor_drift_max":max(v["anchor_drift"] for v in chosen),
                    "target_simplex_violation_max":max(v["target"]["simplex_violation"] for v in chosen),
                    "support_simplex_violation_max":max(v["support"]["simplex_violation"] for v in chosen),
                    "query_simplex_violation_max":max(v["query"]["simplex_violation"] for v in chosen),
                    "support_mass_error_max":max(v["support"]["mass_error"] for v in chosen),
                    "support_negative_violation_max":max(v["support"]["negative_violation"] for v in chosen),
                    "query_mass_error_max":max(v["query"]["mass_error"] for v in chosen),
                    "query_negative_violation_max":max(v["query"]["negative_violation"] for v in chosen),
                    "target_violated_exposures":sum(v["target"]["violated_rows"] for v in chosen),
                    "support_violated_exposures":sum(v["support"]["violated_rows"] for v in chosen),
                    "query_violated_exposures":sum(v["query"]["violated_rows"] for v in chosen),
                }
            diff=[r["editors"]["probability"]["query"]["hits"]-r["editors"]["sum"]["query"]["hits"] for r in rows]
            cell["full_vs_sum"]={"wins":sum(v>0 for v in diff),"losses":sum(v<0 for v in diff),"ties":sum(v==0 for v in diff),
                "min_worst_gain":min(r["editors"]["probability"]["worst"]-r["editors"]["sum"]["worst"] for r in rows),
                "max_worst_gain":max(r["editors"]["probability"]["worst"]-r["editors"]["sum"]["worst"] for r in rows),
                "max_common_credit_difference":max(abs(r["editors"]["probability"]["common_guarantee"]["normalization_reference_common_credit"]-r["editors"]["sum"]["common_guarantee"]["normalization_reference_common_credit"]) for r in rows)}
            cell["sum_vs_box"]={"min_worst_gain":min(r["editors"]["sum"]["worst"]-r["editors"]["box"]["worst"] for r in rows),
                "max_worst_gain":max(r["editors"]["sum"]["worst"]-r["editors"]["box"]["worst"] for r in rows)}
            cells.append(cell)
    totals={}
    for method in METHODS:
        values=[r["editors"][method] for r in records]
        totals[method]={"solves":len(values),"converged":sum(v["converged"] for v in values),"fallback":sum(v["fallback"] for v in values),
            "solver_seconds":sum(v["solver_seconds"] for v in values),"evaluation_seconds":sum(v["evaluation_seconds"] for v in values),
            "max_gap":max(v["gap"] for v in values),"max_target_simplex_violation":max(v["target"]["simplex_violation"] for v in values),
            "max_support_simplex_violation":max(v["support"]["simplex_violation"] for v in values),
            "max_query_simplex_violation":max(v["query"]["simplex_violation"] for v in values),
            "max_common_update_error":max(v["common_guarantee"]["common_update_max_error"] for v in values),
            "max_common_gap":max(v["common_guarantee"]["common_optimality_gap"] for v in values),
            "max_protected_anchor_drift":max(r["editors"][method]["anchor_drift"] for r in records if r["protected"])}
    return {"result_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"groups":27,"records":len(records),"edits":3*len(records),
        "data":{k:result[k] for k in ("cache_sha256","registration_sha256","source_sha256","scope","maxiter","tol","protection_rank","torch","numpy","python","platform")},
        "timing":{"factorizations":len(result["factorizations"]),"factor_seconds":sum(v["seconds"] for v in result["factorizations"]),
            "protection_seconds":result["protection_seconds"],"cache_load_seconds":result["cache_load_seconds"],"elapsed_seconds":result["elapsed_seconds"]},
        "totals":totals,"cells":cells}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("result")
    parser.add_argument("--out",required=True)
    args=parser.parse_args()
    result=summarize(args.result)
    with Path(args.out).open("x") as stream:json.dump(result,stream,indent=2,allow_nan=False);stream.write("\n")
    print(json.dumps({"records":result["records"],"edits":result["edits"],"timing":result["timing"],"totals":result["totals"]},allow_nan=False))
