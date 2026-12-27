"""Recompute public nine-arm arithmetic at d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa. Read-only."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

INPUTS = [["research/wsp_continuation_20261226_29b5/nine_readout/EXECUTION.public.json","740cf27f1e4f8f47134e7238fa2a65cfb7eaf8c4900b7323f488ebd1d3f9eed6"],["research/wsp_continuation_20261226_29b5/nine_readout/NINE_RESULT_SUMMARY.public.json","e36c5b7c145af98c3fc700fd5fe940856f2d8275f0112aff72f13ecec0671b9c"],["research/wsp_continuation_20261226_29b5/nine_readout/PAIRED_STATISTICS.json","3db41c81437f315226a2c7692ca66ce13d50fbff3f0852d24debc95fefcc800e"],["research/wsp_continuation_20261226_29b5/soft_objective/RESULT.public.json","f74ac1fcc92d1b9b4f0ff9eeb8bce14f4681dbfa48ca770bf23ac207c8673288"]]
FIELDS = ("mean","risk","calls","J")


def require(ok,key):
    if not ok:
        raise ValueError(key)


def interval(a):
    lo,hi = map(F,a)
    require(lo<=hi,"ordered ends")
    return lo,hi


def diff(a,b):
    return a[0]-b[1],a[1]-b[0]


def check(experiment,report,paired,gap):
    counts = experiment["counts"]
    arms = report["all_pooled_arms"]
    value = {(r["law"],r["label"]):{k:interval(r[k]) for k in FIELDS} for r in arms}
    names = sorted({k for _,k in value})
    require(len(value)==len(arms)==18 and len(names)==9,"arms")
    n = sum(counts[k+"_full_Actor_predict_returns"] for k in names)
    require(n==counts["policy_callback_returns"]==counts["unique_model_physical_actions"] and
            all(counts[k+"_full_Actor_predict_attempts"]==counts[k+"_full_Actor_predict_returns"]
                for k in names),"operations")
    samples = counts["fresh_worlds_complete"]
    require(samples==2*counts["paired_statistics_updates"] and
            18*samples==counts["complete_conditional_PMFs"]==counts["conditional_PMF_attempts"],"worlds")
    for r in value.values():
        for i in (0,1):
            require(r["J"][i]==r["mean"][i]-r["risk"][1-i]/4-r["calls"][1-i]/100,"J")
    verified = 0
    for row in report["empirical_baseline_comparisons"]+report["empirical_selected_pair_comparisons"]:
        if row["cohort"]!="pooled":
            continue
        x,y = (value[row["law"],row[m]] for m in ("candidate","parent"))
        for k in FIELDS:
            a,b = (x[k],y[k]) if k in ("mean","J") else (y[k],x[k])
            observed = interval(row["improvement_intervals"][k])
            raw = diff(a,b)
            require(raw[0]<=observed[0]<=observed[1]<=raw[1],"pooled")
            verified += 1
    rows = paired["summaries"]
    keys = {(s["law"],s["cohort"],s["candidate"],s["parent"]) for s in rows}
    pairs = {(x,y) for _,_,x,y in keys}
    require(len(pairs)==36 and keys=={(law,c,x,y) for x,y in pairs
                                      for law in ("learned","independent") for c in ("iid","ood","pooled")}
            and len(keys)==len(rows)==216,"contrast set")
    require(all(s["independent_observations"]==512 and not s["finite_sample_inequalities_pass"]
                for s in rows) and report["strict_quality_passes"]==0,"joint")
    nonnegative = {k:sum(F(s["lower_bounds"][k])>=0 for s in rows) for k in FIELDS}
    best = {k:float(max(F(s["lower_bounds"][k]) for s in rows)) for k in FIELDS}
    direct = gap["methods"]["direct_ball"]
    baseline = gap["methods"]["projected_adam_1024"]
    rho = F(direct["PSD_lower_bound_used_exact"])
    require(rho==F(1,2**20),"regularizer")
    for m in (direct,baseline):
        t = F(m["norm_squared_exact"])
        require(0<=t<=1 and F(m["objective_exact"])==
                F(m["target_MSE_exact"])+F(m["protection_MSE_exact"])+rho*t,"loss")
    multiplier = F(direct["nonnegative_multiplier_exact"])
    error = F(direct["stationarity_squared_exact"])
    cap = multiplier*(1-F(direct["norm_squared_exact"]))+error/(rho+multiplier)
    require(multiplier>=0 and error>=0 and cap==F(direct["global_suboptimality_upper_exact"])
            ==F(direct["global_unit_ball_primal_upper_exact"])-F(direct["global_unit_ball_dual_lower_exact"])
            and 0<=cap<F("5.52e-16"),"gap")
    adam = F(baseline["objective_exact"])-F(direct["objective_exact"])
    require(adam==F(gap["Adam_minus_Direct_objective_exact"]) and adam>0,"same proxy")
    estimates = {}
    for law in ("learned","independent"):
        estimates[law] = {k:float(diff(value[law,k]["J"],value[law,"e6"]["J"])[0]) for k in names if k!="e6"}
    return dict(actors=n,worlds=samples,pmfs=samples*18,pooled_J=len(value),
                pooled_deltas=verified,comparisons=len(keys),nonnegative=nonnegative,best_lower=best,
                soft_gap=str(cap),adam_excess=str(adam),protected_changes_reported=gap["reported_direct_protected_action_failures"],
                descriptive_J_lower=estimates)


def run(read):
    datasets = []
    for path,pin in INPUTS:
        raw = read(path)
        require(sha256(raw).hexdigest()==pin,"version")
        datasets.append(json.loads(raw))
    return check(*datasets)


if __name__=="__main__":
    v = run(lambda name:(Path(sys.argv[1])/name).read_bytes())
    print(json.dumps(v,sort_keys=True,separators=(",",":")))
