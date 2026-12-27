"""Audit disclosed arithmetical identities on the fixed E6 TRAIN and historical Laya receipts."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from dec26_audit import HERE,digest,inspect,require,tree
from guard_cost import NEW as OLD
from hour_tip import AREA,parent_of,read


NEW = "9dff540f8837b3dfe08f7def9da1c8a3614a04a1"


def exact(row):
    v = F(row["exact"])
    require(float(v)==row["display"])
    return v


def delta(row):
    m,r,n,j = [exact(row[k]) for k in ("mean","risk_reduction","calls_reduction","j" if "j" in row else "J")]
    require(m+r/4+n/100==j)
    return m,r,n,j


def attainment(prior,direct,audit):
    require(audit["passed"] and not direct["coverage_or_quality_adoption"])
    require(direct["changed_f64_words"]==46 and audit["changed_worlds"]==direct["changed_worlds"]==["0000"])
    require(audit["candidate_joint_unchanged_worlds"]==127 and audit["worlds_checked"]==128)
    require(audit["target_joint_exactly_equals_certified_constrained_optimum"] and
            direct["exact_target_joint_distribution_equal"] and F(audit["exact_target_objective_gap"])==
            F(direct["exact_objective_gap_to_constrained_reference"])==0)
    require(prior["private_evidence"]==direct["inputs"]["exact_constrained_reference"])
    for k,h in zip(("calls","j","mean","risk"),("calls","J","mean","CVaR95_loss"),strict=True):
        require(exact(direct["target_candidate_metrics"][k])==F(prior["selected"][h]))
    t = delta(audit["target_improvements"])
    p = delta(audit["pooled_improvements"])
    require(t==delta(direct["target_improvements"]) and p==delta(direct["pooled_128_train_improvements"]))
    require(128*p[0]==t[0] and 128*p[2]==t[2] and p[1]==0<t[1] and 128*p[-1]==t[-1]-t[1]/4)
    return dict(target=[float(v) for v in t],pooled=[float(v) for v in p],
                excess_if_averaged=str(t[1]/512),gap="0",unchanged=127)


def terminal(probe,actual,audit):
    require(probe["heldout_reads"]==actual["heldout_reads"]==0 and actual["new_worlds"]==0)
    require(actual["passed"] and audit["passed"] and not actual["production_adoption"])
    require(probe["counts"]["complete_Actor_calls"]==5562 and actual["counts"]["complete_Actor_calls"]==2772)
    require(actual["TRAIN_PMF"]==audit["actual_pmf"] and
            actual["candidate_checkpoint"]==audit["candidate_checkpoint"] and
            actual["candidate_canonical_json_sha256"]==audit["candidate_canonical_sha256"])
    require(audit["exact_Bayes_terminal_joint_matches"]==audit["unchanged_calls_marginals"]==
            audit["own_law_FOSD_worlds"]==audit["worlds_checked"]==128 and actual["original_stopping_decisions_preserved"])
    require(audit["eligible_coordinates"]==49 and audit["changed_f64_words"]==actual["changed_f64_words"]==17)
    require(audit["protected_continuation_rows"]+audit["terminal_rows"]==audit["reached_rows"]==1386)
    require(audit["terminal_rows"]==probe["terminal_parent_states"]==500 and
            probe["wrong_terminal_side_states"]==actual["changed_state_count"]==audit["wrong_parent_terminal_sides"]==7)
    require(probe["analytic_bank_saved_law_side_disagreements"]==0 and
            F(probe["analytic_bank_saved_law_max_abs_error"])==F(3,2**53))
    result = {}
    for label,row in probe["arms"].items():
        m,v,n,j = [exact(row["metrics"][k]) for k in ("mean","risk","calls","J")]
        require(j==m-v/4-n/100)
        parent = probe["arms"]["E6"]["metrics"]
        diff = delta(row["improvement"])
        require(diff==(m-exact(parent["mean"]),exact(parent["risk"])-v,exact(parent["calls"])-n,j-exact(parent["J"])))
        result[label] = [float(x) for x in diff]
    require(result["analytic_terminal"]==[audit["pooled_improvements"][k] for k in
            ("mean","risk_reduction","calls_reduction","J")] and
            audit["pooled_improvements"]==actual["improvements_display"])
    require(result["analytic_full"][1]<0 and result["analytic_full"][2]<0<result["analytic_full"][3])
    return dict(changed=7,protected=886,improvements=result)


def laya(saved,review,monitor):
    require(saved["passed"] and review["passed"] and review["same_data_and_bounded_calibration_budget"])
    require(review["unique_same_input_PRICE_rows"]==32 and review["ACT_unique_rows"]==40)
    require(review["PRICE_steps"]==64 and review["ACT_steps"]==80 and review["stored_trainable_factors"]==2379)
    require(not saved["lineage"]["completed_jobs_are_cumulative_updates"] and saved["lineage"]["artifact_generation"]==3)
    require(saved["new_independent_rows"]==saved["new_model_forwards"]==saved["new_training_steps"]==0)
    metrics = saved["metrics_on_same_32_seen_TRAIN_rows"]
    gains = {}
    for tag,expected in (("raw","raw_brier_gain"),("calibrated","matched_calibration_brier_gain")):
        a,b = (metrics[tag+"_"+v] for v in ("parent","child"))
        gain = F(str(a["mean_brier"]))-F(str(b["mean_brier"]))
        require(abs(gain-F(str(review[expected])))<F(1,10**15) and gain>0 and a["hits"]==b["hits"])
        gains[tag] = float(gain)
    paired = saved["paired_comparisons"]["calibrated_child_minus_calibrated_parent"]
    require((paired["brier_improved_rows"],paired["brier_worsened_rows"])==(13,19))
    ratio = review["matched_calibration_brier_gain"]/review["raw_brier_gain"]
    require(abs(ratio-saved["calibrated_to_raw_improvement_ratio"])<1e-12)
    cov = monitor["compatible_closed_coverage"]
    current = monitor["latest_candidate_registration"]
    require(current["future_observations"]==0 and current["state"]=="NO_FORWARD_TRIAL"
            and not current["registration_is_performance_result"] and not cov["model_performance_result"])
    missing = cov["counts"]["CENSORED"]
    seen = cov["counts"]["OBSERVED"]
    require((missing,seen)==(1614,475) and sum(cov["censored_reasons"].values())==missing)
    empty = cov["censored_reasons"]["NO_PREDICTION_IN_FIXED_SLOT"]
    require(sum(cov["no_prediction_dispositions"].values())==empty==1601)
    return dict(matched_share=ratio,mean_gain=gains,improved=13,worsened=19,seen=seen,censored=missing,
                coverage=str(F(seen,seen+missing)),empty=empty,fresh=0)


def report(repo):
    prior = json.loads((HERE/"guard_cost.json").read_bytes())
    require(prior["main"]==OLD and parent_of(repo,NEW)==OLD)
    a,old = tree(repo,OLD)
    b,current = tree(repo,NEW)
    require(old==prior["manifest"] and a.keys()<=b.keys())
    changed = {k.decode():[v[1].decode()] for k,v in b.items() if a.get(k)!=v}
    replaced = [k for k in changed if k.encode() in a]
    require(len(changed)==31 and len(replaced)==2 and all(k.startswith(AREA) for k in changed))
    partial = inspect(repo,changed)
    whole = inspect(repo,{k.decode():[v[1].decode()] for k,v in b.items()},True)
    removed = sum(len(read(repo,a[k.encode()][1])) for k in replaced)
    require(whole["path_bytes"]==prior["all_main"]["path_bytes"]+partial["path_bytes"]-removed)
    def get(name):
        return json.loads(read(repo,b[(AREA+name+".public.json").encode()][1]))
    planning = "finite_planning/"
    belief = "belief_readout/"
    return dict(main=NEW,parent=OLD,manifest=current,all_main=whole,changed=partial,source=digest(Path(__file__)),
                rust=sum(k.endswith(b".rs") for k in b),hia=sum(k.endswith((b".hia",b".hepta")) for k in b),
                q46=attainment(get(planning+"constrained_reference_v2/RESULT"),
                               get(planning+"target46_actual/OPTIMUM_ATTAINMENT"),
                               get(planning+"target46_actual/INDEPENDENT_ATTAINMENT_REVIEW")),
                b17=terminal(get(belief+"diagnostic_v1/RESULT"),get(belief+"safe_readout_actual_v1/RESULT"),
                             get(belief+"BELIEF17_ACTUAL_REVIEW")),
                laya=laya(get("laya_readonly/read_only_replay_v1/RESULT"),get("laya_readonly/INDEPENDENT_REVIEW"),
                          get("POCKET4_EVALUATION_COVERAGE")))


if __name__=="__main__":
    print(json.dumps(report(Path(sys.argv[1])),sort_keys=True,indent=2))
