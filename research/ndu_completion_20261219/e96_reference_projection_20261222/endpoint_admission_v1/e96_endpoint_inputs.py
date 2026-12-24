"""Consume the fixed actual 24 mixed96 files; no formation, NPZ, model or new solve."""
from pathlib import Path
import time
from e96_qual_owner_io import Book, need, strict
from backtrack_math import admit, candidate
from strict_contract import index_check, publication_check
from e96_pair_slot import verify
from margin_certificate import identical

SEEDS=(7103,8207,9301)
COUNT,TOTAL=104,6116642
PLAN=dict(schema="hepta.e96.endpoint.admission-plan.v1",
    saved_documents=104,saved_document_bytes=6116642,full_input_passes=2,
    expected_IO_calls=210,IO_call_cap=256,IO_byte_cap=33554432,document_cap=1048576,
    original_proof_instances=30,original_proof_fraction_checks_per_instance=20000,
    mixed_word_verifier_calls=24,mixed_fraction_checks_per_call=50000,
    mixed_registered_operations_per_call=200000,mixed_returned_bit_cap=32768,
    new_slot_formations=0,new_NPZ_reads=0,new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
    original_sparse_constructor_and_checker_reexecuted=False,
    original_24_and_mixed_24_all_qualified_required=True)


def load_tables(root,checkpoint,observation):
    need(type(observation) is dict and not observation,"fresh_mixed_endpoint_admission")
    root=Path(root);wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    book=Book(checkpoint);book.byte_cap,book.call_cap=32<<20,256
    observation.update(schema="hepta.e96.endpoint.admission-observation.v1",plan=PLAN,
        complete=False,status="admitting",failure=None,cleanup_failures=[],before={},after={},
        old={},seeds={},mixed_verify_attempts=0,mixed_verify_returns=0)
    primary,plan,plan_pin=None,None,None
    raw,tables,models={},{},{}
    def fail(error):
        nonlocal primary
        item=dict(type=type(error).__name__,message=str(error))
        if primary is None:primary=error;observation["failure"]=item
        else:observation["cleanup_failures"].append(item)
        observation.update(complete=False,status="unresolved_incomplete")
    def value(key):
        return strict(raw[key])
    def pin(key):
        return {k:plan["data"][key][k] for k in ("bytes","sha256")}
    try:
        plan,plan_pin=book.json(root/"execution/MIXED_INPUTS.json",limit=1<<17)
        need(plan["schema"]=="hepta.e96.endpoint.saved-candidate-inputs.v1"
             and plan["seed_order"]==list(SEEDS) and plan["logical_files"]==COUNT
             and plan["one_pass_bytes"]==TOTAL and len(plan["data"])==COUNT
             and sum(v["bytes"] for v in plan["data"].values())==TOTAL
             and plan["frozen_all_24_qualified"] is True
             and plan["radius"]==plan["new_block_radius"]=="1/16"
             and plan["k"]==list(range(8)),"fixed_complete_mixed_input_plan")
        paths=[v["relative"] for v in plan["data"].values()]
        need(len(set(paths))==COUNT and all(not Path(p).is_absolute() and ".." not in Path(p).parts
             and p.startswith(("fixed_directions/","fixed_references/","fixed_sparse/","fixed_E96/","fixed_mixed/"))
             for p in paths),"bounded_explicit_materialized_input_names")
        for key,spec in sorted(plan["data"].items()):
            checkpoint()
            raw[key],observation["before"][key]=book.read(root/spec["relative"],spec,1<<20,True)
        index=value("strict/fixed_directions/INDEX.json");index_check(index)
        need(all(pin("strict/"+name)==wanted for name,wanted in index["files"].items()),
             "all_original_strict_index_members")
        publication_check(value("strict/fixed_directions/PUBLICATION.json"),
                          value("strict/fixed_directions/PARENT_RESULT.json"),index)
        sparse_mf=value("sparse_manifest");sparse_stage=value("sparse_result")
        need(sparse_mf["passed_before_final_scan"] is True
             and pin("sparse_result")==sparse_mf["files"]["RESULT.json"]
             and sparse_stage["passed"] is True and sparse_stage["failure"] is None
             and not sparse_stage["cleanup_failures"]
             and sparse_stage["constructor_attempts"]==sparse_stage["checker_attempts"]==3
             and sparse_stage["input_before"]==sparse_stage["input_after"]
             and sparse_stage["source_before"]==sparse_stage["source_after"],
             "same_complete_actual_sparse_artifacts")
        mixed_mf=value("mixed_manifest");stage=value("mixed/RESULT.json")
        previous=stage["worker"]
        need(mixed_mf["passed_before_final_scan"] is True
             and pin("mixed/RESULT.json")==mixed_mf["files"]["RESULT.json"]
             and stage["passed"] is True and stage["failure"] is None and not stage["cleanup_failures"]
             and stage["source_before"]==stage["source_after"]
             and stage["runtime_before"]==stage["runtime_after"]
             and stage["startup_path_restored"] is stage["integer_limit_restored"] is True
             and previous["passed"] is previous["all_slots_qualified"] is True
             and previous["failure"] is None and not previous["cleanup_failures"]
             and previous["input_before"]==previous["input_after"]
             and previous["form_attempts"]==previous["form_returns"]==
                 previous["verify_attempts"]==previous["verify_returns"]==24,
             "complete_actual_saved_mixed_stage_not_endpoint_success")
        for key in previous["input_before"]:
            need(key in plan["data"] and pin(key)==previous["input_before"][key],
                 "same_full_previous_51_input_byte_pins")
        need(len(previous["input_before"])==51,"previous_fixed_input_inventory")
        e96_mf=value("E96_manifest")
        for seed in SEEDS:
            checkpoint();label=str(seed)
            old_note=dict(direction={},slots=[]);observation["old"][label]=old_note
            old_key="strict/fixed_references/CERTIFICATE_"+label+".json"
            proof_key="strict/fixed_directions/CERTIFICATE_"+label+".json"
            need(pin(proof_key)==sparse_stage["input_before"][label+"/strict"],
                 "same_actual_sparse_strict_reference")
            admitted=admit(value(proof_key),value(old_key),pin(old_key),pin(proof_key),old_note["direction"])
            need(admitted["positive"] is True and admitted["seed"]==seed,"three_positive_original_strict_proofs")
            members={}
            fields={"INPUT.json":"input_file","CONSTRUCTOR.json":"constructor_file",
                    "CHECK.json":"checker_file","MAPPING.json":"mapping_file"}
            for name,field in fields.items():
                key="sparse/"+label+"/"+name
                need(pin(key)==sparse_mf["files"][label+"/"+name]==sparse_stage["seeds"][label][field],
                     "same_saved_sparse_member")
                members[name]=value(key)
            need(sparse_stage["seeds"][label]["complete"] is True
                 and sparse_stage["seeds"][label]["status"]=="positive","same_positive_sparse_seed")
            words_key="mixed/"+label+"/ORIGINAL_WORDS.json"
            original=value(words_key);reservation=value(label+"/reservation")
            need(pin(words_key)==mixed_mf["files"][label+"/ORIGINAL_WORDS.json"]
                 and pin(label+"/reservation")==e96_mf["files"]["science/"+label+"/E96_RESERVATION.json"]
                 and original["seed"]==seed and original["new_model_calls"]==original["parameter_changes"]==0
                 and original["original_checkpoint_pin"]=={k:plan["checkpoints"][label][k]
                                                          for k in ("bytes","sha256")},
                 "same_extracted_original_checkpoint_words")
            roles=reservation["fixed_weight_binding"]["full_model_identity"]
            need(len(roles)==21 and roles["parameter::theta.image_refiner__0__bias"]==original["new_role"]
                 and roles["parameter::theta.image_refiner__2__bias"]==original["old_role"],
                 "same_full_E96_baseline_role_identity")
            models[label]=dict(identity=roles,old_bias_hex=original["old_bias_hex"],
                new_bias_hex=original["new_bias_hex"],checkpoint_pin=original["original_checkpoint_pin"])
            tables[seed]=[];detail=dict(slots=[],complete=False)
            observation["seeds"][label]=detail
            for k in range(8):
                checkpoint()
                old_obs={};old_note["slots"].append(dict(k=k,observation=old_obs))
                old_key="strict/fixed_directions/CANDIDATE_"+label+"_"+str(k)+".json"
                old=candidate(admitted,k,value(old_key),old_obs)
                need(old["qualified"] is True and old["slot"]["original_bias_hex"]==original["old_bias_hex"],
                     "all_original_slots_same_complete_word_baseline")
                key="mixed/"+label+"/CANDIDATE_"+str(k)+".json"
                note_key="mixed/"+label+"/VERIFICATION_"+str(k)+".json"
                saved,note=value(key),value(note_key)
                old_progress=previous["seeds"][label]["slots"][k]
                need(pin(key)==mixed_mf["files"][label+"/CANDIDATE_"+str(k)+".json"]==
                     old_progress["candidate_pin"]==note["candidate_pin"]
                     and pin(note_key)==mixed_mf["files"][label+"/VERIFICATION_"+str(k)+".json"]==
                     old_progress["verification_pin"]
                     and note["seed"]==seed and note["k"]==k
                     and note["candidate_file"]==label+"/CANDIDATE_"+str(k)+".json"
                     and note["qualified"] is old_progress["qualified"] is True
                     and note["endpoint_evaluated"] is False
                     and old_progress["status"]=="formed_verified"
                     and note["form_observation"]["complete"] is note["verification_observation"]["complete"] is True,
                     "same_actual_complete_form_and_verify_record")
                check={};detail["slots"].append(dict(k=k,verification=check))
                observation["mixed_verify_attempts"]+=1
                qualified=verify(members["INPUT.json"],members["CONSTRUCTOR.json"],members["CHECK.json"],
                    members["MAPPING.json"],old,original["new_bias_hex"],original["new_role"],saved,check)
                observation["mixed_verify_returns"]+=1
                need(qualified is saved["qualified"] is True and check["complete"] is True,
                     "all_actual_fixed_mixed_slots_independently_verified")
                tables[seed].append(saved)
            detail["complete"]=old_note["complete"]=True
        need(observation["mixed_verify_attempts"]==observation["mixed_verify_returns"]==24,
             "all_24_mixed_slot_checks")
    except BaseException as error:
        fail(error)
    finally:
        if plan is not None:
            for key in sorted(observation["before"]):
                try:
                    spec=plan["data"][key]
                    observation["after"][key]=book.read(root/spec["relative"],spec,1<<20)
                except BaseException as error:
                    fail(error)
            if plan_pin is not None:
                try:book.read(root/"execution/MIXED_INPUTS.json",plan_pin,1<<17)
                except BaseException as error:fail(error)
        try:
            need(observation["before"]==observation["after"],"complete_input_first_last_identity")
            if primary is None:
                need(len(book.events)==210 and all(v["complete"] and v["close_returned"] for v in book.events)
                     and len(tables)==3,"complete_admission_IO_and_all_seed_tables")
            checkpoint()
        except BaseException as error:fail(error)
        observation.update(IO=book.report(),wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
    if primary is not None:raise primary
    observation.update(complete=True,status="verified")
    sources=dict(schema="hepta.e96.endpoint.saved-sources.v1",input_plan=plan_pin,
        files=observation["before"],mixed_actual_H=plan["actual_upstream_H"],
        rho="1/16",old_radius="1/16",all_24_qualified=True,
        raw_reference_rows=True,old64_and_new32_same_STEP600=True,
        new_formation_model_AD_LP_calls=0,upstream_original_reverse_API_calls=4608,
        upstream_E96_reverse_API_calls=4608,upstream_total_reverse_API_calls=9216,
        no_USPS_result_selection=True)
    return tables,sources,models


def deterministic(value):
    if type(value) is dict:
        answer={}
        for key,item in value.items():
            if key in {"wall_ns","cpu_ns","elapsed_ns"}:
                need(type(item) is int and item>=0,"actual_nonnegative_admission_timing")
            else:answer[key]=deterministic(item)
        return answer
    if type(value) is list:return [deterministic(item) for item in value]
    return value


def compare(saved,independent):
    need(saved["complete"] is independent["complete"] is True
         and identical(deterministic(saved),deterministic(independent)),
         "same_full_saved_reference_and_word_admission")
    return dict(equal_nontiming_fields=True,child=saved,parent=independent,
        costs_are_separate=True,new_model_AD_LP_calls=0)
