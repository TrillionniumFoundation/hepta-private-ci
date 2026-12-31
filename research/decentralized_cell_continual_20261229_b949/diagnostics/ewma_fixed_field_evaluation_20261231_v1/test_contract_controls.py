"""Four hand controls, independent of every original episode and weight field."""
from copy import deepcopy
from fractions import Fraction
import math

from paired_metrics import predict, summarize, task_budget

def row(seed,mirror,old,new):
    label=mirror
    return dict(split="hand",scenario="static_iid",kind="static",seed=seed,mirror=mirror,
        row_id=2*seed+int(mirror==-1),label=label,observation_input_f64le_sha256=str(seed)+":"+str(mirror),
        fields={name:dict(score=float(score),prediction=predict(float(score)),
                         exact_signed_margin_lower=str(label*score))
                for name,score in (("prior",old),("candidate",new))})

def must_reject(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("Invalid hand contract was accepted")

def run_controls():
    names=[]
    rows=[row(1,1,-1,1),row(1,-1,1,-1),
          row(2,1,1,-1),row(2,-1,-1,-1),
          row(3,1,-1,-1),row(3,-1,1,1),
          row(4,1,1,1),row(4,-1,-1,-1)]
    result=summarize(rows)
    if (result["prior_correct"],result["candidate_correct"],result["old_correct_lost"],
        result["old_errors_repaired"],result["both_correct"],result["both_wrong"],
        result["net_correct"])!=(4,5,1,2,3,2,1):
        raise AssertionError("Independent repair/loss table disagrees")
    if Fraction(result["paired_accuracy_change"]["exact"])!=Fraction(1,8):
        raise AssertionError("Pair weighting differs from equal two-row source pairs")
    if [Fraction(p["pair_accuracy_change"]["exact"]) for p in result["source_pairs"]] != [1,Fraction(-1,2),0,0]:
        raise AssertionError("Source-specific gain was lost")
    names.append("paired_repairs_losses_and_source_gains")
    if predict(0.)!=-1 or predict(-0.)!=-1 or predict(math.nextafter(0.,1.))!=1:
        raise AssertionError("Original zero tie rule changed")
    for bad in (math.inf,-math.inf,math.nan,True,1+0j):
        must_reject(lambda bad=bad:predict(bad))
    names.append("zero_tie_and_nonfinite_score_refusal")
    must_reject(lambda:summarize(rows[:1]))
    duplicate=deepcopy(rows[:2]);duplicate[1]["mirror"]=1
    must_reject(lambda:summarize(duplicate))
    mixed=deepcopy(rows[:2]);mixed[1]["scenario"]="other"
    must_reject(lambda:summarize(mixed))
    drift=deepcopy(rows[:2]);drift[1]["row_id"]+=2
    must_reject(lambda:summarize(drift))
    names.append("incomplete_duplicate_or_mixed_source_pair_refusal")
    baseline={n:{"paired_accuracy_change":{"exact":g}} for n,g in
              (("static_iid","1/20"),("markov_iid","-1/50"),("forced_iid","0"))}
    if not task_budget(baseline)["all_scenarios_pass"]:
        raise AssertionError("Exact historical boundary should be included")
    baseline["markov_iid"]["paired_accuracy_change"]["exact"]="-3/100"
    if task_budget(baseline)["all_scenarios_pass"]:
        raise AssertionError("Unacceptable fixed protected decline passed")
    names.append("exact_descriptive_threshold_boundary")
    return dict(controls=names,passed=len(names),expected=4,
        original_episode_rows_used=0,model_feature_forwards=0,head_readouts=0,solver_calls=0)
