"""Summarize every frozen row, including budget stops and negative outcomes."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean, median


def run():
    here=Path(__file__).resolve().parent
    source=here/"PANEL_CPU3.json"
    panel=json.loads(source.read_text())
    rows=panel["rows"]
    assert len(rows)==48 and panel["status"]=="passed"
    by={(r["n"],r["seed"],r["initialization"],r["method"]):r for r in rows}
    assert len(by)==48
    groups=[]
    pairs=[]
    for n in panel["protocol"]["train_sizes"]:
        for method in panel["protocol"]["methods"]:
            selected=[r for r in rows if r["n"]==n and r["method"]==method]
            groups.append(dict(n=n,method=method,runs=len(selected),
                mean_test_nll=mean(r["test"]["nll"] for r in selected),
                mean_test_brier=mean(r["test"]["brier"] for r in selected),
                mean_parameter_error=mean(r["parameter_error"] for r in selected),
                mean_drift_rmse=mean(r["test"]["drift_rmse"] for r in selected),
                median_training_seconds=median(r["training_seconds"] for r in selected),
                median_training_cpu_seconds=median(r["training_cpu_seconds"] for r in selected),
                mean_training_objective=mean(r["objective"] for r in selected),
                statuses=dict(Counter(r["status"] for r in selected))))
        for seed in panel["protocol"]["seeds"]:
            for initial in [i["name"] for i in panel["protocol"]["initializations"]]:
                a,t,e=[by[(n,seed,initial,m)] for m in panel["protocol"]["methods"]]
                pairs.append(dict(n=n,seed=seed,initialization=initial,
                    ad_to_analytic_wall_ratio=t["training_seconds"]/a["training_seconds"],
                    ad_to_analytic_cpu_ratio=t["training_cpu_seconds"]/a["training_cpu_seconds"],
                    ad_objective_difference=t["objective"]-a["objective"],
                    ad_test_nll_difference=t["test"]["nll"]-a["test"]["nll"],
                    em_to_analytic_wall_ratio=e["training_seconds"]/a["training_seconds"],
                    em_objective_difference=e["objective"]-a["objective"],
                    em_test_nll_difference=e["test"]["nll"]-a["test"]["nll"],
                    em_q_calls_beyond_completed_updates=e["conditional_q_calls"]-sum(u["surrogate_calls"] for u in e["updates"])))
    report=dict(schema="hepta.hcsn.coupled-force.panel-summary.v1",rows=48,paired_designs=16,
        source_sha256={"PANEL_CPU3.json":hashlib.sha256(source.read_bytes()).hexdigest(),
                       "summarize.py":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
        original_rows_preserved=rows[:32]==json.loads((here/"original_snapshot/PANEL_CPU3.json").read_text())["rows"],
        groups=groups,pairs=pairs,execution_failures=sum(r["status"]=="failed" for r in rows),
        statuses=dict(Counter(r["status"] for r in rows)),
        total_training_seconds=sum(r["training_seconds"] for r in rows),
        max_training_seconds=max(r["training_seconds"] for r in rows),
        median_ad_to_analytic_wall_ratio=median(p["ad_to_analytic_wall_ratio"] for p in pairs),
        median_ad_to_analytic_cpu_ratio=median(p["ad_to_analytic_cpu_ratio"] for p in pairs),
        analytic_faster_than_ad_pairs=sum(p["ad_to_analytic_wall_ratio"]>1 for p in pairs),
        max_abs_ad_objective_difference=max(abs(p["ad_objective_difference"]) for p in pairs),
        max_abs_ad_test_nll_difference=max(abs(p["ad_test_nll_difference"]) for p in pairs),
        median_em_to_analytic_wall_ratio=median(p["em_to_analytic_wall_ratio"] for p in pairs),
        em_lower_test_nll_pairs=sum(p["em_test_nll_difference"]<0 for p in pairs),
        em_higher_training_objective_pairs=sum(p["em_objective_difference"]>0 for p in pairs),
        scope="Fixed 5-parameter synthetic force model; CPU3 timings span an interrupted/resumed session.")
    (here/"SUMMARY_CPU3.json").write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("groups","pairs","source_sha256")},indent=2))


if __name__=="__main__":
    run()
