"""Frozen UJI200 same-root-law assessment using the original exact Fraction gate."""
from fractions import Fraction
from hashlib import sha256
import json
import re
import pen_constrained_backoff as original

PROFILE="UJI2-PEN8-D80-YUP-DRAWN-ARC-V1"
SESSION=re.compile(r"tst_(UJI|UPV)_W([0-9]{1,2})-(01|02)\Z")
ATOMS=(
    ([-5,2],"119967359889133002047987415323700652923298582896",
             "119967359889133002047987415323700652923298587032"),
    ([-5,1],"9847520571412253989342363964672451682879684652",
             "9847520571412253989342363964672451682879684995"))
def need(ok,why):
    if not ok: raise ValueError(why)
def canonical(value): return original.canonical(value)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())

def saved_atoms(quality_raw,result_raw,reconciliation_raw,manifest_raw):
    quality,result,reconciliation,manifest=[json.loads(x) for x in
        (quality_raw,result_raw,reconciliation_raw,manifest_raw)]
    need(quality["quality_passed"] is False and quality["complete_physical_cost_passed"] is None,
         "preserve_original_adverse_quality")
    e=result["exp_work"]
    need(e["completed"] is True and e["first_error"] is None
         and e["reward_moment_exp_started"]==e["reward_moment_exp_returned"]==2
         and e["interval_observed"]==dict(exp_interval_calls=2,exp_nonconstant_terms=96,
             exp_squarings=20,integer_divide_calls=98,interval_add_calls=98,
             interval_multiply_calls=116,ratio_calls=2)
         and e["new_CE_log_calls"]==e["new_host_exp_log_calls"]==0,"two_original_certified_exp_receipts")
    r=reconciliation["reconciliation"]
    need(reconciliation["passed"] is True and reconciliation["first_error"] is None
         and not reconciliation["cleanup_errors"] and not reconciliation["byte_cleanup"]
         and r["reconciled"] is True and r["certified_output_bytes_unchanged"] is True
         and r["original_H_exit_code"]==1 and r["original_quality_passed"] is False
         and r["whole_experiment_accepted"] is False and r["model_calls"]==r["fit_calls"]==r["exp_calls"]==0,
         "accepted_saved_reconciliation_not_old_science_success")
    need(manifest["files"]["QUALITY.json"]==pin(quality_raw)
         and manifest["files"]["RESULT.json"]==pin(result_raw),"original_quality_result_manifest_join")
    need(len(quality["certified_atoms"])==2,"exact_two_saved_atoms")
    lower=[Fraction(1)];upper=[Fraction(1)]
    for item,(argument,lo,hi) in zip(quality["certified_atoms"],ATOMS):
        need(item==dict(argument=argument,interval=dict(denominator_power=160,lo=lo,hi=hi)),
             "original_argument_denominator_and_outward_endpoints")
        lower.append(Fraction(int(lo),1<<160));upper.append(Fraction(int(hi),1<<160))
    return lower,upper

def signed_interval(coeff,lower,upper):
    need(len(coeff)==len(lower)==len(upper)==3,"three_shared_atoms")
    return (sum((c*(a if c>=0 else b) for c,a,b in zip(coeff,lower,upper)),Fraction(0)),
            sum((c*(b if c>=0 else a) for c,a,b in zip(coeff,lower,upper)),Fraction(0)))

