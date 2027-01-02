"""Exactly two new IDEAL LP attempts on saved affine records; no new features."""
import time
from . import saved_problem as P
from . import exact_lp as L
from . import original_lp_check as O
from . import independent_variant_check as V

def run(raw_inputs,global_deadline,guard,emit,save):
    started=time.monotonic()
    L.need(type(global_deadline) is float and 0<global_deadline-started<=100,"FROZEN_GLOBAL_WORK100")
    counts={"saved_setup_attempts":0,"saved_setup_returned":0,
      "independent_original_domain_attempts":0,"independent_original_domain_returned":0,
      "saved_baseline_KKT_check_attempts":0,"saved_baseline_KKT_check_returned":0,
      "new_LP_call_attempts":0,"new_LP_returned":0,
      "new_variant_check_attempts":0,"new_variant_check_returned":0}
    phases=[]
    def phase_done(name,t,c):
        phases.append({"phase":name,"wall_seconds":time.monotonic()-t,
                       "CPU_seconds":time.process_time()-c,"completed":True})
    setup_deadline=min(global_deadline,started+20)
    emit("SAVED_SETUP_INTENT",{"old_LP_calls":0,"new_LP_attempt_cap":2,"counts":dict(counts)})
    counts["saved_setup_attempts"]+=1
    t,c=time.monotonic(),time.process_time()
    p=P.prepare(raw_inputs,setup_deadline,guard)
    counts["saved_setup_returned"]+=1
    phase_done("saved_affine_decode",t,c)
    save("INPUT_SCOPE.private.json",{
       "schema":"hepta.train30.mirror-release-input-scope.v1","original_input_identities":p["raw_identity"],
       "original379_rows":379,"original30_truth_rows":30,"old48_words":p["old48_words"],
       "old_cost":p["old_cost"],"cost":p["costs"],"parent_budget":4,
       "old_current_a0":p["original_current_a0"],"fixed_start":p["anchor"],
       "fixed_start_source":"original completed IDEAL CHECK point, shared by both new arms",
       "decode_counts":p["counts"],"labels_used":30,"new_labels":0,
       "unused_fields_scope":"Full saved JSON is parsed; arithmetic uses saved affine rows, not feature regeneration.",
       "original_LP_replays":0,"actual_backend_qualified":False})
    t,c=time.monotonic(),time.process_time()
    counts["independent_original_domain_attempts"]+=1
    record_check=V.Check(setup_deadline,guard)
    original_binding=V.verify_original_records(raw_inputs,p,record_check)
    counts["independent_original_domain_returned"]+=1
    save("ORIGINAL_RECORD_BINDING_CHECK.private.json",original_binding)
    phase_done("independent_original_saved_row_binding",t,c)
    emit("BASELINE_SAVED_KKT_RECHECK_INTENT",{"counts":dict(counts),"original_LP_calls":0})
    counts["saved_baseline_KKT_check_attempts"]+=1
    t,c=time.monotonic(),time.process_time()
    base_ar=O.Check(setup_deadline,guard)
    baseline=O.check_result(p["original_rows"],p["original_proposal"],base_ar)
    L.need(baseline["status"]=="EXACT_LP_OPTIMUM_VERIFIED" and
           baseline["all_slacks"]==p["original_saved_slacks"] and
           baseline["dual_upper_bound"]==p["original_upper"],"SAVED_BASELINE_FULL_RECHECK_MATCH")
    counts["saved_baseline_KKT_check_returned"]+=1
    save("BASELINE_SAVED_KKT_RECHECK.private.json",{
       "scope":"New verification of saved original point/dual; no original LP rerun",
       "original_input_identity":p["raw_identity"]["check"],"checked":baseline})
    phase_done("saved_baseline_KKT_recheck",t,c)
    emit("BASELINE_SAVED_KKT_RECHECK_RETURN",{"upper":p["original_upper"],"counts":dict(counts)})
    results={}
    for arm,removed_ids in P.ARMS:
        guard()
        if time.monotonic()>=global_deadline:raise TimeoutError("GLOBAL_WORK_DEADLINE")
        rows,mapping,dropped=P.build_variant(p,arm)
        save(arm+".LP.private.json",{"schema":"hepta.train30.mirror-release-lp-input.v1",
          "arm":arm,"rows":rows,"original_index_map":mapping,"removed_original_indices":dropped,
          "removed_original_row_ids":removed_ids,"anchor":p["anchor"],
          "original30_truths_unchanged":True,"old48_words_unchanged":True,"original_parent_budget":4})
        pre=V.Check(min(global_deadline,time.monotonic()+3),guard)
        V.verify_variant(p["original_rows"],rows,mapping,arm,pre)
        save(arm+".CHANGE_CHECK.private.json",{"status":"EXACT_FROZEN_ROWS_ONLY_REMOVED",
           "original_index_map":mapping,"removed_original_indices":dropped,"counts":dict(pre.counts)})
        counts["new_LP_call_attempts"]+=1
        emit("NEW_LP_CALL_INTENT",{"arm":arm,"counts":dict(counts),
           "intent_is_not_return":"LP_START and proposer counters establish reached target boundaries."})
        ar=L.Arithmetic(min(global_deadline,time.monotonic()+30),guard)
        t,c=time.monotonic(),time.process_time()
        def event(name,payload):
            emit(name,{"arm":arm,**payload})
        try:
            proposal=L.maximize_last(rows,p["anchor"],ar,event)
        except (L.LimitStop,TimeoutError) as exc:
            failure={"arm":arm,"status":"INCOMPLETE_RESOURCE_LIMIT","error_class":type(exc).__name__,
               "message":str(exc),"proposer_counts":dict(ar.counts),"counts":dict(counts),
               "phase_wall_seconds":time.monotonic()-t,"phase_CPU_seconds":time.process_time()-c,
               "no_infeasibility_claim":True}
            save(arm+".INCOMPLETE.private.json",failure);emit("NEW_LP_INCOMPLETE",failure)
            results[arm]=failure
            continue
        counts["new_LP_returned"]+=1
        phase_done(arm+".LP",t,c)
        save(arm+".PROPOSAL.private.json",proposal)
        emit("NEW_LP_RETURN",{"arm":arm,"status":proposal["status"],"counts":dict(counts)})
        L.need(proposal["status"]!="UNBOUNDED_RAY_PROPOSED","UNEXPECTED_RAY_IN_RETAINED_FINITE_HULL")
        counts["new_variant_check_attempts"]+=1
        emit("VARIANT_CHECK_INTENT",{"arm":arm,"counts":dict(counts)})
        t,c=time.monotonic(),time.process_time()
        check=V.Check(min(global_deadline,time.monotonic()+8),guard)
        try:
            checked=V.check_result(p["original_rows"],rows,mapping,arm,proposal,p["original_upper"],check)
        except TimeoutError as exc:
            failure={"arm":arm,"status":"UNCHECKED_RESOURCE_LIMIT","error_class":type(exc).__name__,
              "message":str(exc),"checker_counts":dict(check.counts),"counts":dict(counts),
              "phase_wall_seconds":time.monotonic()-t,"phase_CPU_seconds":time.process_time()-c,
              "no_infeasibility_or_optimality_claim":True}
            save(arm+".UNCHECKED.private.json",failure);emit("VARIANT_UNCHECKED",failure)
            results[arm]=failure
            continue
        counts["new_variant_check_returned"]+=1
        phase_done(arm+".independent_check",t,c)
        save(arm+".CHECK.private.json",checked)
        interpretation=V.interpret(checked)
        save(arm+".INTERPRETATION.private.json",interpretation)
        results[arm]={"status":checked["status"],"primal_lower_bound":checked["primal_lower_bound"],
          "dual_upper_bound":checked["dual_upper_bound"],"interpretation":interpretation,
          "positive_dual_support":checked["positive_dual_support"],
          "negative_original_indices":checked["negative_original_indices"],
          "proposer_counts":dict(ar.counts),"checker_counts":dict(check.counts),
          "pre_call_change_check_counts":dict(pre.counts)}
        emit("VARIANT_CHECK_RETURN",{"arm":arm,"status":checked["status"],"counts":dict(counts)})
    exact=all(results.get(arm,{}).get("status")=="EXACT_LP_OPTIMUM_VERIFIED" for arm,_ in P.ARMS)
    nested=None
    if exact:
        values=tuple(results[arm]["dual_upper_bound"] for arm,_ in P.ARMS)
        nested=p["original_upper"]<=values[0]<=values[1]
        L.need(nested,"EXACT_NESTED_DOMAIN_OPTIMUM_ORDER")
    save("COMPLETED_PHASE_TIMINGS.json",{"completed_phases":phases,
       "incomplete_phase_times_live_in_prefix_files":True,"final_postchecks_not_in_this_measurement":True})
    return {"schema":"hepta.train30.mirror-release.result.v1","counts":counts,"results":results,
      "original_input_identities":p["raw_identity"],"original_IDEAL_upper":p["original_upper"],
      "original_LP_replays":0,"saved_baseline_recheck_counts":dict(base_ar.counts),
      "original_row_binding_counts":dict(record_check.counts),"decoder_counts":p["counts"],
      "all_two_exact_optima_verified":exact,"exact_nested_optimum_order":nested,
      "old48_words_fixed":p["old48_words"],"parent_budget":4,
      "removed_sets":{arm:ids for arm,ids in P.ARMS},"unchanged_truth_rows":30,
      "actual_backend_qualified":False,"actual_correctness_exclusion":None,
      "F32_fields_created":0,"model_encoder_filter_calls":0,"C_score_calls":0,"training_calls":0,
      "RNG_calls":0,"new_labels":0,"heldout_exposed_rows":0,"production_adoption":False,
      "full_trajectory_NDU_evaluated":False,"IIS_or_maximum_correct_subset_solved":False,
      "failure_or_incomplete_is_infeasible":False,"exact_original_domain_feature_generation_recomputed":False,
      "count_scope":"Call intentions and returned targets are separate; target arithmetic counts and durable prefixes remain authoritative lower bounds."}
