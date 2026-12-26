"""Immutable heads from actual method returns; never accept caller-supplied plastic values."""
import pathlib
from bindings import require, integer, pinned, pin, decode, put, put_json, json_bytes, unit, sha
from head_artifacts import checked_profile, validate_document
from native_inputs import parameters

NATIVE = ("hia_local","last_row","shuffled_credit")
STEPS = {"hia_local":64,"last_row":64,"shuffled_credit":64,
         "reverse_mode":64,"two_sided":32,"box_lsq":1}

def same_payload(left, right):
    a, b = pinned(left,65536), pinned(right,65536)
    require(a == b, "same complete head bytes across original owner/caller paths")
    return a

def reserve_generation(unit_root, arm, seed, generation, parent_pin, training_binding_pin, schedule_pin):
    require(arm in STEPS, "frozen has no candidate or optimizer slot")
    integer(generation,1,2,"original two generation slots")
    root = pathlib.Path(unit_root)
    parent = pinned(parent_pin,65536)
    training = decode(pinned(training_binding_pin,65536))
    require(training["learning_generation"] == generation
            and training["role"] == ("T1" if generation==1 else "G2"),
            "original generation-bound complete training file")
    pinned(schedule_pin,65536)
    return put_json(root/f"CANDIDATE_SLOT_G{generation}.json",{
        "schema":"hepta.learn.har.a4-candidate-slot.v2","unit":unit(arm,seed),"arm":arm,"seed":seed,
        "learning_generation":generation,"status":"RESERVED_NOT_COMPLETE",
        "generation_parent":parent_pin,"full_parent_sha256":sha(parent),
        "training_binding":training_binding_pin,"schedule":schedule_pin,
        "fixed_method_steps":STEPS[arm],"candidate_path":str(root/f"candidate.g{generation}.head.json"),
        "automatic_retry":False,"adoption_authority":False,
    },65536)

def original_theta(step_pin, current_pin, parent_pin, modules):
    step = decode(pinned(step_pin,65536))
    require(step["schema"] == "hepta.learn.har.a4-method-step.v2"
            and step["status"] == "NUMERIC_STEP_ONLY" and step["adoption_authority"] is False,
            "only an original complete numerical method return")
    current_raw = same_payload(current_pin,step["current_head"])
    parent_raw = same_payload(parent_pin,step["generation_parent"])
    current, parent = decode(current_raw), decode(parent_raw)
    method = step["method"]
    if method in NATIVE:
        native = step["original_native"]
        raw, output = pinned(native["input"],8192), pinned(native["output"],8192)
        returned = decode(pinned(native["return"],32768))
        require(native["role"] == "update" and native["native_confirmed"] == 1
                and returned["native_confirmed"] == 1 and returned["return_u32"] == 592
                and bytes.fromhex(returned["source_after_hex"])[32:-32] == raw
                and bytes.fromhex(returned["output_after_hex"])[32:-32] == output,
                "original native output, not a receipt accompanying replacement numbers")
        wire = modules["wire"]
        before = wire.words(raw)
        require([wire.signed(v) for v in before[24:49]] == parameters(current)[24:]
                and [wire.signed(v) for v in before[49:74]] == parameters(parent)[24:],
                "actual current and fixed generation parent entered update")
        context = decode(pinned(native["provenance"],65536))
        require(context["source_batch"] == step["source_batch"],"original source batch")
        theta = wire.decode_update(raw,output)["theta"]
        binding = step["source_batch"]
    elif method == "reverse_mode":
        original = decode(pinned(step["original_result"],1048576))
        inputs = decode(pinned(step["inputs"],1048576))
        require(original["status"] == "NUMERIC_CANDIDATE_ONLY"
                and original["autograd_grad_invocations"] == 1
                and original["theta_before_q24"] == parameters(current)[24:]
                and original["fixed_generation_parent_q24"] == parameters(parent)[24:]
                and original["actual_reader_scores_q24_from_caller"] == inputs["actual_reader_scores"],
                "actual original reverse-mode return and fixed parent")
        theta, binding = original["theta_after_q24"], inputs["source_batch"]
    elif method == "box_lsq":
        original = decode(pinned(step["original_result"],8*1048576))
        inputs = decode(pinned(step["inputs"],8*1048576))
        feature_binding = decode(pinned(inputs["original_training_role"],65536))
        require(original["status"] == "NUMERIC_CANDIDATE_ONLY"
                and original["solver_attempts"] == original["solver_returns"] == 1
                and original["fixed_generation_parent_q24"] == parameters(parent)[24:]
                and inputs["training_Reader_calls"] == 0, "actual qualified BVLS return only")
        theta = original["theta_q24"]
        binding = {"unit":feature_binding["unit"],
                   "learning_generation":feature_binding["learning_generation"],"step":0,
                   "role":feature_binding["training_role"]["role"],
                   "curator_result":feature_binding["training_role"]["curator_result"],
                   "whole_role_file":feature_binding["training_role"]["whole_role_file"],
                   "feature_batch":inputs["original_training_role"]}
    elif method == "two_sided":
        original = decode(pinned(step["original_result"],65536))
        inputs = decode(pinned(step["inputs"],65536))
        require(original["schema"] == "hepta.learn.har.a4-original-two-sided-return.v2"
                and original["inputs"] == step["inputs"]
                and original["actual_plus_result"] == inputs["actual_plus_result"]
                and original["actual_minus_result"] == inputs["actual_minus_result"]
                and original["actual_plus_loss"] == inputs["actual_plus_loss"]
                and original["actual_minus_loss"] == inputs["actual_minus_loss"]
                and original["new_model_calls_in_update"] == 0,
                "original update returned from the two actual Reader batches")
        theta, binding = original["theta_after_q24"], inputs["source_batch"]
    else:
        raise ValueError("method outside the seven frozen arms")
    require(type(theta) is list and len(theta) == 25
            and theta == step["theta25_from_original_result"],"original returned parameter array")
    return step,theta,binding

