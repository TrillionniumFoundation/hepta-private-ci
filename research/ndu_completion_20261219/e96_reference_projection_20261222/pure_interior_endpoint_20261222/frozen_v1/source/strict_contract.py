"""Metadata-only strict-direction contract; no solver, model or numerical evaluator."""
SEEDS=(7103,8207,9301)
PROFILE="normalized_four_reference_maxmin_strict"
S2_SOURCE="3ae2ff5599c6c937aaac037f99fd60c5f5f2b0f6"
S2_FREEZE="29554c626bad52890a593a9788da5c34896eeca24feab50e69994d303333a019"
OLD_DIRECTION_PUBLICATION="f4741968fb1a451d48f4420136f253fd7ac0bdcf"
ADMISSION_PLAN=dict(schema="hepta.strict-margin.endpoint-admission-plan.v1",
    logical_documents=33,maximum_read_attempts=66,maximum_read_reserved_bytes=8388608,
    maximum_document_bytes=1048576,small_document_bytes=65536,
    fraction_bit_cap=16384,checked_values_per_instance=20000,
    instances=dict(input_parse=3,independent_proof=3,independent_slot=24),
    new_LP_solves=0,new_slot_formations=0,new_models=0,new_gradients=0,
    scope="Each child/parent separately; checked Fraction results and full reads, not total CPU or MAC.")

def need(ok,name):
    if not ok:
        raise ValueError(name)

def pin(value):
    need(type(value) is dict and set(value)=={"bytes","sha256"}
         and type(value["bytes"]) is int and 0<=value["bytes"]<=1048576
         and type(value["sha256"]) is str and len(value["sha256"])==64
         and all(c in "0123456789abcdef" for c in value["sha256"]),"bounded_exact_input_pin")
    return value

def documents():
    names={"fixed_directions/CERTIFICATE_"+str(s)+".json" for s in SEEDS}
    names|={"fixed_directions/CANDIDATE_"+str(s)+"_"+str(k)+".json" for s in SEEDS for k in range(8)}
    names|={"fixed_references/CERTIFICATE_"+str(s)+".json" for s in SEEDS}
    return names|{"fixed_directions/PUBLICATION.json","fixed_directions/PARENT_RESULT.json"}

def index_check(index):
    need(type(index) is dict and set(index)=={"schema","files","no_new_model_or_LP_execution"}
         and index["schema"]=="hepta.strict-margin.endpoint-direction-index.v1"
         and index["no_new_model_or_LP_execution"] is True
         and type(index["files"]) is dict and set(index["files"])==documents(),
         "closed_32_documents_plus_index")
    for value in index["files"].values():pin(value)

def publication_check(receipt,parent,index):
    index_check(index)
    need(receipt["schema"]=="hepta.strict-margin.direction-publication-receipt.v1"
         and receipt["complete_direction_preparation"] is True
         and receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and receipt["kernel_final_waitid"]=="ECHILD"
         and all(receipt[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof","all_content_and_blob_equal"))
         and receipt["publication"]==receipt["actual_ref_commit"]
         and type(receipt["publication"]) is str and len(receipt["publication"])==40
         and all(c in "0123456789abcdef" for c in receipt["publication"])
         and receipt["parent_result"]==index["files"]["fixed_directions/PARENT_RESULT.json"],
         "actual_completed_strict_S2_and_normal_ref")
    need(parent["schema"]=="hepta.strict-margin.direction-parent.v1" and parent["phase"]=="directions"
         and parent["passed"] is True and parent["first_error"] is None
         and type(parent["child_exit_code"]) is int and parent["child_exit_code"]==0
         and parent["timed_out"] is False and parent["source_and_runtime_unchanged"] is True
         and parent["before"]==parent["after"]
         and parent["adopted"]["complete"] is True and parent["adopted"]["final_waitid"]=="ECHILD"
         and parent["adopted"]["observed"]==[],"complete_owned_strict_S2_parent")
    v=parent["verification"]
    need(v["checked_seeds"]==list(SEEDS) and type(v["checked_slot_records"]) is int
         and v["checked_slot_records"]==24 and type(v["exact_reference_proofs"]) is int
         and v["exact_reference_proofs"]==3 and type(v["formed_word_slots"]) is int
         and v["formed_word_slots"]==24
         and all(type(v[k]) is int and v[k]==0 for k in
             ("new_LP_solves","new_cost_extractions","new_endpoint_calls","new_gradients","new_models"))
         and v["IO"]["complete_saved_IO"] is True,"all_actual_S2_parent_proof_and_slot_checks")
    need(receipt["source_publication"]==parent["before"]["source"]["publication"]==S2_SOURCE
         and receipt["source_freeze_sha256"]==
             parent["before"]["source"]["files"]["SOURCE_FREEZE.json"]["sha256"]==S2_FREEZE,
         "same_fixed_strict_S2_source_provenance")
    scientific={name.removeprefix("fixed_directions/"):value for name,value in index["files"].items()
                if name.startswith("fixed_directions/") and
                PathName(name).startswith(("CERTIFICATE_","CANDIDATE_"))}
    need(receipt["files"]==scientific,"exact_published_three_proofs_and_24_wrappers")

def PathName(name):
    return name.rsplit("/",1)[-1]

def proof_counts(report):
    need(type(report) is dict and set(report)=={"checked_attempted","checked_returned",
         "maximum_fraction_bits","fraction_bit_cap","checked_value_cap","scope"},
         "proof_counter_fields")
    need(all(type(report[k]) is int for k in ("checked_attempted","checked_returned",
         "maximum_fraction_bits","fraction_bit_cap","checked_value_cap"))
         and 0<=report["checked_attempted"]==report["checked_returned"]<=20000
         and 0<=report["maximum_fraction_bits"]<=16384
         and report["fraction_bit_cap"]==16384 and report["checked_value_cap"]==20000
         and type(report["scope"]) is str,"complete_proof_counter_caps")

def fees(record):
    need(all(type(record[k]) is int and record[k]>=0 for k in ("wall_ns","cpu_ns")),
         "nonnegative_actual_admission_fees")

def observed(record,status,qualified=None):
    need(record["complete"] is True and record["status"]==status,"complete_admission_observation")
    proof_counts(record["fraction_checks"]);fees(record)
    if qualified is not None:
        need(record["qualified"] is qualified,"same_boolean_slot_qualification")
