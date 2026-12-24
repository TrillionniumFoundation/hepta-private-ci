"""Thin saved-input mixed96 formation; uses existing exact proof, NPZ and word kernels."""
from pathlib import Path
import time
from e96_qual_owner_io import need,strict
from e96_arrays import npz
from e96_input_io import ReadSet
from e96_original_words import extract
from e96_pair_slot import form,verify
from backtrack_math import admit,candidate
from strict_contract import index_check,publication_check
from margin_certificate import identical

SEEDS=(7103,8207,9301)


def execute(plan,book,dump,checkpoint,state):
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    state.update(passed=False,failure=None,cleanup_failures=[],input_before={},input_after={},
        old_admission={},seeds={str(s):dict(status="not_run") for s in SEEDS},
        form_attempts=0,form_returns=0,verify_attempts=0,verify_returns=0,
        original_NPZ_calls=0,new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
        sparse_constructor_calls=0,sparse_checker_calls=0,actual_endpoint_calls=0)
    raw,reader={},None
    def fail(error):
        value=dict(type=type(error).__name__,message=str(error))
        if state["failure"] is None:state["failure"]=value
        else:state["cleanup_failures"].append(value)
        state["passed"]=False
    def value(key):
        return strict(raw[key])
    def pin(key):
        return {k:plan["data"][key][k] for k in ("bytes","sha256")}
    try:
        need(plan["schema"]=="hepta.e96.mixed96.saved-inputs.v1"
             and plan["seed_order"]==list(SEEDS),"fixed_mixed_input_plan")
        need(len(plan["data"])==51 and len({p["path"] for p in plan["data"].values()})==51
             and sum(p["bytes"] for p in plan["data"].values())==3640573
             and set(plan["checkpoints"])=={"7103","8207","9301"},"complete_fixed_input_inventory")
        for key,spec in sorted(plan["data"].items()):
            checkpoint()
            raw[key],state["input_before"][key]=book.read(Path(spec["path"]),spec,1<<20,True)
        index=value("strict/fixed_directions/INDEX.json")
        index_check(index)
        for name,wanted in index["files"].items():
            need(pin("strict/"+name)==wanted,"all_original_strict_index_members")
        publication_check(value("strict/fixed_directions/PUBLICATION.json"),
                          value("strict/fixed_directions/PARENT_RESULT.json"),index)
        sparse_manifest=value("sparse_manifest")
        sparse_stage=value("sparse_result")
        need(sparse_stage["passed"] is True and sparse_stage["failure"] is None
             and not sparse_stage["cleanup_failures"]
             and sparse_stage["constructor_attempts"]==sparse_stage["checker_attempts"]==3
             and sparse_stage["source_before"]==sparse_stage["source_after"]
             and sparse_stage["input_before"]==sparse_stage["input_after"],
             "complete_saved_actual_sparse_stage")
        need(sparse_manifest["passed_before_final_scan"] is True,"saved_sparse_manifest_success")
        need(pin("sparse_result")==sparse_manifest["files"]["RESULT.json"],"same_sparse_result_pin")
        projection_manifest=value("E96_manifest")
        old={}
        for seed in SEEDS:
            checkpoint();key=str(seed)
            observation=dict(direction={},slots=[])
            state["old_admission"][key]=observation
            oldname="strict/fixed_references/CERTIFICATE_"+key+".json"
            name="strict/fixed_directions/CERTIFICATE_"+key+".json"
            need(pin(name)==sparse_stage["input_before"][key+"/strict"],"same_actual_sparse_old_reference_pin")
            admitted=admit(value(name),value(oldname),pin(oldname),pin(name),observation["direction"])
            need(admitted["positive"] is True and admitted["seed"]==seed,"same_three_strict_proofs")
            old[seed]=[]
            for k in range(8):
                checkpoint();detail={};observation["slots"].append(dict(k=k,observation=detail))
                name="strict/fixed_directions/CANDIDATE_"+key+"_"+str(k)+".json"
                item=candidate(admitted,k,value(name),detail)
                need(item["qualified"] is True,"same_original_24_qualified_slots")
                old[seed].append(item)
            observation["complete"]=True
        state["old_admission_file"]=dump("OLD_ADMISSION.json",state["old_admission"])
        reader=ReadSet(plan["checkpoints"],checkpoint)
        for seed in SEEDS:
            checkpoint();key=str(seed)
            detail=dict(status="extracting",complete=False,
                        slots=[dict(k=k,status="not_run",qualified=None) for k in range(8)])
            state["seeds"][key]=detail
            members={}
            for name in ("INPUT.json","CONSTRUCTOR.json","CHECK.json","MAPPING.json"):
                role="sparse/"+key+"/"+name
                need(pin(role)==sparse_manifest["files"][key+"/"+name],"same_sparse_four_members")
                stage_field={"INPUT.json":"input_file","CONSTRUCTOR.json":"constructor_file",
                             "CHECK.json":"checker_file","MAPPING.json":"mapping_file"}[name]
                need(pin(role)==sparse_stage["seeds"][key][stage_field],"same_actual_sparse_output_file")
                members[name]=value(role)
            need(sparse_stage["seeds"][key]["complete"] is True
                 and sparse_stage["seeds"][key]["status"]=="positive","same_completed_positive_sparse_seed")
            reservation=value(key+"/reservation")
            need(pin(key+"/reservation")==projection_manifest["files"]["science/"+key+"/E96_RESERVATION.json"],
                 "same_actual_E96_reservation")
            state["original_NPZ_calls"]+=1
            arrays=npz(reader,key)
            original=extract(arrays,reservation,{k:plan["checkpoints"][key][k] for k in ("bytes","sha256")})
            need(original["seed"]==seed and all(original["old_bias_hex"]==p["slot"]["original_bias_hex"]
                 for p in old[seed]),"same_original_64_checkpoint_words")
            detail["original_words_file"]=dump(key+"/ORIGINAL_WORDS.json",original)
            del arrays
            for k,wrapper in enumerate(old[seed]):
                checkpoint(12)
                slot=detail["slots"][k]
                slot.update(status="forming",form={},verification={},qualified=None)
                args=(members["INPUT.json"],members["CONSTRUCTOR.json"],members["CHECK.json"],
                      members["MAPPING.json"],wrapper,original["new_bias_hex"],original["new_role"])
                state["form_attempts"]+=1
                formed=form(*args,slot["form"])
                state["form_returns"]+=1
                name=key+"/CANDIDATE_"+str(k)+".json"
                slot["candidate_pin"]=dump(name,formed)
                saved,_=book.json(Path(plan["output"])/name,slot["candidate_pin"],1<<20)
                checkpoint(12)
                slot["status"]="verifying";state["verify_attempts"]+=1
                qualified=verify(*args,saved,slot["verification"])
                state["verify_returns"]+=1
                need(type(qualified) is bool and qualified is saved["qualified"]
                     and identical(saved,formed) and slot["form"]["complete"] is True
                     and slot["verification"]["complete"] is True,"complete_independent_saved_mixed_slot")
                slot.update(status="formed_verified",qualified=qualified)
                note=dict(schema="hepta.e96.mixed96.slot-verification.v1",seed=seed,k=k,
                    candidate_file=name,candidate_pin=slot["candidate_pin"],
                    form_observation=slot["form"],verification_observation=slot["verification"],
                    qualified=qualified,endpoint_evaluated=False)
                slot["verification_pin"]=dump(key+"/VERIFICATION_"+str(k)+".json",note)
                checkpoint()
            detail.update(complete=True,status="formed_verified",
                          qualified_slots=sum(s["qualified"] for s in detail["slots"]))
        need(state["form_attempts"]==state["form_returns"]==state["verify_attempts"]==
             state["verify_returns"]==24 and state["original_NPZ_calls"]==3,
             "all_fixed_24_mixed_form_and_verify_calls")
        state["passed"]=True
    except BaseException as error:
        fail(error)
    finally:
        if reader is not None:
            try:
                reader.recheck(checkpoint)
                need(reader.calls==2*state["original_NPZ_calls"] and
                     all(v["complete"] for v in reader.npz_events),"all_original_NPZ_closed_and_unchanged")
            except BaseException as error:fail(error)
            state["NPZ_IO"]=reader.report()
        try:
            for key in sorted(state["input_before"]):
                spec=plan["data"][key]
                state["input_after"][key]=book.read(Path(spec["path"]),spec,1<<20)
            need(state["input_after"]==state["input_before"],"saved_inputs_unchanged")
            checkpoint()
        except BaseException as error:fail(error)
        state.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,
            all_slots_qualified=(state["passed"] and all(v["qualified_slots"]==8 for v in state["seeds"].values())),
            scope="Saved original training references and exact words only; no endpoint, model or new sparse solve.")
    return state