def require_source_binding(slot,binding):
    original = decode(pinned(slot["training_binding"],65536))
    require(original["schema"]=="hepta.learn.har.a4-training-role.v2"
            and binding["learning_generation"]==original["learning_generation"]==slot["learning_generation"]
            and binding["role"]==original["role"]
            and binding["curator_result"]==original["curator_result"]
            and binding["whole_role_file"]==original["whole_role_file"],
            "same complete original curator role and order reserved before training")
    pinned(original["curator_result"])
    pinned(original["whole_role_file"])
    if slot["arm"]!="box_lsq":
        require(binding["schedule"]==slot["schedule"],"exact originally reserved seed/direction schedule")
    pinned(slot["schedule"],65536)

def write_step_head(path, profile_pin, slot_pin, current_pin, step_pin, step_index, modules):
    slot = decode(pinned(slot_pin,65536))
    require(slot["schema"] == "hepta.learn.har.a4-candidate-slot.v2"
            and slot["fixed_method_steps"] == STEPS[slot["arm"]], "original fixed candidate slot")
    integer(step_index,0,slot["fixed_method_steps"]-1,"fixed method step")
    step,theta,binding = original_theta(step_pin,current_pin,slot["generation_parent"],modules)
    require(step["method"] == slot["arm"] and binding["unit"] == slot["unit"]
            and binding["learning_generation"] == slot["learning_generation"]
            and binding["role"] == ("T1" if slot["learning_generation"]==1 else "G2")
            and binding["step"] == step_index,"same original method/generation/step")
    require_source_binding(slot,binding)
    profile = checked_profile(profile_pin)
    current_raw = pinned(current_pin,65536)
    current = validate_document(decode(current_raw),profile)
    parent = validate_document(decode(pinned(slot["generation_parent"],65536)),profile)
    require(current["query_q24"] == parent["query_q24"]
            and current["key_q24"] == parent["key_q24"],"fixed per-seed Q/K")
    next_head = dict(current)
    next_head.update(value_q24=theta[:12],local_q24=theta[12:24],bias_q24=theta[24])
    validate_document(next_head,profile)
    raw = current_raw if next_head == current else json_bytes(next_head)
    output = put(path,raw,65536)
    record = put_json(pathlib.Path(path).with_name(pathlib.Path(path).name+".ORIGIN.json"),{
        "schema":"hepta.learn.har.a4-step-head.v2","candidate_slot":slot_pin,
        "unit":slot["unit"],"learning_generation":slot["learning_generation"],"step_index":step_index,
        "previous_head":current_pin,"actual_consumed_head":step["current_head"],
        "fixed_generation_parent":slot["generation_parent"],"original_method_step":step_pin,
        "head":output,"only_value_local_bias_may_change":True,"adoption_authority":False,
    },65536)
    return {"head":output,"origin":record}

def finish_candidate(slot_pin, step_origins, profile_pin, modules):
    slot = decode(pinned(slot_pin,65536))
    require(slot["schema"] == "hepta.learn.har.a4-candidate-slot.v2"
            and len(step_origins) == slot["fixed_method_steps"] == STEPS[slot["arm"]],
            "entire precommitted trajectory, never the best intermediate head")
    current = slot["generation_parent"]
    profile = checked_profile(profile_pin)
    parent = validate_document(decode(pinned(current,65536)),profile)
    for index,record in enumerate(step_origins):
        origin = decode(pinned(record,65536))
        require(origin["schema"] == "hepta.learn.har.a4-step-head.v2"
                and origin["candidate_slot"] == slot_pin and origin["step_index"] == index
                and origin["unit"] == slot["unit"]
                and origin["learning_generation"] == slot["learning_generation"]
                and origin["fixed_generation_parent"] == slot["generation_parent"]
                and origin["previous_head"] == current and origin["adoption_authority"] is False,
                "complete ordered same-generation head chain")
        same_payload(origin["actual_consumed_head"],current)
        step,theta,binding = original_theta(origin["original_method_step"],current,slot["generation_parent"],modules)
        require_source_binding(slot,binding)
        actual = validate_document(decode(pinned(origin["head"],65536)),profile)
        require(step["method"] == slot["arm"] and binding["unit"] == slot["unit"]
                and binding["learning_generation"] == slot["learning_generation"]
                and binding["step"] == index
                and actual["query_q24"] == parent["query_q24"] and actual["key_q24"] == parent["key_q24"]
                and parameters(actual)[24:] == theta,"each actual output head equals its original returned numbers")
        current = origin["head"]
    raw = pinned(current,65536)
    candidate = put(slot["candidate_path"],raw,65536)
    chain = put_json(pathlib.Path(slot["candidate_path"]).with_name(
        f'METHOD_CHAIN_G{slot["learning_generation"]}.json'),{
        "schema":"hepta.learn.har.a4-method-chain.v2","candidate_slot":slot_pin,
        "original_step_origins":step_origins,"final_step_head":current,"candidate":candidate,
        "parent":slot["generation_parent"],"all_fixed_steps_returned":True,
        "selection_has_not_run":True,"adoption_authority":False,
    },1048576)
    return {"candidate":candidate,"method_chain":chain,"original_parent":slot["generation_parent"],
            "unit":slot["unit"],"learning_generation":slot["learning_generation"],"adoption_authority":False}
