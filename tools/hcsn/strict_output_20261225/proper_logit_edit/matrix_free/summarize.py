"""Complete scale-panel convergence, timing, memory, and quality summary."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


def distribution(values):
    values=[float(value) for value in values]
    return dict(count=len(values),minimum=min(values),median=float(np.median(values)),
                maximum=max(values),sum=sum(values)) if values else None


def quality(rows,panel,field="quality"):
    entries=[row[field][panel] for row in rows]
    n=sum(row["n"] for row in entries)
    return dict(exposures=n,hits=sum(row["hits"] for row in entries),
                mean_nll=sum(row["n"]*row["mean_nll"] for row in entries)/n,
                mean_brier=sum(row["n"]*row["mean_brier"] for row in entries)/n,
                maximum_mass_error=max(row["mass_error"] for row in entries))


def summarize(result):
    if not result["complete"] or len(result["records"])!=36:
        raise ValueError("complete36-fit panel required")
    if any("result" not in row for row in result["records"]):
        raise ValueError("process failure needs an explicit incomplete-panel report")
    rows=[dict(row["result"],process_wall_seconds=row["process_wall_seconds"]) for row in result["records"]]
    output=dict(schema="hcsn.matrix-free.summary.v1",fits=len(rows),groups=[],
                full_process_wall_seconds=result["elapsed_seconds"],
                data_preparation_seconds=result["data_preparation"]["total_seconds"],
                no_dense20shot_timing=True,repeated_exposures=True)
    for shots,method in [(5,"dense"),(5,"matrix_free"),(20,"matrix_free")]:
        selected=[row for row in rows if row["shots"]==shots and row["method"]==method]
        valid=[row for row in selected if row["audit"]["gap"] is not None]
        entry=dict(shots=shots,method=method,n=len(selected),
                   statuses=dict(Counter(row["audit"]["status"] for row in selected)),
                   converged=sum(row["audit"]["converged"] for row in selected),
                   relative_gap=distribution([row["audit"]["gap"]/max(1.,abs(row["audit"]["upper"])) for row in valid]),
                   solve_seconds=distribution([row["cost"]["solve_seconds"] for row in selected]),
                   constructor_domain_solve_seconds=distribution([sum(row["cost"][key] for key in
                       ["constructor_seconds","domain_seconds","solve_seconds"]) for row in selected]),
                   worker_wall_seconds=distribution([row["cost"]["worker_wall_seconds"] for row in selected]),
                   process_wall_seconds=distribution([row["process_wall_seconds"] for row in selected]),
                   peak_process_rss_bytes=distribution([row["memory"]["peak_process_rss_bytes"] for row in selected]),
                   dense_hessian_bytes_equivalent=distribution([row["memory"]["estimated_dense_hessian_bytes"] for row in selected]),
                   quality={panel:quality(selected,panel) for panel in ["query","common_query","older"]},
                   before={panel:quality(selected,panel,"before") for panel in ["query","common_query","older"]},
                   protected_max_logit_drift=max(row["anchor"]["logit_drift"] for row in selected if row["protected"]),
                   protected_max_probability_drift=max(row["anchor"]["probability_drift"] for row in selected if row["protected"]),
                   maximum_wall_cap_overrun=max(max(0.,row["audit"]["solve_seconds"]-20.) for row in selected))
        if method=="matrix_free":
            linear=[step for row in selected for step in row["audit"]["linear_solves"]]
            entry["pcg"]=dict(solves=len(linear),iterations=sum(step.get("iterations",0) for step in linear),
                               statuses=dict(Counter(step["status"] for step in linear)),
                               gradient_fallbacks=sum(step.get("gradient_fallback",False) for step in linear),
                               hvp_attempts=sum(step.get("matvec_attempts",0) for step in linear))
        output["groups"].append(entry)
    matched=[]
    learning_curve=[]
    for dense in [row for row in rows if row["method"]=="dense"]:
        key=lambda row:(row["speaker"],row["protected"],row["level"])
        mf=next(row for row in rows if row["shots"]==5 and row["method"]=="matrix_free" and key(row)==key(dense))
        large=next(row for row in rows if row["shots"]==20 and key(row)==key(dense))
        matched.append(dict(speaker=dense["speaker"],protected=dense["protected"],level=dense["level"],
                            both_converged=dense["audit"]["converged"] and mf["audit"]["converged"],
                            dense_status=dense["audit"]["status"],mf_status=mf["audit"]["status"],
                            dense_over_mf_wall_ratio=dense["cost"]["worker_wall_seconds"]/mf["cost"]["worker_wall_seconds"],
                            dense_over_mf_process_wall_ratio=dense["process_wall_seconds"]/mf["process_wall_seconds"],
                            dense_over_mf_rss_ratio=dense["memory"]["peak_process_rss_bytes"]/mf["memory"]["peak_process_rss_bytes"],
                            primal_value_difference=mf["audit"]["upper"]-dense["audit"]["upper"],
                            query_hits_delta=mf["quality"]["query"]["hits"]-dense["quality"]["query"]["hits"],
                            query_nll_delta=mf["quality"]["query"]["mean_nll"]-dense["quality"]["query"]["mean_nll"]))
        small,big=mf["quality"]["common_query"],large["quality"]["common_query"]
        assert small["n"]==big["n"]
        learning_curve.append(dict(speaker=dense["speaker"],protected=dense["protected"],level=dense["level"],
                                   exposures=small["n"],both_converged=mf["audit"]["converged"] and large["audit"]["converged"],
                                   twenty_minus_five_hits=big["hits"]-small["hits"],
                                   twenty_minus_five_nll=big["mean_nll"]-small["mean_nll"],
                                   twenty_minus_five_brier=big["mean_brier"]-small["mean_brier"]))
    output["matched_dense_mf"]=matched
    output["learning_curve_common_query"]=learning_curve
    output["matched_ratios"]=dict(all_wall=distribution([row["dense_over_mf_wall_ratio"] for row in matched]),
                                  all_process_wall=distribution([row["dense_over_mf_process_wall_ratio"] for row in matched]),
                                  both_converged_process_wall=distribution([row["dense_over_mf_process_wall_ratio"] for row in matched if row["both_converged"]]),
                                  both_converged_wall=distribution([row["dense_over_mf_wall_ratio"] for row in matched if row["both_converged"]]),
                                  all_rss=distribution([row["dense_over_mf_rss_ratio"] for row in matched]))
    return output


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--result",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args();path=Path(args.result);raw=path.read_bytes()
    if path.suffix==".gz":raw=gzip.decompress(raw)
    result=summarize(json.loads(raw));result["result_sha256"]=hashlib.sha256(raw).hexdigest()
    Path(args.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({key:value for key,value in result.items() if key not in ["matched_dense_mf","learning_curve_common_query"]},indent=2))
