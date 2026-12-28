"""Three original R3 predictions plus three fixed native heads; never run on import."""
import ast, copy, gzip, json, math, struct, sys, time, traceback
from pathlib import Path
from value_io import Inputs, Evidence, need, canonical, sha
from actual_actor import load_actor, bind_actor_arrays
from capture_observer import ObservingNumpy, original_native_head_only, original50_words, exact_array_binding

KEY="wsp601614-fixed177-three-state-h-20261220-v1"
ROWS=(("old33_08_train_07",23,319),("old33_10_train_09",4,311),
      ("exposed128_iid_46",62,991))
ACTIONS=("STOP","WAIT","READ","REPAIR","SUBMIT_0","SUBMIT_1")
MODEL_NAMES=("reference_r3","native_final")
PROFILE_FIELDS=("python","python_executable","numpy","byteorder","pointer_bits",
                "machine","uname","FE_TONEAREST","numpy_core",
                "numerical_libraries","thread_environment")
COMPLETE_DERIVED={
    "R3_complete_Actor_predictions":3,"analytic_represent_calls":3,
    "public43_calls":3,"past_transition33_matmuls":8,
    "future_transition33_matmuls":10,"mass_mask33x3_matmuls":12,
    "confusion2x2_matmuls":1,"Bayes_mass_updates":1,
    "body48x85_matmuls":3,"R3_head4x48_matmuls":3,
    "native_head4x48_matmuls":3,"action_argmax_calls":0,
    "Bellman_rows":0,"DP_calls":0,"optimizer_calls":0,
    "training_steps":0,"candidate_checkpoints":0,
}
COUNTER_NAMES=(
    "R3_predict_started","R3_predict_completed",
    "native_head_only_started","native_head_only_completed",
    "native_head_dot_started","native_head_dot_completed",
    "prior_argmin_started","prior_argmin_completed",
    "prior_linspace_started","prior_linspace_completed",
    "clip_started","clip_completed","exp_started","exp_completed",
    "hidden_tanh_started","hidden_tanh_completed",
    "actual_model_F64_word_bindings","actual_parameter_F64_word_bindings",
    "complete_model_nonQ_bindings","output_F64_word_comparisons",
    "fixed_state_bindings","saved_output_rows_read",
    "original_Actor_AST_loads",
)
EXPECTED_COUNTERS={
    "R3_predict_started":3,"R3_predict_completed":3,
    "native_head_only_started":3,"native_head_only_completed":3,
    "native_head_dot_started":3,"native_head_dot_completed":3,
    "prior_argmin_started":6,"prior_argmin_completed":6,
    "prior_linspace_started":3,"prior_linspace_completed":3,
    "clip_started":6,"clip_completed":6,"exp_started":6,"exp_completed":6,
    "hidden_tanh_started":3,"hidden_tanh_completed":3,
    "actual_model_F64_word_bindings":4324,
    "actual_parameter_F64_word_bindings":196,
    "complete_model_nonQ_bindings":1,
    "output_F64_word_comparisons":300,
    "fixed_state_bindings":3,"saved_output_rows_read":6,
    "original_Actor_AST_loads":1,
}

def read_model(inp,name):
    obj=inp.obj("models/"+name+".json.gz")
    need(obj["schema"]=="joint-policy-v1" and obj["family"]=="renewal"
         and obj["head_dimensions"]==[85,48,4]
         and obj["public_dimensions"]==43 and obj["n_grid"]==31,
         "original analytic 85-to-48-to-4 model")
    need(set(obj["network"])=={"w1","b1","w2","b2"},"complete network namespace")
    return obj

def same_nonQ(models,cost):
    reference=models["reference_r3"]
    altered=copy.deepcopy(models["native_final"])
    altered["network"]["w2"][:3]=copy.deepcopy(reference["network"]["w2"][:3])
    altered["network"]["b2"][:3]=copy.deepcopy(reference["network"]["b2"][:3])
    need(canonical(altered)==canonical(reference),
         "every non-Q model value exactly fixed including body/Belief/analytic law")
    cost["complete_model_nonQ_bindings"]+=1

def original_action_order(raw):
    tree=ast.parse(raw.decode(),filename="original_joint_task.py")
    nodes=[n for n in tree.body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id=="ACTIONS" for t in n.targets)]
    need(len(nodes)==1 and ast.literal_eval(nodes[0].value)==ACTIONS,
         "original first-legal action order is not inferred from a description")

