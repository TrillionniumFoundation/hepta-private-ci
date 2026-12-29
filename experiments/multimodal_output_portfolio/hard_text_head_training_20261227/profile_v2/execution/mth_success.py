"""Independent saved-result success gate. It does not import the candidate."""
import json
from actor72_io import read,record


def validate(out,source_files,source_sha,executor_sha,commit,protocol):
    result=json.loads(read(out/"RESULT.json",16<<20))
    process=json.loads(read(out/"PROCESS.json",16<<20))
    readback=json.loads(read(out/"COMPLETE_RETURN_READBACK.json",16<<20))
    counts=json.loads(read(out/"ACTUAL_COUNTS.json",16<<20))
    close=json.loads(read(out/"CLOSE_RETURN.original.json",16<<20))
    after=json.loads(read(out/"SOURCE_AFTER.json",1<<20))
    imports=json.loads(read(out/"IMPORTED_SOURCES.json",1<<20))
    setup={"source":True,"environment":True,"native_copy_admitted":True,"study_returned":True,
        "owner_words_saved":True,"group_closed":True,"complete_readback":True}
    if (result["schema"]!="ndu.missing-text.actual.v1" or result["passed"] is not True
            or result["published_commit"]!=commit or result["source_manifest_sha256"]!=source_sha
            or result["executor_manifest_sha256"]!=executor_sha or process["status"]!="PASSED"
            or process["error"] is not None or process["finalization_errors"]!=[] or process["setup"]!=setup
            or process["scientific_return_received"] is not True or counts["setup"]!=setup
            or process["automatic_retry"] is not False or result["automatic_adoption"] is not False
            or result["original_G_status"]!="FAILED" or result["new_target_source_reads"]!=0
            or result["new_QVI_encoder_VJP_FD_compile"]!=0 or result["training_rows_only"]!=[8,9]):
        raise ValueError("Complete distinct actual experiment and frozen original failure")
    expected=protocol["named_calls"]; total=sum(expected.values()); c=counts["counts"]
    if total!=1063 or result["actual_named_counts"]["actual_returned_calls"]!=total:
        raise ValueError("All fixed1063 operations")
    wanted={"missing_text:"+k:{"requested":n,"attempted":n,"returned":n,"failed":0,"refused_before_call":0}
            for k,n in expected.items()}
    if (c["calls"]!=wanted or any(c[k]!=total for k in
            ("actual_returned_calls","recorded_return_calls","durable_return_calls"))
            or c["pending_return_ids"] or c["logging_errors"] or c["open_call_ids"]
            or readback["actual_return_roles"]!=expected or readback["actual_return_count"]!=total
            or readback["passed"] is not True or result["complete_return_readback"]!=readback):
        raise ValueError("Actual/recorded/durable operation ledgers and original-readback agreement")
    if (not 2329<=readback["capture_count"]<=2455 or readback["events"]!=2
            or readback["frames"]!=readback["capture_count"]+2
            or close["status"]!="ACKNOWLEDGED_COMPLETE" or close["error"] is not None
            or close["storage_failed"] is not False
            or close["captures_durable"]!=readback["capture_count"]
            or close["frontier"]["durable_frames"]!=readback["frames"]
            or readback["native_commands"]!=["HELLO"]+["LINEARIZE"]*40+["QUIT"]
            or readback["native_terminal"]["exit_code"]!=0 or readback["native_terminal"]["failed"]):
        raise ValueError("All native40 primal laws and complete grouped return prefix")
    if not 0<=result["work_wall_seconds"]<protocol["resources"]["science_seconds"]:
        raise ValueError("Original complete work deadline")
    if (result["pure4_cases"]!=["P01_ASCII94","P02_UTF8_target_length","P03_shared94","P04_identical_refusal"]
            or result["pure4_all_passed"] is not True):
        raise ValueError("Exactly the four independent finite checks")
    seal=result["complete_generation_seal"]
    if (seal["bundles"]!=46 or seal["payloads"]!=184 or seal["complete_payload_readback"] is not True
            or seal["new_target_source_reads"]!=0
            or not readback["generation_seal_frame"]<readback["scoring_target_release_frame"]<readback["acceptance_summary_frame"]):
        raise ValueError("Complete184 hard payloads read back before scoring release")
    names={"base_dynamic","base_static","shared_dynamic","shared_static","strong_static"}
    objectives=result["actual_objectives"]
    if set(objectives)!=names or sum(x["new_native_forward_scalars"] for x in objectives.values())!=40:
        raise ValueError("All original/new dynamic and static objectives")
    for name,o in objectives.items():
        if o["old_factors_reused"]!=0 or o["new_native_forward_scalars"]!=(20 if name.endswith("dynamic") else 0):
            raise ValueError("Only two fresh dynamic primal backups, no old factors")
    owners=json.loads(read(out/"OWNER_ARCHIVE_IDENTITIES.json",65536))
    if set(owners)!={"shared_all_paths","independent_strong_static"} or set(result["proposals"])!=set(owners):
        raise ValueError("Exactly the fixed two proposed parameter owners")
    for name,row in owners.items():
        if (row["words"]!=829287 or len(row["block_names"])!=23 or row["all_words_read_back"] is not True
                or row["automatic_adoption"] is not False
                or record(out/row["file"],16<<20)!={k:row[k] for k in ("bytes","sha256")}
                or result["proposals"][name]["owner_archive"]!=row):
            raise ValueError("All candidate parameter words saved without adoption")
    if after!={"files":source_files,"unchanged":True}:
        raise ValueError("Exact whole source after scientific return")
    for name,row in imports.items():
        if row["relative"] not in source_files or {k:row[k] for k in ("bytes","sha256")}!=source_files[row["relative"]]:
            raise ValueError("Complete actual import/source binding")
    return {"passed":True,"fixed_named_returns":total,"hard_bundles":46,"hard_payloads":184,
        "fresh_native_LINEARIZE":40,"new_native_VJP":0,"new_compile":0,
        "candidate_gain_not_required_for_experiment_success":True,
        "actual_proposal_outcomes":{k:{"supported":v["proposal_supported"],"reason":v["reason"],
            "changed_words":v["changed_words"]} for k,v in result["proposals"].items()},
        "automatic_adoption":False,"original_G_status":"FAILED"}
