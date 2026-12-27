"""Store the sole complete support<=1 family optimum; no new rounding/search.
All147 original storage words are retained except the one selected coordinate.
No second family choice is permitted after independent original46686 failure.
"""
import copy,gzip,json,struct
from fractions import Fraction as F
import exact_f32_round as lifted
import rational_f32 as rn
import f32_coordinate_interval as interval
import load_shared_problem as common
import coordinate_binding

def freeze(np,compiled,baseline_model,baseline_words,baseline_raw,selection,
           count,budget,save,write,output):
    need=common.need
    need(count.get("candidate_freeze_intents",0)==0 and count.get("candidate_checkpoints_created",0)==0,
         "at most one stored checkpoint after complete all147 analysis")
    need(selection["complete_original_F32_family_union_analyzed"] is True
         and selection["winner"] is not None and len(selection["families"])==147,
         "complete family analysis, not a prefix or alternate ranking")
    common.add(count,"candidate_freeze_intents")
    chosen=selection["winner"];j=chosen["coordinate"];word=chosen["word"]
    need(type(j) is int and 0<=j<147 and len(baseline_words)==147 and len(baseline_raw)==588,
         "one fixed coordinate and full original baseline")
    need(interval.finite_word_rank(word)==chosen["rank"],"actual chosen finite storage word")
    record=selection["families"][j];domain=record["complete_F32_interval"]
    need(record["empty"] is False and record["optimal_storage_word"]=="%08x"%word
         and domain["lower_rank"]<=chosen["rank"]<=domain["upper_rank"],
         "same selected implicit optimum in its complete interval")
    if (word&0x7fffffff)==0:
        expected=baseline_words[j] if (baseline_words[j]&0x7fffffff)==0 else 0
        need(word==expected,"explicit final selected zero convention")
    storage=list(baseline_words);storage[j]=word
    changed=[k for k in range(147) if storage[k]!=baseline_words[k]]
    need(not changed or changed==[j],"literal support<=1, all other original F32 words unchanged")
    common.add(count,"candidate_storage_word_identity_checks",147)
    common.add(count,"selected_coordinate_storage_word_changes",len(changed))
    save("SINGLE_COORDINATE_STORAGE_INTENT.json",{
        "chosen_coordinate":j,"chosen_word":"%08x"%word,"actual_word_changes":changed,
        "analytic_families_considered":147,"implicit_family_parameter_hypotheses":selection["nonempty_families"],
        "maximum_checkpoint_files":1,"additional_parameter_RN32_conversions":0,
        "another_family_after_gate_failure_allowed":False})
    details,lifts=[],[]
    loop_complete=False
    try:
        for k,w in enumerate(storage):
            budget("single_selected_coordinate_storage_and_all147_identity",k)
            value=rn.f32_value(w);f64=lifted.lift_f32_word_to_f64(w)
            lifts.append(f64);common.add(count,"F32_exact_F64_lifts")
            inside=abs(value-compiled["parent_exact"][k])<=compiled["halfside"]
            common.add(count,"stored_original_outer_box_coordinate_checks")
            details.append({"coordinate":k,"baseline_word":"%08x"%baseline_words[k],
                "storage32_hex":"%08x"%w,"lift64_hex":"%016x"%f64,
                "original_word_preserved":w==baseline_words[k],
                "stored_in_original_outer_box":inside})
        loop_complete=True
    finally:
        save("STORED_Q147_WORD_DETAILS.json",{"rows":details,"completed_coordinates":len(details),"complete":loop_complete})
    raw32=struct.pack("<147I",*storage);raw64=struct.pack("<147Q",*lifts)
    actual=np.frombuffer(raw32,dtype="<f4").astype("<f8")
    need(actual.shape==(147,) and actual.dtype.str=="<f8" and actual.tobytes()==raw64,
         "all147 actual F32 to F64 lifts including zeros/subnormals")
    common.add(count,"actual_F32_to_F64_lift_word_checks",147)
    write(output/"CANDIDATE_Q147.f32le",raw32)
    write(output/"CANDIDATE_Q147_EXACT_LIFT.f64le",raw64)
    candidate=copy.deepcopy(baseline_model)
    block,offset=divmod(j,49);value=lifted.word_float64(lifts[j])
    if offset==48:candidate["network"]["b2"][block]=value
    else:candidate["network"]["w2"][block][offset]=value
    need(coordinate_binding.non_q_fields(candidate)==coordinate_binding.non_q_fields(baseline_model)
         ==coordinate_binding.non_q_fields(compiled["model"]),"all original non-Q canonical bytes unchanged")
    encoded=(json.dumps(candidate,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    compressed=gzip.compress(encoded,mtime=0)
    common.add(count,"candidate_checkpoint_write_intents")
    model_pin=write(output/"QUARANTINED_CANDIDATE_MODEL.json.gz",compressed)
    common.add(count,"candidate_checkpoints_created")
    retained=(output/"QUARANTINED_CANDIDATE_MODEL.json.gz").read_bytes()
    need(retained==compressed,"complete stored checkpoint byte readback")
    restored=json.loads(gzip.decompress(retained))
    need(coordinate_binding.non_q_fields(restored)==coordinate_binding.non_q_fields(baseline_model),
         "all stored non-Q canonical fields unchanged")
    theta=common.head(np,restored)
    need(theta.tobytes()==raw64+compiled["theta0"][147:].tobytes(),
         "full196 stored/reloaded head and unchanged49 B bytes")
    common.add(count,"stored_reloaded_head_word_checks",196)
    objective=sum(((rn.f32_value(w)-common.frac(q0))**2
                   for w,q0 in zip(storage,compiled["q0"])),F(0))
    common.add(count,"stored_candidate_L2_objective_summands",147)
    need(objective==chosen["objective"],"independent all147 stored L2 equals scalar replacement selection")
    report={"stored_original_outer_box_passed":all(x["stored_in_original_outer_box"] for x in details),
        "stored_outer_failed_coordinates":[x["coordinate"] for x in details if not x["stored_in_original_outer_box"]],
        "support_at_most":1,"selected_coordinate":j,"actual_changed_Q_storage_coordinates":changed,
        "all_other_Q_storage_words_preserved":True,"original_B49_bytes_unchanged_without_F32_assumption":True,
        "all_non_Q_fields_unchanged":True,"same_stored_Q147_as_fixed_baseline":raw32==baseline_raw,
        "stored_squared_L2_distance_from_R3_q0_exact":str(objective),
        "all147_family_union_optimum_not_global_Q_or_NDU":True,
        "no_further_quantization_after_representable_selection":True,
        "original46686_and_R4_require_independent_final_check":True}
    save("PARAMETER_DOMAIN_DIAGNOSTICS.json",report)
    save("CANDIDATE_BINDING.json",{"candidate":model_pin,"fixed_baseline_Q147":common.pin(baseline_raw),
        "stored_Q147":common.pin(raw32),"selected_coordinate":j,"selected_word":"%08x"%word,
        "implicit_family_parameter_hypotheses":selection["nonempty_families"],
        "analytic_families_considered":147,"actual_changed_Q_storage_coordinates":changed,
        "all_non_Q_fields_unchanged":True,"actual_F32_to_F64_lift_word_checks":147,
        "stored_reloaded_head_word_checks":196,"full_checkpoint_files_created":1,
        "quarantined_pending_original_exact_gate":True,"actual_Actor_NDU_OOS_or_deployment_qualified":False})
    return theta,model_pin,report