def model_head_arrays(np,model,cost):
    n=model["network"]
    arrays={k:np.asarray(n[k]) for k in ("w2","b2")}
    exact_array_binding(np,arrays["w2"],n["w2"],(4,48),cost,"native W2")
    exact_array_binding(np,arrays["b2"],n["b2"],(4,),cost,"native b2")
    return arrays

def check_profile(actual,historical):
    for name in PROFILE_FIELDS:
        need(actual[name]==historical[name],"original numerical profile field "+name)
    need(actual["limits"]["affinity"]==historical["limits"]["affinity"]==[0],
         "same actually available single CPU0")
    need(actual["limits"]["nice"]==historical["limits"]["nice"]==15,
         "same nice15")
    return {"exactly_matched_fields":list(PROFILE_FIELDS)+["affinity","nice"],
            "new_limits_compared_separately":True,
            "global_FP_or_DAZ_FTZ_equivalence_proved":False,
            "actual_output_words_still_require_independent_match":True}

def saved_row(inp,case,arm,index,n,cost):
    name="saved_forward/"+case+"/"+arm+"_FORWARD.f64le"
    raw=inp.raw(name)
    need(len(raw)==n*400,"complete original saved50 file length")
    word=raw[index*400:(index+1)*400]
    need(len(word)==400,"fixed actual original row slice")
    cost["saved_output_rows_read"]+=1
    return word

def compare_words(actual,expected,label,cost):
    need(len(actual)==len(expected)==400,"complete original50 comparison")
    differences=[]
    for i in range(50):
        a=actual[8*i:8*i+8];b=expected[8*i:8*i+8]
        cost["output_F64_word_comparisons"]+=1
        if a!=b:
            differences.append({"word":i,"actual_le_hex":a.hex(),
                                "original_le_hex":b.hex(),"source":label})
    return differences

def pure_model_fields_for_report():
    return {"body_changed":False,"Belief_changed":False,"analytic_tables_changed":False,
            "model_rewritten":False,"F32_rounding_performed":False,
            "new_checkpoint":False}

