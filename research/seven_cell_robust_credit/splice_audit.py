"""Reconcile the matching loss comparison and the actual dynamic interaction on main."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from dec26_audit import HERE,digest,inspect,require,tree
from hour_tip import AREA,parent_of,read
from terminal_audit import NEW as OLD,delta,exact


NEW = "fa24ba17912cf340026b16662e2a3682af198858"


def matches(load):
    base = "belief49_comparison/"
    review = load(base+"review/BELIEF49_BALL_STATIC_REVIEW")
    require(review["passed_static_review"] and review["coordinates"]==49 and review["target_rows"]==7)
    require(review["protection_rows"]==1379 and not review["execution_results_reviewed"])
    fail = load(base+"unconstrained/FULL_TRAIN_FAILURE_v1")
    require(fail["exit_code"]!=0 and fail["candidate_changes"]==fail["model_forwards"]==fail["heldout_reads"]==0)
    ball = load(base+"ball/solve_v1/RESULT")
    gap = ball["Adam_minus_Direct_stored_objective"]
    require(gap>0 and abs(gap-ball["quadratic_distance_identity_term"]-
                          ball["normal_equation_cross_term_including_active_multiplier"])<1e-14)
    rows = {}
    for mode,v in (("unconstrained","2"),("ball","1")):
        obj = load(base+mode+"/full_train_v"+v+"/QUALITY_SUMMARY")
        require(obj["completed"] and obj["all128_baseline_PMFS_exactly_replayed"])
        require(obj["heldout_reads"]==obj["new_training_steps"]==0 and not obj["production_adoption"])
        require(obj["rejected_endpoints_unchanged"] and obj["cached_vs_complete_Actor_gate_counts_equal"])
        n = obj["counts"]
        require(n["complete_world_PMFs"]==384 and n["complete_Actor_calls"]==(4181 if v=="2" else 4188))
        for name,arm in obj["arms"].items():
            if name=="E6":
                continue
            status = arm["endpoint_budget"]
            require(not status["proposal_post_gate_passed"] and status["within_L2_one"]==(mode=="ball"))
            d = arm["improvement_vs_E6"]
            require(abs(d["mean"]+d["risk_reduction"]/4+d["calls_reduction"]/100-d["J"])<1e-15)
            require(d["mean"]<0 and d["J"]<0)
            rows[name] = [arm["target_action_failures"],arm["protection_action_failures"],d["J"]]
    fit = load("full_mlp_baseline/train_v1/RESULT")
    obs = load("full_mlp_baseline/actual_v1/RESULT")
    label = "full_mlp_adam_1024"
    result = fit["methods"][label]
    require(result["changed_F64_words"]==4324 and result["projection_steps"]==940)
    require(result["final_objective"]["total"]<fit["initial_objective"])
    require(obs["frozen_endpoint_unchanged"] and obs["all128_baseline_PMFS_exactly_replayed"])
    require(obs["counts"]["complete_Actor_calls"]==2830 and obs["counts"]["complete_world_PMFs"]==256)
    arm = obs["arms"][label]
    require(arm["target_action_failures"]==0 and arm["protection_action_failures"]==21)
    require(arm["endpoint_budget"]["within_L2_one"] and not arm["post_gate_passed"])
    v = delta(arm["improvement_vs_E6"])
    require(all(z<0 for z in v))
    rows[label] = [0,21,float(v[-1])]
    return dict(discarded_preflight=1,loss_gap=gap,rows=rows,initial=fit["initial_objective"],
                final=result["final_objective"]["total"])


def interactions(load):
    c = load("composition_counterexample/RESULT")
    p = load("composition_counterexample/POSTHOC_SUMMARY")
    m = json.loads((HERE/"splice_train.json").read_bytes())
    require(p["source_RESULT_sha256"]==m["prior"]["evaluated_v1/RESULT.public.json"])
    require(c["execution_completed"] and c["source_and_reference_validation_passed"])
    require(not c["production_adoption"] and c["new_holdout_reads"]==0)
    require(c["changed_F64_words"]=={"B17":17,"Q46":46,"composed":63})
    norms = c["stored_delta_L2_squared"]
    require(F(norms["composed"])==F(norms["Q46"])+F(norms["B17"])<1)
    changes = c["actual_action_changes"]
    count = Counter((x["parent"]>=4,x["candidate"]>=4) for x in changes)
    require(len({x["feature_ref"] for x in changes})==len(changes)==34)
    require(count==Counter({(True,True):7,(False,True):22,(True,False):5}))
    require(sum(row["candidate_reached"] for row in changes)==33 and all(x["parent_reached"] for x in changes))
    require(len(c["new_candidate_states"])==9 and len(c["removed_parent_states"])==36)
    require(len(c["unexpected_action_changes"])==26 and not c["missing_or_different_expected_changes"])
    require(len(c["worlds_with_nonzero_joint_PMF_interaction"])==23 and
            len(c["worlds_with_any_composed_metric_regression"])==8)
    require(c["counts"]["complete_Actor_calls"]==2790 and c["counts"]["complete_world_PMFs"]==256)
    x = {k:F(z) for k,z in c["factorial_metric_interaction"].items()}
    require(x["J"]==x["mean"]-x["risk"]/4-x["calls"]/100<0)
    q = delta(load("finite_planning/target46_actual/INDEPENDENT_ATTAINMENT_REVIEW")["pooled_improvements"])
    b = delta(load("belief_readout/diagnostic_v1/RESULT")["arms"]["analytic_terminal"]["improvement"])
    names = ("mean","risk_reduction","calls_reduction","J")
    base = tuple(u+v for u,v in zip(q,b,strict=True))
    effect = (x["mean"],-x["risk"],-x["calls"],x["J"])
    require([float(u+v) for u,v in zip(base,effect,strict=True)]==
            [c["improvements_display"]["composed"][k] for k in names])
    require(all(F(m["exact_interval_gain"][k])==v for k,v in zip(names,base,strict=True)))
    for arm,values in c["metrics_display"].items():
        require(m["measures"][arm]["metrics"]==values)
    return dict(extra=26,bad_worlds=8,cross_worlds=23,interaction={k:float(v) for k,v in x.items()},
                rechecked=4,orthogonal_l2_squared=float(F(norms["composed"])))


def report(repo):
    prior = json.loads((HERE/"terminal_audit.json").read_bytes())
    require(prior["main"]==OLD and parent_of(repo,NEW)==OLD)
    a,old = tree(repo,OLD)
    b,current = tree(repo,NEW)
    require(old==prior["manifest"] and a.keys()<=b.keys())
    changed = {k.decode():[v[1].decode()] for k,v in b.items() if a.get(k)!=v}
    replaced = [k for k in changed if k.encode() in a]
    require(len(changed)==49 and len(replaced)==2 and all(k.startswith(AREA) for k in changed))
    partial = inspect(repo,changed)
    whole = inspect(repo,{k.decode():[v[1].decode()] for k,v in b.items()},True)
    removed = sum(len(read(repo,a[k.encode()][1])) for k in replaced)
    require(whole["path_bytes"]==prior["all_main"]["path_bytes"]+partial["path_bytes"]-removed)
    def load(key):
        return json.loads(read(repo,b[(AREA+key+".public.json").encode()][1]))
    return dict(main=NEW,manifest=current,parent=OLD,all_main=whole,changed=partial,source=digest(Path(__file__)),
                matched=matches(load),composition=interactions(load))


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