def score(predictions,labels,receipt,lower,upper,checkpoint,state):
    need(not state and len(predictions)==len(labels)==len(receipt["identities"])==200
         and receipt["schema"]=="hepta.uji2.pen-domain.v1" and receipt["profile"]==PROFILE,
         "full_fixed_domain_no_success_conditioning")
    need(type(labels) is list and all(type(x) is list and len(x)==2 and
         all(type(y) is int and 0<=y<=9 for y in x) for x in labels),"whole_separate_200_pair_labels")
    need(pin(canonical(labels))["sha256"]==receipt["scoring_sha256"],"original_fixed_labels_pin")
    state.update(complete=False,first_error=None,quality=None,writer_statistics=None,
        arithmetic_work=dict(label_comparisons=0,writer_rows=0,joint_cell_updates=0,
            descriptive_risk_terms=0,descriptive_atom_coefficients=0),
        gate_work=dict(vertex_rows=0,coefficient_terms=0,error_terms=0),
        new_model_calls=0,new_fit_calls=0,new_exp_calls=0,new_log_calls=0,
        physical_price=None,mode_A_cost_dominance=None,independent_generalization_passed=None)
    old,new,groups=[],[],{}
    try:
        for i,(p,truth,ids) in enumerate(zip(predictions,labels,receipt["identities"])):
            checkpoint()
            need(p["index"]==i and p["outcome"] in ("new_left","baseline_fallback")
                and all(type(x) is list and len(x)==2 and
                    all(type(c) is int and 0<=c<=9 for c in x)
                    for x in (p["baseline_classes"],p["selected_classes"]))
                and p["baseline_classes"][1]==p["selected_classes"][1],
                "actual_200_outputs_and_original_right_class")
            if p["outcome"]=="baseline_fallback":
                need(p["baseline_classes"]==p["selected_classes"],"fallback_has_zero_output_difference")
            old.append([int(a!=b) for a,b in zip(p["baseline_classes"],truth)])
            new.append([int(a!=b) for a,b in zip(p["selected_classes"],truth)])
            state["arithmetic_work"]["label_comparisons"]+=4
            need(type(ids) is list and len(ids)==2 and ids[0]["session"]==ids[1]["session"],
                 "original_same_session_pair")
            m=SESSION.fullmatch(ids[0]["session"]);need(m is not None,"official_tst_writer_identity")
            key=(m[1],int(m[2]))
            g=groups.setdefault(key,dict(site=m[1],writer=int(m[2]),rows=[],repetitions={1:0,2:0}))
            g["rows"].append(i);g["repetitions"][int(m[3])]+=1
        need(len(groups)==20 and sum(k[0]=="UJI" for k in groups)==5
             and sum(k[0]=="UPV" for k in groups)==15
             and all(len(g["rows"])==10 and g["repetitions"]=={1:5,2:5} for g in groups.values()),
             "all_twenty_writers_ten_pairs_each")
        quality=original.gate(old,new,lower,upper,checkpoint,state["gate_work"])
        need(state["gate_work"]==dict(vertex_rows=200,coefficient_terms=600,error_terms=400)
             and quality["contexts"]==200 and quality["epsilon"]==Fraction(1,512)
             and quality["per_output_error_support"][1]==0,"original_same_mu_gate_not_separate_worst_laws")
        quality.update(schema="hepta.uji200.fixed48-quality.v1",
            n=200,root_vertices=200,vertex_denominator=102400,
            comparison="actual delivered fixed48 versus its own complete paid original pair",
            original_science_quality_passed=False,physical_cost_in_reward=False,
            mode_A_cost_dominance=None,task_epoch="UJI2_FIXED48_LEFT_MATCHED_RIGHT_ORIGINAL_B_V1")
        writers=[]
        for key,g in sorted(groups.items()):
            checkpoint();rows=g["rows"];state["arithmetic_work"]["writer_rows"]+=1
            before=[0,0];after=[0,0];bc=[0]*4;ac=[0]*4
            improvements=[0,0];harms=[0,0];ties=[0,0]
            atom_delta=[0,0,0]
            for i in rows:
                bc[2*old[i][0]+old[i][1]]+=1;ac[2*new[i][0]+new[i][1]]+=1
                state["arithmetic_work"]["joint_cell_updates"]+=2
                atom_delta[2-sum(new[i])]+=1;atom_delta[2-sum(old[i])]-=1
                for j in range(2):
                    before[j]+=old[i][j];after[j]+=new[i][j]
                    d=new[i][j]-old[i][j]
                    improvements[j]+=int(d<0);harms[j]+=int(d>0);ties[j]+=int(d==0)
                    state["arithmetic_work"]["descriptive_risk_terms"]+=1
            coeff=[Fraction(x,10) for x in atom_delta]
            interval=signed_interval(coeff,lower,upper)
            state["arithmetic_work"]["descriptive_atom_coefficients"]+=3
            writers.append(dict(site=g["site"],writer=g["writer"],rows=rows,
                repetitions=g["repetitions"],pairs=10,baseline_errors=before,selected_errors=after,
                baseline_joint_cells=bc,selected_joint_cells=ac,joint_cell_order=["00","01","10","11"],
                improvements=improvements,harms=harms,ties=ties,
                new_left=sum(predictions[i]["outcome"]=="new_left" for i in rows),
                fallback=sum(predictions[i]["outcome"]=="baseline_fallback" for i in rows),
                optional_attempts=sum(predictions[i]["optional_started"] for i in rows),hard_failures=0,
                original_operation_totals=[sum(predictions[i]["original_used"][j] for i in rows) for j in range(15)],
                original_operation_maxima=[max(predictions[i]["original_used"][j] for i in rows) for j in range(15)],
                extra_operation_totals=[sum(predictions[i]["extra_reserved"][j] for i in rows) for j in range(21)],
                extra_operation_maxima=[max(predictions[i]["extra_reserved"][j] for i in rows) for j in range(21)],
                load_work_totals={k:sum(predictions[i]["load_work"][k] for i in rows)
                    for k in predictions[rows[0]]["load_work"]},
                checkpoint_work_totals={k:sum(predictions[i]["checkpoint_work"][k] for i in rows)
                    for k in predictions[rows[0]]["checkpoint_work"]},
                Owner_elapsed_ns_sum=sum(predictions[i]["Owner_elapsed_ns"] for i in rows),
                physical_price=None,unallocated_outer_work="global source/input/scorer/Epoch/manifest work is additional",
                error_mean_difference=[Fraction(b-a,10) for a,b in zip(before,after)],
                uniform_moment_delta=interval,descriptive_only=True))
        stats=dict(schema="hepta.uji200.writer-statistics.v1",writers=writers,
            clusters=20,pairs_per_cluster=10,descriptive_only=True,
            equal_writer_average_equals_uniform_pair_average=True,
            iid_confidence_interval=None,worst_writer_posthoc_gate=False)
        state.update(quality=quality,writer_statistics=stats,complete=True)
        return quality,stats
    except BaseException as exc:
        state["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000]);raise
