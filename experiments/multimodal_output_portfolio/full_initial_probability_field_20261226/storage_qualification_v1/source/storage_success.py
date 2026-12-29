"""Interpret saved literal storage outcomes; no NumPy or numerical imports."""
import json
from pathlib import Path
from outer_support import record

def validate(root,protocol,source_files,source_sha,commit,input_pin):
    root=Path(root);process=json.loads((root/"PROCESS.json").read_bytes())
    result=json.loads((root/"RESULT.json").read_bytes())
    after=json.loads((root/"SOURCE_AFTER.json").read_bytes())
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("error") is not None or process.get("finalization_errors")!=[]
        or after!={"files":source_files,"unchanged":True}
        or result.get("schema")!="hepta.initial-law.storage-optimization-pure-qualification.v1"
        or result.get("source_manifest_sha256")!=source_sha
        or result.get("published_commit")!=commit or result.get("input_binding")!=input_pin
        or result.get("passed") is not True or result.get("new_model_calls")!=0
        or result.get("old_qualification_replays")!=0):
        raise ValueError("Complete fixed pure execution/source gate")
    rows=result.get("cases")
    if type(rows) is not list or [r.get("case") for r in rows]!=protocol["cases"] or len(rows)!=8:
        raise ValueError("Eight complete ordered originals")
    expected_faults={"unacknowledged_cache_not_published",
        "request_sync_failure_no_attempt","return_sync_failure_returned_not_acknowledged"}
    for r in rows:
        if (r.get("candidate_pass") is not True or r.get("unexpected_error") is not None
            or r.get("no_model_import_or_call") is not True
            or json.loads((root/("CASE_"+r["case"]+"_RETURN_BEFORE_ASSERT.json")).read_bytes())!=r
            or json.loads((root/"cases"/r["case"]/"RETURN_BEFORE_ASSERT.json").read_bytes())!=r):
            raise ValueError("Actual case retained before assertion")
        if r["case"] in expected_faults:
            if (r["expected_error"]!={"type":"OSError","message":"fixed injected fsync failure"}
                or r.get("close_error",{}).get("type")!="OSError"):
                raise ValueError("Expected genuine storage failure")
        elif r["expected_error"] is not None or r["close_error"] is not None:
            raise ValueError("Unexpected literal failure")
    obs={r["case"]:r["observed"] for r in rows}
    exact={
      "same_words_new_object":{"original_bytes_equal":True,"fresh_word_reads":2,"numpy_saves":1,"cache_hits":1},
      "mutated_same_object":{"first_original":True,"second_actual":True,"numpy_saves":2,"cache_entries":2},
      "shape_and_dtype_separation":{"shapes":[[4],[2,2],[4]],"dtype":["<f8","<f8","<f4"],"numpy_saves":3,"cache_entries":2},
      "unacknowledged_cache_not_published":{"acknowledged":0,"cache_entries":0,"content_entries":0,"failed":True,"fsync_attempted":1,"fsync_returned":0}}
    for name,want in exact.items():
        if obs[name]!=want:raise ValueError("Exact cache outcome: "+name)
    good={"requested":1,"attempted":1,"returned":1,"failed":0,"refused_before_call":0}
    fused=obs["request_and_intent_one_commit"]
    if (fused["inside"]!={"frames":1,"events":0,"request_acknowledged":1,"call_intent":True,"pre_attempt":0}
        or fused["return_equal"] is not True or fused["actual"]["calls"]!={"setup:literal":good}):
        raise ValueError("Atomic request and before-attempt proof")
    tick=obs["tick_intent_stays_durable"]
    if (tick["inside"]!={"frames":1,"events":1,"tag":"call_intent","bound_present":True,"captures":0}
        or tick["return_equal"] is not True or tick["actual"]["calls"]!={"setup:q_step":good}):
        raise ValueError("Tick durable intent unchanged")
    noentry=obs["request_sync_failure_no_attempt"]
    if (noentry["literal_calls"]!=0 or noentry["acknowledged"]!=0 or noentry["actual"]["calls"]!=
        {"setup:literal":{"requested":1,"attempted":0,"returned":0,"failed":0,"refused_before_call":0}}):
        raise ValueError("Request failure did not execute literal function")
    unack=obs["return_sync_failure_returned_not_acknowledged"]
    if (unack["literal_calls"]!=1 or unack["acknowledged"]!=1 or unack["completed_ids"]!=[]
        or unack["actual"]["calls"]!={"setup:literal":good}
        or len(unack["actual"]["logging_errors"])!=1
        or unack["actual"]["logging_errors"][0]["stage"]!="returned_value"):
        raise ValueError("Returned is distinct from acknowledged")
    if (process["setup"].get("pure_case_reports_retained")!=8
        or json.loads((root/"ENVIRONMENT_AFTER.json").read_bytes()).get("all_bound_to_original_or_explicit_three") is not True):
        raise ValueError("Actual eight reports and environment closure")
    return {"passed":True,"source_manifest_sha256":source_sha,"published_commit":commit,
        "RESULT":record(root/"RESULT.json"),"PROCESS":record(root/"PROCESS.json"),
        "cases":protocol["cases"],"case_reports_verified":8,"expected_sync_failures":3,
        "new_model_calls":0,"no_Dense_matrix_execution":True}
