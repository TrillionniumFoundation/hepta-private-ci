"""Consume one completed fixed word stage and its complete saved bytes; no new formation."""
from pathlib import Path
import json
import time
from e96_qual_owner_io import Book,need,strict
from margin_certificate import identical

SEEDS=(7103,8207,9301)
WORD_ROOT=Path("/home/qian-qi/.cache/ndu-e96-robust-word-result-282018167c22-v1")
WORD_SOURCE=dict(bytes=2153,sha256="5419f67b480c29fb5b00d3be074952813bdbdadf71d07d99a69c31b27feb7809")
WORD_INPUT=dict(bytes=9654,sha256="6f55711e59bd77baedd0fd06527a63d4199720a2a8ebb00d198971fc759da553")
E96_MANIFEST=dict(bytes=3332,sha256="604c3212c97a86a1def0eca7e4783c3fb66ce7be8cca31fd559d944a99a442ab")
WORD_STATUS={"word_reference_qualified","word_reference_rejected","word_reference_bounds_unresolved"}
PLAN=dict(schema="hepta.e96.robust-word.endpoint-admission-plan.v1",
    saved_documents=70,full_input_passes=2,maximum_one_pass_bytes=15<<20,
    expected_IO_calls=144,IO_call_cap=256,IO_byte_cap=32<<20,
    document_cap=8<<20,word_API_document_cap=1<<20,
    actual_word_forms_consumed=24,independent_word_checks_consumed=24,
    new_slot_formations=0,new_word_verifications=0,new_NPZ_reads=0,
    new_model_calls=0,new_AD_calls=0,new_LP_calls=0,new_exp_log_calls=0,
    qualified_slots_are_not_assumed=True,original_five_endpoint_gates_unchanged=True)


def fixed_names():
    names={"AUTHORIZATION_COPY.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
           "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","RESULT.json","MANIFEST.json",
           "EVENTS.jsonl.gz","RESERVATIONS.jsonl.gz"}
    for seed in SEEDS:
        names.update("S"+str(seed)+"_"+role+".json" for role in ("producer_matrix","verifier_matrix"))
        names.update("S"+str(seed)+"_k"+str(k)+"_"+role+".json" for k in range(8)
                     for role in ("form","check"))
    need(len(names)==63,"closed_successful_word_output_set")
    return names


def terminal(public):
    need(type(public) is dict and set(public)=={"job_id","request_digest","exit_code",
        "complete","durable","terminal_confirmed","stdout_eof","stderr_eof"},
        "root_verified_actual_word_H_projection")
    need(type(public["job_id"]) is str and 1<=len(public["job_id"])<=64
         and type(public["request_digest"]) is str and len(public["request_digest"])==64
         and all(c in "0123456789abcdef" for c in public["request_digest"])
         and type(public["exit_code"]) is int and public["exit_code"]==0
         and all(public[n] is True for n in ("complete","durable","terminal_confirmed",
                                            "stdout_eof","stderr_eof")),
         "complete_successful_word_H_not_a_local_boolean_substitute")