def run(protocol):
    wall0=time.monotonic();cpu0=time.process_time()
    need(protocol["scientific_key"]==KEY,"one frozen capture identity")
    need(protocol["frozen_rows"]==[{"case_id":c,"state_index":i,"states":n}
                                  for c,i,n in ROWS],"same three original rows")
    need(protocol["limits"]["R3_complete_Actor_calls"]==3
         and protocol["limits"]["native_head_only_calls"]==3
         and protocol["limits"]["action_argmax_calls"]==0
         and protocol["limits"]["DP_calls"]==0,"explicit new finite numerical scope")
    cost={k:0 for k in COUNTER_NAMES}
    evidence=Evidence(protocol["scientific_output_root"],4194304,4194304)
    inp=None;observer=None;guard_attempts=[];current=None;head_capture={}
    partial_predict=False;row_results=[];all_differences=[];error=None;raw_capture={}
    result={"schema":"wsp.fixed177.three-state-h.result.v1","scientific_key":KEY,
            "physical_venue":protocol["physical_venue"],
            "scientific_completed":False,"bridge_admitted":False,
            "status":"STARTED","model_changes":pure_model_fields_for_report(),
            "original46686_changed":False,"original177_changed":False,
            "old_H_substituted":False,"all_candidate_FP_bound_proved":False,
            "Fresh6_read":False,"new_worlds":0,"two_models":list(MODEL_NAMES),
            "rows":[],"errors":[],"full_damage_coverage_claimed":False,
            "additional_known_damage":{"case_id":"exposed128_iid_46","state_index":447,
                                       "old_action":4,"new_action":1,
                                       "not_evaluated_by_this_capture":True}}
    def tick():
        need(time.process_time()<protocol["limits"]["absolute_process_cpu_stop_seconds"],
             "fixed internal process CPU threshold")
        need(time.monotonic()-wall0<protocol["limits"]["worker_wall_stop_seconds"],
             "fixed internal worker wall threshold")
    def event(kind,**more):
        evidence.event({"kind":kind,"cost":dict(cost),**more})
    try:
        event("INTENT",scope="three original R3 full predictions and three native heads; not yet called")
        inp=Inputs(protocol["inputs"])
        mapping=inp.obj("THREE_STATE_SOURCE_MAPPING.private.json")
        need(mapping["schema"]=="wsp.fixed177.three-state-source-identity-map.v1"
             and mapping["metadata_only"] is True and mapping["old_H_replaced"] is False,
             "already frozen source-only mapping")
        need([(r["case_id"],r["state_index"]) for r in mapping["rows"]]
             ==[(c,i) for c,i,n in ROWS],"fixed mapping row order")
        sources={name:inp.raw("original_source/"+name)
                 for name in ("joint_deploy.py","joint_task.py","legacy_task.py")}
        original_action_order(sources["joint_task.py"])
        models={name:read_model(inp,name) for name in MODEL_NAMES}
        same_nonQ(models,cost)
        historical=inp.obj("ORIGINAL_NUMERIC_PROFILE_BEFORE.json")
        # Native filters and audit are installed before the first NumPy import.
        from capture_guard import limits,runtime_denials_and_inventory,profile
        actual_limits=limits()
        guard,guard_attempts=runtime_denials_and_inventory()
        evidence.json("NATIVE_GUARD.json",guard)
        import numpy as np
        before=profile(np)
        evidence.json("NUMERIC_PROFILE_BEFORE.json",before)
        result["numeric_profile_match"]=check_profile(before,historical)
        tick()
        observer=ObservingNumpy(np,cost)
        Policy=load_actor(observer,sources,cost)
        actor=Policy(models["reference_r3"])
        bind_actor_arrays(np,actor,models["reference_r3"],cost)
        native_network=model_head_arrays(np,models["native_final"],cost)
        event("MODELS_AND_PROFILE_BOUND",actual_limits=actual_limits,
              full_nonQ_values_equal=True)
        for ordinal,(case,index,n) in enumerate(ROWS):
            tick();current={"ordinal":ordinal,"case_id":case,"state_index":index}
            selected=mapping["rows"][ordinal]
            world=inp.obj("worlds/"+case+"/INPUTS.json.gz")
            need(set(world)=={"masks","public","raw_laws","root","states"},
                 "whole original world schema")
            need(len(world["states"])==len(world["masks"])==n,
                 "whole original world count")
            public=world["public"];state=world["states"][index]
            need(public["id"]==selected["public_id"]
                 and canonical(state)==canonical(selected["state"])
                 and world["masks"][index]==selected["mask"],
                 "original fixed public/state/mask words")
            cost["fixed_state_bindings"]+=1
            originals={arm:saved_row(inp,case,arm,index,n,cost) for arm in MODEL_NAMES}
            observer.begin_row(dict(current));head_capture={};partial_predict=True
            event("R3_PREDICT_INTENT",row=current)
            cost["R3_predict_started"]+=1
            pred=actor.predict(public,state)
            cost["R3_predict_completed"]+=1;partial_predict=False
            h,(z_words,h_words)=observer.finish_row()
            raw_capture={"H48":h_words,"Z48":z_words}
            need(all(math.isfinite(v) and -1<=v<=1
                     for v in struct.unpack("<48d",h_words)),"finite bounded observed H")
            r3_words=original50_words(pred)
            prefix="rows/"+str(ordinal).zfill(2)+"_"+case+"_"+str(index)+"/"
            row_pins={}
            for name,raw in (("H48.f64le",h_words),("Z48.f64le",z_words),
                             ("H49.f64le",h_words+struct.pack("<d",1.)),
                             ("R3_ACTUAL50.f64le",r3_words),
                             ("R3_ORIGINAL50.f64le",originals["reference_r3"]),
                             ("NATIVE_ORIGINAL50.f64le",originals["native_final"]),
                             ("R3_OUT4.f64le",r3_words[8:32]+r3_words[56:64])):
                row_pins[name]=evidence.save(prefix+name,raw)
            event("R3_PREDICT_RETURNED",row=current,H48=row_pins["H48.f64le"])
            tick()
            event("NATIVE_HEAD_INTENT",row=current,analytic_or_body_reexecution=False)
            native,head_words=original_native_head_only(Policy,native_network,h,cost,head_capture)
            native_full={"q":native["q"],"belief":native["belief"],"logit":native["logit"],
                         "mass":pred["mass"],"bank":pred["bank"]}
            native_words=original50_words(native_full)
            row_pins["NATIVE_OUT4.f64le"]=evidence.save(prefix+"NATIVE_OUT4.f64le",head_words)
            row_pins["NATIVE_ACTUAL50_WITH_REUSED_REPRESENTATION.f64le"]=evidence.save(
                prefix+"NATIVE_ACTUAL50_WITH_REUSED_REPRESENTATION.f64le",native_words)
            differences=compare_words(r3_words,originals["reference_r3"],"R3_FULL50",cost)
            differences+=compare_words(native_words,originals["native_final"],
                                       "NATIVE_HEAD8_AND_REUSED_MASS_BANK42",cost)
            all_differences.extend({"row":dict(current),**d} for d in differences)
            row={"row":dict(current),"pins":row_pins,"output_words_compared":100,
                 "R3_original50_match":r3_words==originals["reference_r3"],
                 "native_original_head8_match":native_words[:64]==originals["native_final"][:64],
                 "native_original_reused_mass_bank42_match":native_words[64:]==originals["native_final"][64:],
                 "mismatches":differences,"nonQ_exact_binding_required":True,
                 "H_origin":"same actual original R3 tanh return object consumed by both heads",
                 "old_common_matrix_H_used":False,"candidate_weight_search":False}
            row_results.append(row);evidence.json(prefix+"ROW_RESULT.json",row)
            event("ROW_RETURNED",row=current,all100words_match=not differences)
            current=None;head_capture={};raw_capture={}
        need(cost==EXPECTED_COUNTERS,"all fixed calls and all300 output comparisons completed")
        after=profile(np);evidence.json("NUMERIC_PROFILE_AFTER.json",after)
        need(after==before,"numeric profile unchanged within actual run")
        need(not guard_attempts,"no unapproved process/network/SDK attempt")
        result.update(scientific_completed=True,bridge_admitted=not all_differences,
                      status="BRIDGE_WORDS_MATCHED" if not all_differences else "BRIDGE_WORD_MISMATCH",
                      complete_source_derived_operator_counts=COMPLETE_DERIVED)
    except BaseException as exc:
        error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        result["errors"].append(error);result["status"]="FAILED_WITH_PREFIX"
        # Keep an observed tanh or head prefix without repeating any numerical call.
        try:
            if raw_capture:
                evidence.save("PARTIAL_COMPLETED_H48.f64le",raw_capture["H48"])
                evidence.save("PARTIAL_COMPLETED_Z48.f64le",raw_capture["Z48"])
            if observer is not None and observer.hidden is not None:
                evidence.save("PARTIAL_OBSERVED_H48.f64le",observer.hidden.tobytes(order="C"))
                if observer.z_words is not None:evidence.save("PARTIAL_OBSERVED_Z48.f64le",observer.z_words)
            if head_capture.get("out4_words") is not None:
                evidence.save("PARTIAL_NATIVE_OUT4.f64le",head_capture["out4_words"])
        except BaseException as preserve:
            result["errors"].append({"type":type(preserve).__name__,"message":str(preserve),
                                     "stage":"partial_byte_retention"})
    finally:
        if inp is not None:
            try:inp.close()
            except BaseException as exc:result["errors"].append({"stage":"input_close","message":str(exc)})
        result["rows"]=row_results;result["mismatches"]=all_differences
        result["cost"]=dict(cost);result["uncompleted_current_row"]=current
        result["unobserved_R3_operator_prefix_possible"]=bool(partial_predict)
        result["denied_events"]=list(guard_attempts)
        result["cost_scope"]={
            "counter_started_is_intent_not_completion":True,
            "matrix_counts_only_inferred_for_complete_original_predict":True,
            "parent_wait4_required_for_whole_child_cost":True,
            "worker_process_cpu_total_seconds":time.process_time(),
            "worker_cpu_increment_seconds":time.process_time()-cpu0,
            "worker_wall_seconds":time.monotonic()-wall0}
        try:event("TERMINAL",status=result["status"],scientific_completed=result["scientific_completed"])
        except BaseException as exc:result["errors"].append({"stage":"terminal_event","message":str(exc)})
        result["partial_streams"]=evidence.close_open()
        result["outputs_before_result"]=list(evidence.records.values())
        result["provider_attestation"]=False
        result["ENTRY_RESULT_is_independent_watchdog"]=False
        result["scientific_result_valid_without_parent_terminal"]=False
        evidence.json("RESULT.json",result)
    return result

