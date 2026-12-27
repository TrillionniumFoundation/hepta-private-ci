"""Stdlib-only complete pure8 output gate; the reader label alone is insufficient."""
from pathlib import Path
from outer_support import record
from n4_return_pack import parse_json,admit_group_checkpoint

def validate(root,protocol,source_files,source_sha,commit,input_pin):
    root=Path(root)
    get=lambda name:parse_json((root/name).read_bytes())
    process=get("PROCESS.json");result=get("RESULT.json");counts=get("ACTUAL_COUNTS.json")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("complete_qualification_verified") is not True
        or process.get("error") is not None or process.get("finalization_errors")!=[]
        or get("SOURCE_AFTER.json")!={"files":source_files,"unchanged":True}
        or result.get("schema")!="natural400.readout-pure-qualification.v1"
        or result.get("passed") is not True or result.get("source_manifest_sha256")!=source_sha
        or result.get("published_commit")!=commit or result.get("input_binding")!=input_pin
        or result.get("typed_registry")!=protocol["typed_registry"]
        or result.get("all_49_typed_originals_verified") is not True
        or result.get("recording_profile")!="pure_research_group_commit_v4"
        or result.get("old_per_call_durable_semantics_inherited") is not False):
        raise ValueError("Actual source, complete process and finalization are required")
    for key in ("new_storage_qualification_calls","full_tree_calls","native_C0_calls",
                "head_calls","foundation_calls","bank_or_target_reads","training_updates"):
        if result.get(key)!=0:raise ValueError("Only the eight local readout cases")
    kernel=result["candidate_result"]
    if (kernel!=get("KERNEL_RESULT.original.json")
        or kernel.get("schema")!="natural400.learned-readout.pure-cases.v1"
        or kernel.get("passed") is not True or kernel.get("counts")!=protocol["expected_calls"]
        or kernel.get("records_before_final")!=48 or kernel.get("records_expected_on_normal_completion")!=49
        or kernel.get("models")!=0 or kernel.get("physical_rollouts")!=0
        or kernel.get("head_matmuls")!=0 or kernel.get("native_C0_calls")!=0 or kernel.get("target_reads")!=0):
        raise ValueError("Original fixed qualifier return")
    rows=kernel.get("cases")
    if type(rows) is not list or len(rows)!=8 or [r.get("name") for r in rows]!=protocol["cases"]:
        raise ValueError("Eight complete ordered case returns")
    for row in rows:
        name=row["name"]
        if (row.get("passed") is not True or set(row.get("checks",{}))!=set(protocol["required_checks"][name])
            or any(v is not True for v in row["checks"].values())
            or row.get("actual_counts")!=protocol["expected_case_counts"][name]):
            raise ValueError("Fixed case checks and actual cumulative counts: "+name)
    if get("CASE_REPORTS_RETURNED.json")!=rows:raise ValueError("Case copies differ from the original complete return")
    actual=counts["counts"]
    if actual!=result["actual_counts"] or actual!=process["actual_counts"]:
        raise ValueError("Actual counts differ between complete controls")
    for key,n in protocol["expected_callback_counts"].items():
        if actual.get(key)!=n:raise ValueError("Returned callback count differs: "+key)
    if (actual.get("complete_qualifier_counts")!=protocol["expected_calls"]
        or actual.get("pending_callback") is not None
        or actual.get("request_callback_refused_before_call")!=[]
        or actual.get("request_returned_but_computation_outcome_unknown")!=[]):
        raise ValueError("Unobserved attempted work cannot be counted as a completed call")
    callbacks=actual["observed_callbacks"]
    if len(callbacks)!=49 or [r.get("name") for r in callbacks]!=protocol["capture_names"]:
        raise ValueError("All 49 capture callbacks required")
    for i,row in enumerate(callbacks,1):
        if row!={"name":protocol["capture_names"][i-1],"sequence":i,
                 "capture_returned":True,"fingerprint_returned":True,"callback_returned":True}:
            raise ValueError("Complete callback state differs")
    readback=get("TYPED_READBACK_RETURN_BEFORE_ASSERT.json")
    expected=get("ORIGINAL_FINGERPRINT_INDEX.json")
    if (readback.get("schema")!="natural400.readout-complete-typed-readback.v1"
        or readback.get("passed") is not True or readback.get("record_count")!=49
        or readback.get("constructors_or_tape_validation_replayed")!=0
        or readback.get("model_calls")!=0 or readback.get("single_whole_file_scan") is not True
        or readback.get("all_referenced_array_words_read") is not True
        or result["readback_file"]!=record(root/"TYPED_READBACK_RETURN_BEFORE_ASSERT.json")
        or get("TYPED_READBACK_PREFIX.json")!=readback["records"]
        or len(expected)!=49 or len(readback["records"])!=49
        or [r["name"] for r in expected]!=protocol["capture_names"]):
        raise ValueError("Full typed original readback, not a scalar-only report")
    close=get("records/GROUP_CLOSE.json")
    record(root/"records"/"GROUP_CLOSE.json") # Includes single-link regular-file admission.
    admit_group_checkpoint(close)
    if (close.get("schema")!="hepta.pure-group-close.v4"
        or close.get("status")!="ACKNOWLEDGED_COMPLETE" or close.get("error") is not None
        or close.get("storage_failed") is not False or close!=get("CLOSE_RETURN.original.json")
        or close["file"]!={"name":"RETURNS.frames",**record(root/"records"/"RETURNS.frames")}
        or close["captures_recorded"]!=49 or close["captures_durable"]!=49
        or close["events_recorded"]!=0 or close["events_durable"]!=0
        or close["failed_frames_recorded"]!=0 or close["failed_frames_durable"]!=0
        or close["frontier"]["durable_frames"]!=49 or close["frontier"]["completed_frames"]!=49
        or close["frontier"]["closed"] is not True or close["frontier"]!=actual["frontier"]
        or (root/"records"/"STORAGE_FAILURE.json").exists()
        or any((root/"records").glob(".*.pending"))):
        raise ValueError("Actual complete durable frontier and close metadata required")
    checkpoint={"name":"GROUP_CLOSE.json",**record(root/"records"/"GROUP_CLOSE.json"),"schema":close["schema"]}
    for i,(want,row) in enumerate(zip(expected,readback["records"]),1):
        if (row.get("name")!=want["name"] or row.get("expected_fingerprint")!=want["fingerprint"]
            or row.get("actual_fingerprint")!=want["fingerprint"] or row.get("passed") is not True
            or row.get("capture_sequence")!=i or row.get("frame_sequence")!=i
            or row.get("durability_checkpoint")!=checkpoint):
            raise ValueError("Every complete typed record identity must match")
    if (get("ENVIRONMENT_AFTER.json").get("all_bound_to_original_or_explicit_three") is not True
        or any(get("FORBIDDEN_IMPORTS_AFTER.json").values())):
        raise ValueError("Unchanged actual runtime and no out-of-scope numerical imports")
    return {"passed":True,"source_manifest_sha256":source_sha,"published_commit":commit,
        "RESULT":record(root/"RESULT.json"),"PROCESS":record(root/"PROCESS.json"),
        "ACTUAL_COUNTS":record(root/"ACTUAL_COUNTS.json"),"GROUP_CLOSE":record(root/"records"/"GROUP_CLOSE.json"),
        "typed_originals_verified":49,"case_checks_verified":sum(len(x["checks"]) for x in rows),
        "cases":protocol["cases"],"counts":protocol["expected_calls"],"new_storage_qualifications":0,
        "outer_child_exit0_complete_archives_and_actual_normal_success_separately_required":True,
        "scope":"Saved small readout qualification; no full-tree, NDU, tariff or natural-quality claim."}
