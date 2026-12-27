"""Account for the new main tree, reported training geometry and nine-arm family separately."""
from collections import Counter
from fractions import Fraction as F
import json
from math import factorial
from pathlib import Path
import sys

from dec26_audit import HERE,digest,inspect,require,tree
from hour_tip import AREA,parent_of,read
from splice_audit import NEW as OLD

NEW = "d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa"


def training(load):
    l = load("joint_repair/l1_v1/evaluated_v1/RESULT")
    q = load("joint_repair/qp_v1/evaluated_v1/RESULT")
    lp,qp = l["LP"],q["stored_admission"]
    a = F(lp["stored_total_L2_squared"])
    b = F(qp["stored_total_norm_squared"])
    fixed = F(qp["fixed_B17_norm_squared"])
    require(a==fixed+F(lp["stored_Q_L2_squared"]) and b==fixed+F(qp["stored_Q_norm_squared"]))
    require(a>1>b and not lp["within_original_total_budget"] and not l["actual_validation_performed"])
    require(qp["changed_Q_F64_words"]==147 and qp["changed_total_F64_words"]==164)
    require(q["actual_validation_performed"] and q["actual_policy_realizes_reference"])
    require(q["counts"]["complete_world_PMFs"]==128 and q["world_PMF_mismatches"]==[])
    require(qp["exact_stored_affine_action_violations"]==[]
            and qp["exact_planning_reserve_violation_count"]==22)
    result = load("soft_objective/RESULT")
    direct = result["methods"]["direct_ball"]
    adm = result["methods"]["projected_adam_1024"]
    for v in (direct,adm):
        sq = F(v["norm_squared_exact"])
        require(0<=sq<=1 and v["stored_unit_ball_admitted"])
        require(F(v["objective_exact"])==F(v["protection_MSE_exact"])+F(v["target_MSE_exact"])+sq/2**20)
    adv = F(adm["objective_exact"])-F(direct["objective_exact"])
    require(adv==F(result["Adam_minus_Direct_objective_exact"])>0)
    lo = F(direct["global_unit_ball_dual_lower_exact"])
    hi = F(direct["global_unit_ball_primal_upper_exact"])
    require(hi==F(direct["objective_exact"]) and 0<=hi-lo<F("5.52e-16"))
    require(hi-lo==F(direct["global_suboptimality_upper_exact"]))
    require(result["reported_direct_protected_action_failures"]==17)
    return dict(lp_norm2=float(a),qp_norm2=float(b),reserve_violations=22,
                actual_train=q["improvements_vs_E6_display"],gap=float(hi-lo),
                objective_advantage=float(adv),changed_protected=17)


def nine(load):
    ex = load("nine_readout/EXECUTION")
    report = load("nine_readout/NINE_RESULT_SUMMARY")
    chk = load("nine_readout/review/RESULT")
    require(ex["candidate_frozen_unix_ns"]<ex["holdout_started_unix_ns"] and ex["passed"])
    require(ex["pairs"]==512 and ex["worlds"]==1024 and len(ex["policies"])==9)
    require(ex["complete_conditional_PMFs"]==1024*18 and ex["model_updates"]==0)
    require(chk["passed"] and chk["coordinates_recomputed"]==109080 and
            chk["summary_bounds_verified"]==864 and not chk["full_world_execution_replayed"])
    require(report["summaries"]==216 and report["strict_quality_passes"]==0)
    require(report["original_experiment"]["Actor_calls"]==68515)
    seen = set()
    counts = Counter()
    gains = {}
    for row in report["empirical_baseline_comparisons"]:
        key = row["law"],row["cohort"],row["candidate"]
        require(key not in seen and row["parent"]=="e6")
        seen.add(key)
        v = {k:tuple(map(F,x)) for k,x in row["improvement_intervals"].items()}
        for k,(a,b) in v.items():
            require(a<=b and b-a<F("1e-10"))
            require(list(map(float,(a,b)))==row["display"][k])
        j = [v["mean"][t]+v["risk"][t]/4+v["calls"][t]/100 for t in (0,1)]
        require(max(j[0],v["J"][0])<=min(j[1],v["J"][1]))
        empirical = min(v[k][0] for k in ("mean","risk","calls"))>=0 and v["J"][0]>0
        require(empirical==row["empirical_joint_pass"])
        counts[key[2]] += int(empirical)
        if key[1]=="pooled":
            gains[key[0]+"/"+key[2]] = float(v["J"][0])
    require(len(seen)==48 and sum(counts.values())==22)
    flip = report["analytic_terminal_postchecks"]
    require(flip["independent_negative_mean_worlds"]==flip["independent_FOSD_failures"]==16)
    require(flip["learned_FOSD_failures"]==0)
    return dict(empirical=counts,strict=0,groups=216,pooled_j=gains,
                weights={k:v["sha256"] for k,v in ex["policies"].items()},
                analytic=flip)


