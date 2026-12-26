"""Read-only exact-record and successful-process gate."""
from collections import Counter
import json
from pathlib import Path
from qualified_io import regular_bytes,check_index,digest
from admission import load_json

def verify_inner(root,plan,source_sha,executor_sha,commit,job):
    root=Path(root)
    if (root/"FAILURE.json").exists():
        raise ValueError("Failure marker cannot be admitted")
    manifest=load_json(root/"FILE_MANIFEST.json")
    if manifest.get("finalization_errors")!=[]:
        raise ValueError("Manifest finalization error")
    check_index(root,manifest["files"],("FILE_MANIFEST.json",))
    admission=load_json(root/"ADMISSION.json")
    process=load_json(root/"PROCESS.json")
    result=load_json(root/"RESULT.json")
    closed=load_json(root/"JOURNAL_CLOSE.json")
    retention=load_json(root/"RETENTION_STATE.json")
    identity={"source_manifest":source_sha,"executor_manifest":executor_sha,
        "commit":commit,"runtime_job_id":job,"profile":plan["profile"]}
    for value in (admission,process,result,closed):
        if any(value.get(k)!=v for k,v in identity.items()):
            raise ValueError("Successful material identity differs")
    actual_env=admission["environment"];l=plan["limits"]
    required_limits={"RLIMIT_CPU":[l["cpu_soft_seconds"],l["cpu_hard_seconds"]],
        "RLIMIT_AS":[l["child_as_bytes"]]*2,"RLIMIT_FSIZE":[l["child_fsize_bytes"]]*2}
    if actual_env["limits_actual"]!=required_limits or actual_env["limits_requested"]!=required_limits or actual_env["nice"]!=l["nice"]:
        raise ValueError("Actual child limits differ")
    if process.get("status")!="PASSED" or process.get("error") is not None or process.get("finalization_errors")!=[]:
        raise ValueError("Inner successful process required")
    if result.get("passed") is not True or closed.get("closed") is not True:
        raise ValueError("Complete successful RESULT and journal required")
    if retention["failures"] or retention["completed"]!=325 or retention["attempted"]!=325:
        raise ValueError("All 325 complete actual retention calls required")
    if retention["last_stage"]!="qualification_final" or closed["records"]!=325:
        raise ValueError("Final record is missing")
    names=[f"{i:06d}.json" for i in range(325)]
    if sorted(retention["members"])!=names:
        raise ValueError("Complete fixed record membership required")
    records_root=root/"records";check_index(records_root,retention["members"])
    from risk_exact_records import decode,canonical_bytes
    stages=Counter();group_names=[];group_intents=[];calls=Counter()
    returned=Counter();exceptions=Counter();summary=None;final=None
    for i,name in enumerate(names):
        raw=regular_bytes(records_root/name,l["record_max_bytes"])
        value=decode(json.loads(raw))
        if canonical_bytes(value)!=raw or type(value.get("sequence")) is not int or value["sequence"]!=i:
            raise ValueError("Canonical exact record or sequence differs")
        stage=value["stage"];stages[stage]+=1
        if stage=="group_intent":
            group_intents.append(value["name"])
        elif stage=="group_result_before_assert":
            if value["row"]["passed"] is not True:
                raise ValueError("A group did not pass")
            group_names.append(value["row"]["name"])
        elif stage=="wrapper_request":
            calls[value["label"]]+=1
        elif stage=="wrapper_returned_before_assert":
            returned[value["label"]]+=1
        elif stage=="wrapper_exception":
            exceptions[value["label"]]+=1
        elif stage=="qualification_result_before_assert":
            summary=value["result"]
        elif stage=="qualification_final":
            final=value
    if group_names!=plan["groups"] or group_intents!=plan["groups"]:
        raise ValueError("Fixed 32 group membership or order differs")
    if summary is None or final is None or summary["passed"] is not True or final["error"] is not None:
        raise ValueError("Complete original answer/final absent")
    if summary["counts"]!=summary["expected_counts"] or summary["calls"]!=summary["expected_calls"]:
        raise ValueError("Frozen actual counts differ")
    if final["counts"]!=summary["counts"] or final["calls"]!=summary["calls"] or final["records_before_final"]!=324:
        raise ValueError("Final actual prefix differs")
    if summary["records_before_summary"]!=323 or summary["expected_total_records_if_finalized"]!=325:
        raise ValueError("Fixed summary/final positions differ")
    c=summary["counts"];e=plan["expected"]
    mapping={"groups_started":"groups","groups_completed":"groups",
        "wrapper_attempts":"wrapper_attempts","wrapper_returned":"normal_returns",
        "expected_exceptions":"expected_exceptions",
        "reference_grid_completions":"independent_grid_completions",
        "reference_grid_points":"independent_grid_points",
        "reference_f64_decodes":"independent_reference_word_decodes",
        "producer_final_records":"producer_final_records",
        "word_decodes_returned":"producer_word_decodes_returned",
        "quantizations_returned":"producer_quantization_divisions_returned",
        "endpoint_returned":"producer_endpoints_returned",
        "gate_computations_returned":"producer_gate_computations_returned",
        "producer_retention_errors":"producer_retention_errors_injected_after_saved_payload"}
    if set(c)!=set(mapping) or any(type(c[k]) is not int or c[k]!=e[v] for k,v in mapping.items()):
        raise ValueError("Full protocol count mapping differs")
    if stages["wrapper_request"]!=60 or stages["wrapper_returned_before_assert"]!=40 or stages["wrapper_exception"]!=20 or stages["producer_prefix"]!=125 or stages["independent_reference_prefix"]!=14:
        raise ValueError("Durable record categories differ")
    for label,row in summary["calls"].items():
        if (calls[label],returned[label],exceptions[label])!=(row["attempted"],row["returned"],row["expected_errors"]):
            raise ValueError("Call accounting differs from durable records")
    if result["counts"]!=c or result["calls"]!=summary["calls"] or result["groups"]!=group_names:
        raise ValueError("Public projection differs from complete original answer")
    if result["complete_answer_record"]!="records/000323.json" or result["complete_answer_identity"]!=retention["members"]["000323.json"]:
        raise ValueError("Complete-answer binding differs")
    if sum(x["bytes"] for x in retention["members"].values())!=retention["bytes"] or retention["bytes"]>l["records_total_bytes"]:
        raise ValueError("Actual retained-byte accounting differs")
    return {"passed":True,"records":325,"groups":32,"stage_counts":dict(stages),
        "counts":c,"calls":summary["calls"],**identity,
        "science_file_manifest_sha256":digest(regular_bytes(root/"FILE_MANIFEST.json",4194304))}
