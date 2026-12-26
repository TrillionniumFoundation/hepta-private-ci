"""Recompute evidence summaries without rerunning or changing any candidate."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median


HERE=Path(__file__).resolve().parent
METHODS=["scalar_dual","fast_kkt","slsqp"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    panel=json.loads((HERE/"RESULTS_CPU3.json").read_text())
    original=json.loads((HERE.parent/"rate_floor_edit"/"RESULTS_CPU3.json").read_text())
    cost=json.loads((HERE/"COST_CHECKS.json").read_text())
    rows=panel["rows"]
    assert panel["status"]==cost["status"]=="passed"
    assert [r["design"] for r in rows]==[r["design"] for r in original["rows"]]
    assert len(rows)==20
    for group,root in [("source_sha256",HERE),("dependency_sha256",HERE.parent/"rate_floor_edit"),
                       ("numerical_dependency_sha256",HERE.parent/"continuous_rate")]:
        for name,expected in panel[group].items():
            assert digest(root/name)==expected,(group,name)
    for name,expected in cost["source_sha256"].items():
        assert digest(HERE/name)==expected,name
    ordinary=[r for r in rows if r["design"]["category"]=="ordinary"]
    metrics={}
    for method in METHODS:
        answers=[r["methods"][method] for r in ordinary]
        all_answers=[r["methods"][method] for r in rows]
        metrics[method]=dict(statuses=dict(Counter(a["status"] for a in all_answers)),
            ordinary_medians={key:median(a[key] for a in answers) for key in
                ["seconds","search_seconds","interval_seconds","cpu_seconds","evaluation_attempts",
                 "interval_attempts","problem_setup_seconds","end_to_end_seconds"]},
            ordinary_validation_median=median(r["validation"][method]["seconds"] for r in ordinary),
            all_solver_seconds=sum(a["seconds"] for a in all_answers),
            all_preparation_seconds=sum(a["problem_setup_seconds"] for a in all_answers),
            all_validation_seconds=sum(r["validation"].get(method,{}).get("seconds",0.) for r in rows),
            all_end_to_end_seconds=sum(a["end_to_end_seconds"] for a in all_answers))
        expected={"qualified":16,"maximum_corner":2,"already_feasible":1,"infeasible":1}
        assert metrics[method]["statuses"]==expected
    paired={}
    for baseline in ["scalar_dual","slsqp"]:
        paired[baseline]={}
        for key in ["seconds","search_seconds","interval_seconds","cpu_seconds","end_to_end_seconds"]:
            ratios=[r["methods"]["fast_kkt"][key]/r["methods"][baseline][key] for r in ordinary]
            paired[baseline][key]=dict(median_ratio=median(ratios),faster_count=sum(v<1 for v in ratios),count=len(ratios))
        paired[baseline]["all20_solver_faster_count"]=sum(
            r["methods"]["fast_kkt"]["seconds"]<r["methods"][baseline]["seconds"] for r in rows)
    validations=[v for r in rows for v in r["validation"].values()]
    assert len(validations)==57
    assert all(v.get("higher_order_floor_observed") and v.get("bvp_floor_observed") for v in validations)
    fast=[r["methods"]["fast_kkt"] for r in rows]
    assert all(a.get("multiplier",0)>=0 for a in fast)
    assert all(a.get("gap",0)<=panel["protocol"]["tolerance"] for a in fast)
    quality=dict(maximum_fast_gap=max(a.get("gap",0) for a in fast),
        max_quadratic_difference_to_slsqp=max(abs(r["methods"]["fast_kkt"]["quadratic"]-
            r["methods"]["slsqp"]["quadratic"]) for r in ordinary),
        max_quadratic_difference_to_scalar_dual=max(abs(r["methods"]["fast_kkt"]["quadratic"]-
            r["methods"]["scalar_dual"]["quadratic"]) for r in ordinary),
        continuous_validation_count=len(validations),
        max_log_rate_refinement=max(v["absolute_log_rate_refinement"] for v in validations),
        max_log_rate_bvp_difference=max(v["bvp_log_rate_difference"] for v in validations),
        snapped_cases=[dict(case=r["design"]["name"],coordinates=r["methods"]["fast_kkt"]["snapped_coordinates"])
            for r in ordinary if r["methods"]["fast_kkt"]["snapped_coordinates"]],
        free_coordinate_counts=[len(r["methods"]["fast_kkt"]["free_coordinates"]) for r in ordinary])
    cost_rows=cost["rows"]
    assert len(cost_rows)==24 and all(r["identical_primal_ranges"] for r in cost_rows)
    cost_summary={k:v for k,v in cost.items() if k.startswith("median_")}
    cost_summary.update(pairs=len(cost_rows),distinct_points=len(set(r["case"] for r in cost_rows)),
        median_full_to_primal_cpu_ratio=median(r["measurements"]["full_primal_dual_interval"]["cpu_seconds"]/
            r["measurements"]["minimal_primal_only_interval"]["cpu_seconds"] for r in cost_rows),
        scope="Interval kernels only; setup excluded here. Formal paired panel separately includes common setup, per-problem preparation, search, interval work, and independent validation.")
    report=dict(schema="hepta.hcsn.candidate-then-bound.summary.v1",status="passed",cases=20,
        ordinary_cases=len(ordinary),fresh_executions=60,panel_seconds=panel["seconds"],
        common_operator_setup_seconds=panel["setup_seconds"],methods=metrics,paired_ordinary=paired,
        outer_harness_remainder_seconds=panel["seconds"]-panel["setup_seconds"]-
            sum(m["all_end_to_end_seconds"] for m in metrics.values()),
        quality=quality,interval_cost_ablation=cost_summary,
        limitations=["The candidate uses the same established SLSQP algorithm as the independent reference.",
            "The reference primal interval evaluator also computes gradients. The separate minimal-primal ablation exposes nonzero global-bound overhead.",
            "Fresh ordinary-case timings are single paired runs, not repeated performance distributions; edge cases can be slower.",
            "Global bounds apply to the stored positive-quadrature surrogate; continuum checks are numerical qualifications, not interval integration proofs.",
            "This edits three local neuron parameters to a supplied stationary rate floor; it does not solve network task credit assignment or replace BP training."],
        source_sha256={n:digest(HERE/n) for n in ["RESULTS_CPU3.json","COST_CHECKS.json","summarize.py"]})
    (HERE/"SUMMARY_CPU3.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__=="__main__":
    run()