def load_tables(root,checkpoint,observation):
    need(type(observation) is dict and not observation,"fresh_robust_word_source_admission")
    root=Path(root);wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    book=Book(checkpoint);book.byte_cap,book.call_cap=32<<20,256
    observation.update(schema="hepta.e96.robust-word.endpoint-admission-observation.v1",
        plan=PLAN,complete=False,status="admitting",failure=None,cleanup_failures=[],
        before={},after={},seeds={},new_fraction_or_word_operations=0)
    primary,plan,plan_pin,word_input=None,None,None,None
    documents,tables,models={},{},{}
    def fail(error):
        nonlocal primary
        row=dict(type=type(error).__name__,message=str(error))
        if primary is None:primary=error;observation["failure"]=row
        else:observation["cleanup_failures"].append(row)
        observation.update(complete=False,status="unresolved_incomplete")
    def value(key): return documents[key]
    def pin(key): return {k:plan["data"][key][k] for k in ("bytes","sha256")}
    def api(actual,label,role):
        matches=[c for c in actual["progress"]["api_calls"] if c["label"]==label]
        need(len(matches)==1,"one_original_completed_word_API")
        row=matches[0];name=label+".json"
        need(row["role"]==role and all(row[k] is True for k in ("attempted","returned","saved"))
             and "failure" not in row and row["output_file"]==name
             and identical(row["output_identity"],pin("word/"+name)),
             "same_full_saved_word_API_identity")
        saved=value("word/"+name)
        need(saved["observation"]["complete"] is True
             and identical(saved["observation"],actual["progress"]["word_API_observations"][label]),
             "full_original_API_observation_not_a_compact_success_flag")
        return saved
    try:
        plan,plan_pin=book.json(root/"execution/ROBUST_WORD_INPUTS.json",limit=1<<17)
        word_input,unused=book.json(root/"execution/WORD_STAGE_INPUTS.json",WORD_INPUT,1<<14)
        names=fixed_names()
        extras={"original/"+str(s) for s in SEEDS}|{"E96/"+str(s) for s in SEEDS}|{"E96/manifest"}
        need(plan["schema"]=="hepta.e96.robust-word.endpoint-inputs.v1"
             and plan["seed_order"]==list(SEEDS) and plan["k"]==list(range(8))
             and plan["radius"]=="1/16" and plan["epsilon"]==[1,512] and plan["eta"]==5
             and plan["box_norm"]=="infinity" and set(plan["data"])=={"word/"+n for n in names}|extras
             and len(plan["data"])==70 and plan["one_pass_bytes"]==
                 sum(v["bytes"] for v in plan["data"].values())<=15<<20,
             "complete_predeclared_word_source_and_capacity")
        terminal(plan["actual_word_H"])
        need(identical(plan["word_source_manifest"],WORD_SOURCE)
             and plan["word_source_commit"]=="4d0a4c437b42a4fa57e1033ef2bf6af760dc5524",
             "fixed_published_word_program")
        paths=[v["path"] for v in plan["data"].values()]
        need(len(set(paths))==70 and all(Path(p).is_absolute() for p in paths),"seventy_unique_absolute_sources")
        for name in names:
            need(plan["data"]["word/"+name]["path"]==str(WORD_ROOT/name),"same_actual_word_output_root")
        for key,spec in sorted(plan["data"].items()):
            checkpoint()
            is_json=spec["path"].endswith(".json")
            if is_json:
                raw,observed=book.read(Path(spec["path"]),spec,8<<20,True)
                documents[key]=strict(raw)
            else:
                need(key in {"word/EVENTS.jsonl.gz","word/RESERVATIONS.jsonl.gz"},"only_two_pinned_gzip_sources")
                observed=book.read(Path(spec["path"]),spec,8<<20)
            observation["before"][key]=observed
        manifest,actual=value("word/MANIFEST.json"),value("word/RESULT.json")
        need(manifest["schema"]=="hepta.robust-vertex.word-files.v1"
             and set(manifest["files"])==names-{"MANIFEST.json"}
             and all(identical(manifest["files"][n],pin("word/"+n)) for n in manifest["files"]),
             "all_sixty_three_original_output_pins")
        auth=value("word/AUTHORIZATION_COPY.json")
        need(actual["schema"]=="hepta.robust-vertex.word-direct-result.v1" and actual["stage"]=="actual"
             and actual["passed"] is True and actual["failure"] is None
             and actual["source_before_after_equal"] is actual["runtime_before_after_equal"] is True
             and actual["progress"]["cleanup_failures"]==[] and actual["output"]["errors"]==[]
             and actual["new_model_calls"]==actual["new_AD_calls"]==actual["new_LP_calls"]==0
             and actual["formed_parameter_candidates"]==24 and actual["actual_H_terminal_required"] is True
             and identical(actual["source_manifest"],WORD_SOURCE)
             and identical(value("word/SOURCE_BEFORE.json"),value("word/SOURCE_AFTER.json"))
             and identical(value("word/RUNTIME_BEFORE.json"),value("word/RUNTIME_AFTER.json")),
             "actual_complete_word_stage_not_physical_success")
        need(auth["schema"]=="hepta.robust-vertex.word-authorization.v1" and auth["stage"]=="actual"
             and auth["idempotency_key"]=="ndu-e96-robust-word-actual-282018167c22-v1"
             and auth["run_root"]==str(WORD_ROOT) and identical(auth["source_manifest"],WORD_SOURCE)
             and auth["actual_word_stage_authorized"] is True and auth["model_or_AD_authorized"] is False,
             "same_saved_actual_word_authorization")
        expected={key:{k:v[k] for k in ("bytes","sha256")} for key,v in word_input["pins"].items()}
        need(identical(actual["inputs"]["before"],expected) and identical(actual["inputs"]["after"],expected)
             and actual["progress"]["numeric_lineage"]["complete"] is True
             and identical(actual["progress"]["numeric_lineage"]["actual_H"],auth["numeric_actual_H"]),
             "all_sixteen_original_word_inputs_and_numeric_lineage")
        study=actual["study"];progress=actual["progress"]
        need(study["schema"]=="hepta.robust-vertex.word-study.v1" and study["passed"] is True
             and study["all_three_witnesses_admitted"] is True
             and study["completed_forms"]==study["completed_independent_word_checks"]==24
             and study["actual_endpoints_evaluated"] is study["actual_robust_endpoint_evaluated"] is False
             and study["uniform_objective_unchanged"] is True and study["unexposed_data_used"] is False
             and study["epsilon"]==[1,512] and study["eta"]==5 and study["radius"]==[1,16]
             and study["k"]==list(range(8)) and progress["input_admission_complete"] is True
             and len(progress["api_calls"])==54 and progress["active_observation"] is None
             and identical(progress["seed_outcomes"],study["seed_outcomes"]),
             "whole_saved_reference_grid_complete")
        roles=dict(matrix_prepare=6,word_form=24,word_check=24,word_boundary=0)
        accounting=progress["call_accounting"]
        need(identical(accounting["attempted_by_role"],roles)
             and identical(accounting["returned_by_role"],roles)
             and accounting["API_started"]==accounting["completed_saved"]==54,"all_original_word_API_counts")
        e96=value("E96/manifest")
        need(identical(pin("E96/manifest"),E96_MANIFEST)
             and e96["schema"]=="hepta.e96.science-output-manifest.v1","fixed_full_model_identity_source")
        common_ids=None
        for seed in SEEDS:
            checkpoint();label=str(seed);entry=study["seed_outcomes"][label]
            original,reservation=value("original/"+label),value("E96/"+label)
            need(entry["complete"] is True and entry["status"]=="complete" and len(entry["slots"])==8
                 and original["seed"]==reservation["seed"]==seed
                 and original["new_model_calls"]==original["parameter_changes"]==0
                 and identical(pin("original/"+label),expected[label+"/original_words"])
                 and identical(pin("E96/"+label),e96["files"]["science/"+label+"/E96_RESERVATION.json"]),
                 "same_original_checkpoint_word_and_role_artifacts")
            fixed=reservation["fixed_weight_binding"];identity=fixed["full_model_identity"]
            need(len(identity)==21 and identical(original["original_checkpoint_pin"],fixed["STEP600"])
                 and identical(identity["parameter::theta.image_refiner__2__bias"],original["old_role"])
                 and identical(identity["parameter::theta.image_refiner__0__bias"],original["new_role"]),
                 "both_original_bias_roles_and_all_twenty_one_parameters_buffers")
            models[label]=dict(identity=identity,old_bias_hex=original["old_bias_hex"],
                new_bias_hex=original["new_bias_hex"],checkpoint_pin=original["original_checkpoint_pin"])
            matrices=[]
            for role in ("producer_matrix","verifier_matrix"):
                saved=api(actual,"S"+label+"_"+role,"matrix_prepare")
                need(saved["schema"]=="hepta.robust-vertex.word-preparation.v1" and saved["seed"]==seed
                     and saved["role"]==role and saved["complete"] is True
                     and saved["observation"]["status"]=="full_matrix_prepared","two_complete_original_matrices")
                matrices.append(saved["root_denominator_bits"])
            need(matrices[0]==matrices[1]<=16384,"same_exact_uniform_root_denominator_profile")
            tables[seed]=[];details=[]
            for k in range(8):
                prefix="S"+label+"_k"+str(k);item=entry["slots"][k]
                formed=api(actual,prefix+"_form","word_form");checked=api(actual,prefix+"_check","word_check")
                slot=formed["slot"];source=dict(file=prefix+"_form.json",identity=pin("word/"+prefix+"_form.json"))
                need(formed["schema"]=="hepta.robust-vertex.saved-word-form.v1"
                     and formed["observation"]["status"]=="formed"
                     and checked["schema"]=="hepta.robust-vertex.saved-word-check.v1"
                     and checked["observation"]["status"]=="verified" and checked["complete"] is True
                     and checked["seed"]==seed and checked["k"]==k
                     and identical(checked["source_form"],source)
                     and checked["independent_full_2048_rows"] is True
                     and checked["actual_endpoints_evaluated"] is False
                     and item["k"]==k and identical(item["form"],source)
                     and identical(item["check"],dict(file=prefix+"_check.json",identity=pin("word/"+prefix+"_check.json"))),
                     "every_durable_form_and_independent_check_pair")
                need(slot["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
                     and slot["seed"]==seed and slot["k"]==k and type(slot["qualified"]) is bool
                     and slot["status"] in WORD_STATUS and slot["qualified"] is (slot["status"]=="word_reference_qualified")
                     and slot["qualified"] is item["qualified"] is checked["qualified"]
                     and slot["status"]==item["status"]==checked["reference_status"]
                     and slot["reference_rows_checked"]==2048
                     and slot["all_original_rows_rechecked_on_actual_stored_step"] is True
                     and slot["epsilon"]==[1,512] and slot["eta"]==5 and slot["box_norm"]=="infinity"
                     and len(slot["actual_steps"])==len(slot["rounded_bias_hex"])==96
                     and len(slot["hard_bounds"])==1536 and len(slot["root_bounds"])==512
                     and slot["old_original_bias_hex"]==original["old_bias_hex"]
                     and slot["new_original_bias_hex"]==original["new_bias_hex"],
                     "same_complete_word_slot_with_rejections_and_unknowns")
                if common_ids is None:common_ids=slot["input_ids"]
                need(slot["input_ids"]==common_ids and len(common_ids)==len(set(common_ids))==512,
                     "one_original_training_input_order")
                tables[seed].append(slot);details.append(dict(k=k,qualified=slot["qualified"],status=slot["status"],
                    form=source,check=item["check"]))
            observation["seeds"][label]=dict(complete=True,slots=details)
        need(study["qualified_slots"]==sum(v["qualified"] for rows in tables.values() for v in rows)
             and study["all_slots_qualified"] is all(v["qualified"] for rows in tables.values() for v in rows),
             "exact_saved_grid_classification_not_assumed_all_true")
    except BaseException as error:fail(error)
    finally:
        if plan is not None:
            for key in sorted(observation["before"]):
                try:observation["after"][key]=book.read(Path(plan["data"][key]["path"]),plan["data"][key],8<<20)
                except BaseException as error:fail(error)
        for path,pin_,limit in ((root/"execution/WORD_STAGE_INPUTS.json",WORD_INPUT,1<<14),
                               (root/"execution/ROBUST_WORD_INPUTS.json",plan_pin,1<<17)):
            if pin_ is not None:
                try:book.read(path,pin_,limit)
                except BaseException as error:fail(error)
        try:
            need(identical(observation["before"],observation["after"]),"same_complete_word_sources_after")
            if primary is None:
                need(len(book.events)==144 and len(tables)==3
                     and all(v["complete"] and v["close_returned"] for v in book.events),"complete_admission_reads")
            checkpoint()
        except BaseException as error:fail(error)
        observation.update(IO=book.report(),wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
    if primary is not None:raise primary
    sources=dict(schema="hepta.e96.robust-word.endpoint-sources.v1",input_plan=plan_pin,
        files=observation["before"],word_actual_H=plan["actual_word_H"],word_source_manifest=WORD_SOURCE,
        radius="1/16",box_norm="infinity",epsilon=[1,512],eta=5,old64_and_new32_same_STEP600=True,
        all_24_word_results_consumed=True,new_word_form_or_verification_calls=0,
        physical_admission_relies_on_complete_fixed_upstream_H=True,no_USPS_result_selection=True)
    try:
        packet=candidate_packet(tables,sources,models)
        count=len((json.dumps(packet,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode())
        need(count<=1<<24,"candidate_plan_inside_original_single_JSON_cap")
        observation["candidate_plan_bytes"]=count
        checkpoint()
    except BaseException as error:
        fail(error)
        raise
    finally:
        observation.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
    observation.update(complete=True,status="admitted_saved_actual_word_stage")
    return tables,sources,models


def candidate_packet(tables,sources,models):
    return dict(schema="hepta.e96.fixed-robust-word-candidates.v1",
        candidates={str(seed):tables[seed] for seed in SEEDS},source_bindings=sources,
        model_bindings=models,reference_method="saved_numeric_direction_exact_actual_word_rows",
        parameter_dimension=96,radius="1/16",box_norm="infinity",mean_path_MAC_hard_constraint=True,
        k=list(range(8)),schedule="k-major_then_seed_ascending",
        new_model_evaluations_here=0,new_gradient_calls=0)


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
         "same_full_saved_word_admission_twice")
    return dict(equal_nontiming_fields=True,child=saved,parent=independent,costs_are_separate=True,
                new_model_AD_LP_or_word_verification_calls=0)
