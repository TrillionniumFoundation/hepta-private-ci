"""Independent rational checks on committed aggregates. No source programs imported from the target."""
from fractions import Fraction as F
from hashlib import sha256
import json
import subprocess
import sys
from .verify import require

MAIN = "49b9125c1ada1a8ecf43be6065442b668c28d937"
CREDIT = "23c61a8fc6b443baebf7aae8efa31120beda7ac7"
REL = "research/wsp_continuation_20261225_3b67/"
C = "research/seven_cell_robust_credit/"
SOLVE = "native_lsq159_train_fixed_lambda_recovery_v2/"
CORE = "e6_core_gauge_bridge_v2/q1/"
PLAN = "e6_saved_train_antichain_v1/"


def numerical(cert,comparison):
    z = cert["certificate"]
    require(all(z[k]==v for k,v in comparison["exact_values"].items()),"receipt mismatch")
    slack = F(z["radius"])**2-F(z["actual_norm_squared"])
    tau,g = F(z["common_lambda"]),F(z["matrix_lower_bound"])
    require(slack==F(comparison["radius_squared_slack"])>=0 and tau>=0 and g>0,"feasible")
    upper = slack*tau+F(z["exact_residual_squared"])/(g+tau)
    require(upper==F(z["certified_suboptimality_upper"])>=0,"penalized residual")
    v = cert["result"]
    require(v["actual_native_call_count"]==v["new_fixed_lambda_solves"]==1,"solves")
    require(all(v[k]==0 for k in ("new_model_forwards","new_backward","model_parameter_writes",
                                   "new_teacher_queries","TEST_reads")),"scope")
    return dict(slack=float(slack),bound=float(upper),diagonal=comparison["positive_diagonal_entries"],
                residuals=comparison["residual_coordinates"],quality=cert["quality_evaluated"])


def validate(x):
    v = {k:F(s) for k,s in x.items()}
    require(v["tail_mass_strict"]<=F(1,20)<=v["tail_mass_weak"],"quantile")
    require(v["risk"]==v["eta"]+20*v["hinge"],"CVaR")
    require(v["J"]==v["mean"]-v["risk"]/4-v["calls"]/100,"utility")
    return v


def plans(source,audit):
    old = validate(source["baseline"])
    out = []
    for i,(r,t) in enumerate(zip(source["plans"],audit["ticks"],strict=True)):
        require(i==t["tick"]==r["tick"] and F(r["fixed_eta"])==old["eta"],"tick")
        new = validate(r["metrics"])
        diff = {k:F(s) for k,s in r["actual_changes"].items()}
        require(all(diff[k]==new[k]-old[k] for k in ("mean","calls","risk","J")),"differences")
        v = {k:F(s) for k,s in r["vector_change"].items()}
        require(v["mean"]==diff["mean"]>=0 and v["calls"]==diff["calls"]<=0,"expected metrics")
        lower = v["mean"]-5*v["hinge"]-v["calls"]/100
        require(diff["risk"]<=20*v["hinge"]<=0 and diff["J"]>=lower==F(r["J_lower"])>0,"bound")
        n = t["changed_rows"]
        require(n==sum(t["category_counts"].values())==sum(t["target_counts"].values())==
                sum(t["transition_counts"].values()),"counts")
        out.append(dict(tick=i,changes=n,improvement=float(diff["J"]),lower=float(lower),
                        switches=t["fixed_terminal_switch_rows"],aliases=t["full_table_alias_conflict_groups"],
                        reached_aliases=t["positive_alias_conflict_groups"]))
    require(len(out)==7 and not source["parameter_realizability_verified"],"limits")
    return out


def credits(follow,shift):
    answer = {}
    for k,v in follow["domains"].items():
        for x in v["groups"].values():
            row = x["counts"]
            for z in row.values():
                require(z["correct"]+z["gained"]-z["lost"]==row["issued"]["correct"],"follow")
        a = v["groups"]["all"]
        answer[k] = dict(size=a["n"],counts={j:x["correct"] for j,x in a["counts"].items()},win=a["win"])
    times = {}
    for k,panels in shift["domains"].items():
        times[k] = {}
        for tag,panel in panels.items():
            for g,m in panel["metrics"].items():
                for name,v in m.items():
                    if name=="n":
                        continue
                    require(v["hits"]==m["pair"]["hits"]+v["gained"]-v["lost"],"shift")
                    require(v["different"]>=v["gained"]+v["lost"],"changed")
            m = panel["metrics"]["all"]
            times[k][tag] = dict(win=panel["win"],count=m["n"],scores={j:v["hits"] for j,v in m.items() if j!="n"})
    return dict(transfer=answer,history=times,passed=shift["passed"],independent=follow["independently_curated"])


def run(repo):
    inputs = {}
    def read(path,credit=False):
        rev,prefix = (CREDIT,C) if credit else (MAIN,REL)
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",repo,"cat-file","blob",rev+":"+prefix+path])
        inputs[path] = sha256(raw).hexdigest()
        return json.loads(raw)
    result = numerical(read(SOLVE+"PUBLIC_RESULT.json"),read(SOLVE+"ROOT_SAVED_NUMERIC_AUDIT.json"))
    rec = read(CORE+"RECONSTRUCTION.json")
    require(rec["states"]==554 and rec["torch_parent_action_differences"]==
            rec["numpy_parent_action_differences"]==rec["numpy_parent_output_word_differences"]==0,"reconstruction")
    rows = read(CORE+"DERIVATIVES.json")
    require(len(rows)==24,"derivatives")
    for r in rows:
        require(abs(r["analytic"]-r["central_difference"])==r["abs_error"]<=r["bound"],"derivative")
    pool = read(PLAN+"train_q1/POOLED_REPORT.json")
    action = read(PLAN+"read_only_action_scope_v1/COMPACT_RESULT.json")
    require(inputs[PLAN+"train_q1/POOLED_REPORT.json"]==action["source_report"]["sha256"],"matching snapshot")
    decisions = plans(pool,action)
    data = credits(read("follow_score.json",True),read("shift_score.json",True))
    return dict(main=MAIN,credit=CREDIT,source=inputs,compiled=result,ticks=decisions,transfer=data,
                states=rec["states"],derivatives=len(rows),max_error=max(r["abs_error"] for r in rows),
                new_models=0,new_quality_samples=0)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),indent=2,sort_keys=True,allow_nan=False))
