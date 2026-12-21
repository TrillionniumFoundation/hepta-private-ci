"""One existing N2 checkpoint: original-profile Actor, H bridge, two frozen-law DPs."""
from fractions import Fraction as F
from pathlib import Path
import json,math,struct,time,traceback,types
from value_io import need,sha,checked_file,Inputs
from durability import DurableEvidence as Evidence
from actual_actor import load_actor,bind_actor_arrays
from capture_observer import ObservingNumpy
from support_contract import Support,ARMS,LAWS
from contract import KEY,EXPECTED,counts_valid
from n3_binding import bind_candidate,bind_numeric_profile
from n3_bridge import SavedE6Bridge
from saved_value_support import SavedRun,historical_values_only,candidate_paths,original49_predicates
from n3_summary import BASELINES,differences,aggregate
from prefix_cache import PrefixCache,planned_laws

ROW=struct.Struct("<50d")
NON_Q_COLUMNS=(0,4,5)+tuple(range(6,50))
RAW_FIELDS={"q":[0,6],"belief":[6,7],"logit":[7,8],"mass":[8,41],"bank":[41,50]}

def run(np,protocol,protocol_pin,binding,binding_pin,profile_fn,rounding_check,exact_lift,guard_record,denied):
    wall0=time.monotonic();cpu0=time.process_time()
    out=Evidence(protocol["scientific_output_root"],protocol["limits"]["child_output_bytes"],protocol["limits"]["file_bytes"])
    counts={k:0 for k in EXPECTED}
    inp=None;observer=None;profile=None;oldrun=None;active=None;current_forward=None;current_hidden=None
    reports=[];details=[];completed=[];errors=[];partial={};stages=[];upstream=None;completed_body=False;cache=None
    def budget():
        need(time.process_time()<protocol["limits"]["worker_process_cpu_stop_seconds"],"whole scientific CPU stop")
        need(time.monotonic()-wall0<protocol["limits"]["worker_wall_stop_seconds"],"whole worker wall stop")
    def finish_stage(name,c,w,ok):
        stages.append({"name":name,"CPU_seconds":time.process_time()-c,"wall_seconds":time.monotonic()-w,
                       "completed_block":ok,"failure_prefix_in_total_cost":True})
    try:
        need(protocol["scientific_key"]==KEY and binding["worlds"]==177 and binding["states"]==76984,"fixed full support")
        need(protocol["limits"]["Actor_calls"]==9744 and protocol["limits"]["DP_calls"]==45
             and protocol["limits"]["DP_updates"]==20050 and protocol["limits"]["observed_H48_bytes"]==3741696,
             "fixed one-candidate workload")
        out.json("INTENT.json",{"protocol":protocol_pin,"binding":binding_pin,"scientific_calls_before_intent":0,
            "one_candidate_only":True,"old_results_unchanged":True,"H_source":"same original tanh return object"})
        # Observe and bind the actual numerical environment before parsing any model/world input.
        oldrun=SavedRun(protocol,binding,counts)
        profile=profile_fn(np);rounding_check()
        numeric_binding=bind_numeric_profile(profile,oldrun.profile)
        out.json("NUMERIC_PROFILE_BEFORE.json",profile)
        inp=Inputs(binding);support=Support(inp,counts)
        bridge=SavedE6Bridge(protocol,binding,support.cases,profile,counts)
        cache=PrefixCache(protocol,support.cases,bridge,profile,counts)
        model,upstream=bind_candidate(protocol,inp,binding,exact_lift,counts)
        raw_source={n:inp.raw(binding["original_sources"][n]["name"]) for n in ("legacy_task.py","joint_task.py","joint_deploy.py")}
        observer=ObservingNumpy(np,counts);Actor=load_actor(observer,raw_source,counts)
        actor=Actor(model);bind_actor_arrays(np,actor,model,counts);counts["actual_Actor_instances"]=1
        core=types.ModuleType("fixed_original_value_core")
        exec(compile(inp.raw(binding["original_sources"]["frozen_value_core.py"]["name"]),"frozen_value_core.py","exec"),core.__dict__)
        counts["original_exact_value_core_loads"]=1
        rounding_check()
        out.json("INPUT_AND_RUNTIME_QUALIFICATION.json",{"candidate":upstream,"old177":oldrun.meta,
            "actual_profile_binding":numeric_binding,"guard":guard_record,"saved_e6":bridge.meta,
            "all_nonQ_literal_fields_unchanged":True,"old_models_reexecuted":False,
            "same_Actor_source_unmodified":True,"observer_changes_original_tanh_input_or_output":False,
            "observer_source_has_unused_head_function_not_called":True,
            "new_H48_is_current_candidate_actual_body":True,"cached_H48_is_same_N2_v2_capture":True,
            "cached_v2_post_profile_available":False,
            "H49_bias_not_appended":True,"parameter_family":"the sole stored shared Q147 point; fixed B49",
            "N2_exact_fullsafe_failure_retained":True,
            "coordinate_family_search_in_this_experiment":False})
        budget()
        for ordinal,rec in enumerate(support.cases):
            if ordinal<154:continue
            budget();rounding_check()
            active={"ordinal":ordinal,"case_id":rec["case_id"],"phase":"prepare","completed_rows":0}
            raw=support.raw_case(rec);n=rec["states"];masks=np.asarray(raw["masks"],dtype=bool)
            saved=oldrun.case(np,ordinal,rec,raw["masks"])
            e6=bridge.case(ordinal,rec,raw["masks"])
            saved["actions"]["shared_e6"]=e6["actions"];saved["pins"].extend(e6["pins"])
            for law in LAWS:saved["values"][law]["shared_e6"]=e6["values"][law]
            historical=historical_values_only(inp,rec,counts)
            prefix="cases/%03d_%s"%(ordinal,rec["case_id"])
            out.event({"kind":"CASE_BEGIN","ordinal":ordinal,"case_id":rec["case_id"],"states":n,"candidate":protocol["candidate_inputs"]["checkpoint"]})
            if ordinal>=155:
                out.json(prefix+"/SAVED_BASELINE_PINS.json",{"original_outputs":saved["pins"],
                    "original_three_endpoint_models":binding["models"],"old_values_recomputed":False})
            if ordinal==154:
                active["phase"]="reuse_preserved_Actor_and_independent"
                c=time.process_time();w=time.monotonic();block_ok=False
                try:
                    restored=cache.restore_partial(out,rec)
                    fpin,hpin,apin=restored["forward"],restored["H48"],restored["actions_pin"]
                    actions=restored["actions"];active["completed_rows"]=len(actions)
                    need(len(actions)==n and all(type(a) is int and 0<=a<6 and raw["masks"][j][a] for j,a in enumerate(actions)),"preserved legal actual actions")
                    out.json(prefix+"/PRESERVED_ORIGIN.json",{"execution":protocol["prefix_execution_root"],"original_key":cache.worker["scientific_key"],"Actor_and_independent_recomputed":False})
                    block_ok=True
                finally:finish_stage("case_154_preserved_bytes_and_delta_summary",c,w,block_ok)
            else:
                current_forward=prefix+"/candidate_FORWARD.f64le";current_hidden=prefix+"/candidate_H48.f64le"
                out.start(current_forward);out.start(current_hidden)
                c=time.process_time();w=time.monotonic();block_ok=False
                active["phase"]="full_Actor_and_same_call_H48"
                try:
                    for j,state in enumerate(raw["states"]):
                        if j%64==0:
                            budget()
                            out.event({"kind":"ACTOR_BLOCK_BEGIN","case":ordinal,"row_start":j,
                                "row_stop_exclusive":min(j+64,n),"maximum_Actor_calls":min(64,n-j),
                                "Actor_started_before":counts["Actor_started"],"Actor_completed_before":counts["Actor_completed"]})
                        need(counts["Actor_started"]<9744,"no excess full Actor")
                        observer.begin_row({"ordinal":ordinal,"case_id":rec["case_id"],"state_index":j})
                        counts["Actor_started"]+=1
                        pred=actor.predict(raw["public"],state)
                        counts["Actor_returned"]+=1
                        need(set(pred)=={"q","belief","logit","mass","bank"} and len(pred["q"])==6
                             and len(pred["mass"])==33 and len(pred["bank"])==9,"complete original prediction")
                        words=list(pred["q"])+[pred["belief"],pred["logit"]]+list(pred["mass"])+list(pred["bank"])
                        need(len(words)==50 and all(type(x) in (int,float) for x in words),"fifty original numeric words")
                        raw50=ROW.pack(*words)
                        h,(transient_z,hwords)=observer.finish_row()
                        need(len(hwords)==384 and len(transient_z)==384,"complete same-call H48/Z48 observations")
                        out.append(current_forward,raw50);out.append(current_hidden,hwords)
                        counts["Actor_completed"]+=1;counts["observed_H48_rows"]+=1
                        counts["observed_H48_bytes"]+=384;counts["transient_Z48_snapshots_from_completed_rows"]+=1
                        active["completed_rows"]=j+1
                        need(all(math.isfinite(x) for x in words) and words[0]==0 and 0<=words[6]<=1,"finite original score/probability")
                        if (j+1)%64==0 or j+1==n:
                            out.sync(current_forward);out.sync(current_hidden)
                            out.event({"kind":"ACTOR_AND_H_PREFIX_DURABLE","case":ordinal,"completed_rows":j+1,
                                       "Actor_started":counts["Actor_started"],"Actor_completed":counts["Actor_completed"],
                                       "forward_bytes":out.streams[current_forward]["bytes"],
                                       "H48_bytes":out.streams[current_hidden]["bytes"]})
                    fpin=out.finish(current_forward);hpin=out.finish(current_hidden)
                    fraw=(out.root/current_forward).read_bytes();arr=np.frombuffer(fraw,dtype="<f8").reshape(n,50)
                    need(len(fraw)==400*n and hpin["bytes"]==384*n,"complete aligned forward/H axes")
                    mismatch=arr.view("<u8")[:,NON_Q_COLUMNS]!=saved["r3_words"][:,NON_Q_COLUMNS]
                    count=int(np.count_nonzero(mismatch))
                    counts["fixed_nonQ_output_word_comparisons"]+=47*n;counts["fixed_nonQ_output_word_mismatches"]+=count
                    bad_rows,bad_cols=np.nonzero(mismatch)
                    out.json(prefix+"/FIXED_NONQ_WORD_COMPARISON.json",{"compared_words":47*n,"different_words":count,
                        "differences":[[int(i),NON_Q_COLUMNS[int(k)]] for i,k in zip(bad_rows,bad_cols)],
                        "reference":"original completed R3 same numerical profile","all_original_raw_words_retained":True})
                    need(count==0,"candidate non-Q output words exactly equal original completed R3")
                    out.json(prefix+"/FULL_INPUT_IDENTITY.json",bridge.bind_current_inputs(ordinal,hpin,arr))
                    out.event({"kind":"ARGMAX_BEGIN","ordinal":ordinal,"states":n,"maximum_calls":1})
                    counts["actual_argmax_started"]+=1
                    actions_array=np.where(masks,arr[:,:6],-np.inf).argmax(axis=1).astype(np.int64)
                    counts["actual_argmax_completed"]+=1;counts["actual_argmax_rows"]+=n
                    actions=[int(a) for a in actions_array]
                    need(all(raw["masks"][j][a] for j,a in enumerate(actions)),"all candidate actions legal")
                    apin=out.save(prefix+"/candidate_ACTIONS.u8",bytes(actions))
                    out.event({"kind":"ARGMAX_COMPLETE","ordinal":ordinal,"states":n,"actions":apin})
                    out.json(prefix+"/H48_IDENTITY.json",{"case_id":rec["case_id"],"ordinal":ordinal,"states":n,
                        "shape":[n,48],"dtype":"little-endian binary64","state_order":"original raw states list index",
                        "world_input":rec["world"],"candidate":protocol["candidate_inputs"]["checkpoint"],
                        "H48":hpin,"forward50":fpin,"actions":apin,"same_tanh_return_object":True,
                        "additional_body_or_forward_calls":0,"bias_one_appended":False,"transient_Z48_saved":False})
                    block_ok=True
                finally:finish_stage("case_%03d_full_Actor_argmax_H48"%ordinal,c,w,block_ok)
            budget();rounding_check()
            active["phase"]="prepare_missing_original_fixed_laws";laws={}
            for law in planned_laws(ordinal):laws[law]=core.prepare_law(raw["raw_laws"][law],raw["states"],raw["masks"],counts)
            paired={};hist_summary={};valuepins={};active["phase"]="new_missing_candidate_exact_DP"
            if ordinal==154:
                changes=restored["changes"];structural=restored["structural"];paths=restored["paths"]
                paired["independent"]=restored["paired"];valuepins["independent"]=restored["value_pin"]
            else:
                changes={arm:[[i,a,actions[i]] for i,a in enumerate(saved["actions"][arm]) if a!=actions[i]] for arm in BASELINES}
                out.json(prefix+"/ACTION_CHANGES_FROM_SAVED_ENDPOINTS.json",changes)
                structural=support.structural(rec,actions);out.json(prefix+"/STRUCTURAL_DIAGNOSTIC.json",structural)
                paths=candidate_paths(support,rec,laws,actions,counts);out.json(prefix+"/ORIGINAL_PATHS.json",paths)
            for law in planned_laws(ordinal):
                budget();rounding_check();c=time.process_time();w=time.monotonic();block_ok=False
                out.event({"kind":"DP_BEGIN","ordinal":ordinal,"law":law,"states":n,"DP_completed_before":counts["DP_completed"]})
                try:
                    counts["DP_started"]+=1
                    value=core.evaluate(laws[law],actions,counts,45,20050)
                    counts["DP_completed"]+=1
                    valuepins[law]=out.json(prefix+"/candidate_"+law+"_VALUES.json.gz",
                        {"case_id":rec["case_id"],"arm":"N2_existing_stored","law":law,"root":rec["root"],"values_exact":[str(v) for v in value]},True)
                    paired[law]={};deltas={}
                    for arm in BASELINES:
                        paired[law][arm],deltas[arm]=differences(value,saved["values"][law][arm],rec["root"],counts)
                    out.json(prefix+"/candidate_"+law+"_ALL_PAIRED_DELTAS.json.gz",
                             {"case_id":rec["case_id"],"law":law,"root":rec["root"],"delta_order":"original state list","deltas":deltas},True)
                    if historical is not None:
                        hist_summary[law]={}
                        for base,old in historical[law].items():
                            hist_summary[law][base],_=differences(value,old,rec["root"],counts)
                    out.event({"kind":"DP_COMPLETE","ordinal":ordinal,"law":law,"states":n,"value_artifact":valuepins[law],
                               "completed_passes":counts["DP_completed"]})
                    block_ok=True
                finally:finish_stage("case_%03d_%s_DP_storage_comparisons"%(ordinal,law),c,w,block_ok)
                budget()
            detail={"case_id":rec["case_id"],"ordinal":ordinal,"cohort":rec["cohort"],"source_group":rec["source_group"],
                    "stratum":rec["stratum"],"states":n,"root":rec["root"],"forward":fpin,"H48":hpin,"actions":apin,
                    "values":valuepins,"structural":{"counts":structural["counts"],
                    "all_original_structural_predicates":structural["all_original_structural_predicates"]},
                    "paths":paths,"historical_values":hist_summary,"action_change_counts":{a:len(v) for a,v in changes.items()}}
            report={"case_id":rec["case_id"],"paired":paired}
            out.json(prefix+"/CASE_SUMMARY.json",{"paired":report,"detail":detail})
            reports.append(report);details.append(detail);completed.append(rec["case_id"])
            out.event({"kind":"CASE_COMPLETE","ordinal":ordinal,"completed_cases":len(completed),"counts":counts})
            budget();rounding_check()
            del raw,masks,saved,e6,historical,actions,changes,structural,laws,paired,value,deltas
        prefix_reports,prefix_details=cache.complete_summaries()
        reports=prefix_reports+reports;details=prefix_details+details
        completed=[r["case_id"] for r in support.cases[:154]]+completed
        need(len(completed)==177 and completed==[r["case_id"] for r in support.cases],"one complete merged support")
        for ordinal,rec in enumerate(support.cases):
            budget();raw=support.raw_case(rec);name="cases/%03d_%s/candidate_ACTIONS.u8"%(ordinal,rec["case_id"])
            if ordinal<154:action_bytes=cache.read(name)
            else:
                qpin=dict(out.records[name]);qpin["path"]=str(out.root/name);action_bytes=checked_file(qpin)
            actions=list(action_bytes);need(len(actions)==rec["states"],"merged actual action extent")
            counts["merged_policy_action_rows_read"]+=len(actions)
            counts["cached_policy_action_rows_rechecked" if ordinal<155 else "suffix_policy_action_rows_rechecked"]+=len(actions)
            out.json("merged_policy/case_%03d.json"%ordinal,bridge.bind_actions(ordinal,actions,raw["masks"]))
        actual_safety=bridge.finish(out)
        counts_valid(counts)
        summary=aggregate(support.cases,reports);gates=original49_predicates(support,details)
        out.json("ALL_CASE_COMPARISONS.json",reports);out.json("ALL_CASE_DETAILS.json",details)
        out.json("STRATIFIED_VALUE_SUMMARY.json",summary);out.json("ORIGINAL49_PREDICATES_DIAGNOSTIC.json",gates)
        after=profile_fn(np);need(after==profile,"profile unchanged throughout run")
        bind_numeric_profile(after,oldrun.profile);rounding_check();out.json("NUMERIC_PROFILE_AFTER.json",after)
        checked_file(protocol_pin);checked_file(binding_pin);checked_file(binding["bundle"])
        for pin in protocol["source_pins"].values():checked_file(pin)
        for pin in protocol["all_input_pins"]:checked_file(pin)
        for pin in protocol["numeric_dependency_pins"]:checked_file(pin)
        cache.verify_all("after")
        completed_body=True
    except BaseException as e:
        errors.append({"phase":"scientific_body","type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
        if observer is not None and observer.hidden is not None:
            try:out.save("PARTIAL_SAME_CALL_OBSERVED_H48.f64le",observer.hidden.tobytes(order="C"))
            except BaseException as pe:errors.append({"phase":"partial_H_retention","type":type(pe).__name__,"message":str(pe)})
    finally:
        if inp is not None:
            try:inp.close()
            except BaseException as e:errors.append({"phase":"input_close","type":type(e).__name__,"message":str(e)})
        try:
            out.event({"kind":"TERMINAL","completed_body":completed_body,"errors":errors,"denied":list(denied),
                       "completed_cases":len(completed),"counts":counts})
            out.finish("EVENTS.jsonl")
        except BaseException as e:errors.append({"phase":"terminal_event","type":type(e).__name__,"message":str(e)})
        partial=out.close_open()
    ok=completed_body and not errors and not denied and not partial
    result={"schema":"wsp.n2-existing-stored.fixed177.partial-completion.v3","protocol":protocol_pin,
            "scientific_key":KEY,"status":"COMPLETE_N2_FIXED177_PRESERVED_PREFIX_PLUS_SUFFIX_DIAGNOSTIC" if ok else "FAILED_OR_INCOMPLETE_DIAGNOSTIC",
            "scientific_completed":ok,"finalization_complete":not errors and not partial,
            "candidate":protocol["candidate_inputs"]["checkpoint"],"support_cases":177,"support_states":76984,
            "completed_cases":completed,"completed_worlds":len(completed),"counts":counts,"errors":errors,"denied_events":list(denied),"partial_streams":partial,
            "active":active,"fully_completed_artifacts":list(out.records.values()),
            "stage_costs":stages,"worker_cpu_increment_seconds":time.process_time()-cpu0,
            "worker_process_cpu_total_seconds":time.process_time(),"worker_wall_seconds":time.monotonic()-wall0,
            "stage_costs_include_only_blocks_closed_by_finally":True,"parent_wait4_required":True,
            "ENTRY_RESULT_is_independent_watchdog":False,"provider_attestation":False,"candidate_selected_from_report":False,
            "same_call_H48_observed_without_extra_body":True,"raw_forward_layout":{"record_bytes":400,"fields":RAW_FIELDS},
            "H48_layout":{"record_bytes":384,"dtype":"little-endian binary64","bias_one_appended":False},
            "all_cases_already_exposed":True,"Fresh6_read":False,"evaluation_law_claimed_candidate_own":False,
            "old_failed_results_unchanged":True,"N2_exact_fullsafe_failure_retained":True,
            "automatic_retry":False,"new_deployment_admission":False,
            "optimizer_objectives_identical_claimed":False,"equal_generation_CPU_claimed":False,
            "input_candidate_generation_cost_source":protocol["candidate_inputs"]["result"],
            "prefix_inputs":protocol["prefix_inputs"],"prefix_counts":protocol["prefix_expected_counts"],
            "old_v2_scientific_completed":False,"old_v2_unknown_partial_unchanged":True,
            "cached_v2_post_profile_available":False,"new_run_before_after_profile_required":True,
            "cache_byte_verification":cache.stats if cache is not None else None,
            "combined_actual_work_if_complete":{"Actor_calls":76984,"argmax_batches":177,"DP_passes":354,"DP_updates":153968},
            "new_Actor_calls_cap":9744,"new_DP_passes_cap":45,"new_DP_updates_cap":20050,
            "same_existing_point_no_new_selection":True}
    if completed_body:
        result["original49_predicates"]=gates
        result["stratified_summary"]=summary
        result["actual_full_safe_and_numeric_bridge"]=actual_safety
    out.json("RESULT.json",result)
    out.json("OUTPUT_MANIFEST.json",{"files":list(out.records.values()),"manifest_excludes_itself":True,
        "total_recorded_bytes":out.total,"partial_streams":partial})
    return result

