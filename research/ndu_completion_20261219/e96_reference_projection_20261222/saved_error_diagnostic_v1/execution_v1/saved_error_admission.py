"""Classify a closed original H and saved parent without upgrading a failed run."""
from saved_error_budget import need
from saved_error_rows import identical

SOURCE_ROOT="/home/qian-qi/.cache/ndu-e96-robust-endpoint-runtime-282018167c22-v2/frozen_v1"
SOURCE_PIN={"bytes":21551,"sha256":"f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed"}
SCIENCE_ROOT="/home/qian-qi/.cache/ndu-e96-robust-endpoint-runtime-282018167c22-v2/science_run_v1"
H_ID="1a2a94d607c-d253-1f273"
H_DIGEST="4b20f2dc23848bbbff787707324a788ac9e4d617c8f604a5dc12d8f5a4319986"
SEEDS=(7103,8207,9301)


def classify(public,parent):
    keys={"job_id","request_digest","exit_code","complete","durable","terminal_confirmed",
          "stdout_eof","stderr_eof"}
    need(type(public) is dict and set(public)==keys
         and public["job_id"]==H_ID and public["request_digest"]==H_DIGEST
         and type(public["exit_code"]) is int
         and all(public[k] is True for k in keys-{"job_id","request_digest","exit_code"}),
         "original_H_must_be_actually_closed_before_any_diagnostic")
    need(type(parent) is dict and type(parent.get("passed")) is bool,"actual_original_parent_result")
    if public["exit_code"]!=0 or parent["passed"] is not True:
        return {"status":"original_outer_failure_not_analyzed","original_H":public,
                "original_parent_passed":parent["passed"],"analysis_admitted":False,
                "first_error":parent.get("first_error"),"errors":parent.get("errors"),
                "original_result_unchanged":True}
    cleanup=parent.get("descendant_cleanup",{})
    need(parent.get("phase")=="science" and type(parent.get("actual_child_exit")) is int
         and parent["actual_child_exit"]==0 and parent.get("output_complete") is True
         and parent.get("timed_out") is False and parent.get("first_error") is None
         and parent.get("errors")==parent.get("io_errors")==[]
         and cleanup.get("complete") is True and cleanup.get("final_waitid")=="ECHILD"
         and cleanup.get("observed")==[]
         and identical(parent.get("identity_before"),parent.get("identity_after"))
         and parent.get("identity_before") is not None and type(parent.get("science")) is dict,
         "all_original_parent_closure_fields_required")
    return {"status":"original_outer_admitted","original_H":public,
            "original_parent_passed":True,"analysis_admitted":True,"original_result_unchanged":True}


def sequence(search,trials):
    need(type(trials) is list and len(trials)<=24 and search["complete"] is True
         and search["failed"] is search["active"] is None and search["cursor"]==24,
         "complete_original_finite_search")
    found=[];accepted={}
    need(set(search["seeds"])=={str(s) for s in SEEDS},"original_three_seed_search")
    for k in range(8):
        for seed in SEEDS:
            slot=search["seeds"][str(seed)]["slots"][k]
            need(type(slot["seed"]) is type(slot["k"]) is int and (slot["seed"],slot["k"])==(seed,k)
                 and type(slot["qualified"]) is type(slot["physical_attempted"]) is bool,
                 "exact_original_slot_order")
            if seed in accepted:
                need(slot["state"]=="not_run_after_first_accept" and slot["physical_attempted"] is False
                     and slot["decision"] is None,"never_analyze_later_unrun_candidates")
            elif slot["physical_attempted"]:
                need(slot["qualified"] is True and len(found)<len(trials),"actual_trial_for_qualified_slot")
                trial=trials[len(found)]
                need((trial["seed"],trial["k"])==(seed,k) and trial["complete"] is True
                     and identical(trial["decision"],slot["decision"]),"same_original_trial_and_decision")
                found.append((seed,k))
                if trial["decision"]["accepted"] is True:accepted[seed]=k
            else:
                need(slot["qualified"] is False and slot["decision"] is None
                     and slot["state"] in ("word_reference_rejected","word_reference_bounds_unresolved"),
                     "unrun_word_rejection_or_unresolved_preserved")
    need(len(found)==len(trials)==search["completed_trials"]==search["physical_attempts"]
         and search["started_seeds"]==sorted(set(seed for seed,k in found)),
         "all_and_only_complete_original_trials")
    for seed in SEEDS:
        item=search["seeds"][str(seed)]
        need(item["selected_k"]==accepted.get(seed) and item["selection_provisional"] is False
             and item["accepted_for_retained_training_domain"] is (seed in accepted),
             "saved_first_feasible_selection_unchanged")
    return {"trial_order":[list(v) for v in found],"selected":{str(s):accepted.get(s) for s in SEEDS},
            "slot_states":{str(s):[v["state"] for v in search["seeds"][str(s)]["slots"]] for s in SEEDS},
            "selection_recomputed_or_changed":False}