def errors(load):
    entry = load("nine_readout/PRE_DATA_ERROR_LEDGER")
    family = entry["new_family"]
    def inverse(b):
        return 1/sum(F(b)**k/factorial(k) for k in range(65))
    check_old = F()
    for v in entry["old_families"]:
        low = sum(F(v["B"])**k/factorial(k) for k in range(v["exp_lower_terms_through"]+1))
        require(low==F(v["exp_lower"]) and 2*v["family"]/low==F(v["error_upper"]))
        check_old += F(v["error_upper"])
    require(check_old==F(entry["old_sum"]))
    require(family["B"]==20 and family["K"]==109080 and family["exp_lower_terms_through"]==64)
    require(family["K"]==36*2*sum(family["coordinate_counts_per_comparison_per_law"].values()))
    # The historical coordinates cover two directions. Pairlog uses a one-sided test.
    add = 2*family["K"]*inverse(20)
    require(add==F(family["error_upper"]))
    old = F(entry["old_sum"])+F(entry["structural_countable_envelope"])+add
    require(old==F(entry["total_error_upper"]))
    trials = json.loads((HERE/"pairlog_result.json").read_bytes())
    worst = [min(x for law in t["cert"].values() for g in law["groups"].values()
                 for x in g["log_lower"]) for t in trials["prefixes"]]
    require(max(worst[:-1])<6*10**8 and worst[-1]>11*10**8)
    grid = {}
    for b in (6,10,11):
        extra = 18*inverse(b)
        grid[b] = dict(added_upper=float(extra),combined_upper=float(old+extra),
                       below_05=old+extra<F(1,20))
    require(not grid[6]["below_05"] and grid[10]["below_05"])
    return dict(prior=float(old),observed=worst,scale=10**8,thresholds=grid,
                registered_threshold=6,retrospective_only=[10,11])


def report(repo):
    prior = json.loads((HERE/"splice_audit.json").read_bytes())
    require(prior["main"]==OLD and parent_of(repo,NEW)==OLD)
    left,old = tree(repo,OLD)
    right,current = tree(repo,NEW)
    require(old==prior["manifest"] and left.keys()<=right.keys())
    changed = {k.decode():[v[1].decode()] for k,v in right.items() if left.get(k)!=v}
    replaced = [k for k in changed if k.encode() in left]
    require(len(changed)==92 and len(replaced)==3 and all(k.startswith(AREA) for k in changed))
    partial = inspect(repo,changed)
    whole = inspect(repo,{k.decode():[v[1].decode()] for k,v in right.items()},True)
    removed = sum(len(read(repo,left[k.encode()][1])) for k in replaced)
    require(whole["path_bytes"]==prior["all_main"]["path_bytes"]+partial["path_bytes"]-removed)
    def load(key):
        return json.loads(read(repo,right[(AREA+key+".public.json").encode()][1]))
    lay = load("laya_f32_input_freeze/EXACT_FACTOR_RANKS")
    ranks = {k:[v[tag]["rank"] for tag in ("parent_ideal_BA","candidate_ideal_BA",
                                            "actual_job_ideal_BA_difference")] for k,v in lay["layers"].items()}
    require(ranks["scorer.1"]==[2,2,4] and ranks["act_head.2"]==[0,1,1])
    return dict(main=NEW,manifest=current,parent=OLD,all_main=whole,changed=partial,source=digest(Path(__file__)),
                training=training(load),nine=nine(load),family=errors(load),reported_ranks=ranks)


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
