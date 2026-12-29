"""Saved pure-group gate; no NumPy, model or recorder execution."""
import json
from pathlib import Path
from outer_support import record

def validate_independent_originals(case, evidence):
    """Validate every original byte and typed metadata record without NumPy."""
    import hashlib
    expected_files={"BYTES.raw","RETURNS.jsonl"}
    files=evidence.get("files")
    if (evidence.get("schema")!="hepta.independent-case-originals.v2"
        or evidence.get("acknowledged_complete") is not True
        or evidence.get("close_attempted") is not True or evidence.get("errors")!=[]
        or evidence.get("pending_return") is not None
        or type(files) is not list or {x.get("name") for x in files}!=expected_files
        or len(files)!=2):
        raise ValueError("Independent case originals must be closed and acknowledged")
    content={}
    for item in files:
        if (set(item)!={"name","bytes","sha256"} or type(item["bytes"]) is not int
            or not 0<=item["bytes"]<=32<<20):
            raise ValueError("Bounded exact independent file descriptor")
        path=case/"original_returns"/item["name"]
        if record(path)!={k:item[k] for k in ("bytes","sha256")}:
            raise ValueError("Independent original bytes differ")
        content[item["name"]]=path.read_bytes()
    if sum(len(x) for x in content.values())!=evidence.get("bytes") or evidence["bytes"]>32<<20:
        raise ValueError("Independent evidence aggregate bound")
    blobs=evidence.get("blobs");records=evidence.get("records")
    if type(blobs) is not list or type(records) is not list:
        raise ValueError("Complete original byte and return indices")
    descriptors={};cursor=0
    for blob in blobs:
        if (type(blob) is not dict or set(blob)!={"name","offset","bytes","sha256"}
            or blob["name"]!="BYTES.raw" or type(blob["offset"]) is not int
            or type(blob["bytes"]) is not int or blob["offset"]!=cursor or blob["bytes"]<0
            or blob["sha256"] in descriptors):
            raise ValueError("Contiguous unique original byte index")
        raw=content["BYTES.raw"][cursor:cursor+blob["bytes"]]
        if len(raw)!=blob["bytes"] or hashlib.sha256(raw).hexdigest()!=blob["sha256"]:
            raise ValueError("Original byte segment differs")
        descriptors[blob["sha256"]]=blob;cursor+=blob["bytes"]
    if cursor!=len(content["BYTES.raw"]):raise ValueError("Unindexed original byte tail")
    def references(value,depth=0):
        if depth>256:raise ValueError("Original evidence depth")
        if type(value) is dict:
            if value.get("name")=="BYTES.raw":
                if descriptors.get(value.get("sha256"))!=value:raise ValueError("Original byte reference differs")
            for child in value.values():references(child,depth+1)
        elif type(value) is list:
            for child in value:references(child,depth+1)
    def pairs(items):
        value={}
        for key,item in items:
            if key in value:raise ValueError("Duplicate original JSON key")
            value[key]=item
        return value
    cursor=0
    for sequence,item in enumerate(records,1):
        if (type(item) is not dict or set(item)!={"sequence","label","name","offset","bytes","sha256"}
            or item["name"]!="RETURNS.jsonl" or type(item["sequence"]) is not int
            or item["sequence"]!=sequence or type(item["label"]) is not str
            or type(item["offset"]) is not int or item["offset"]!=cursor
            or type(item["bytes"]) is not int or not 0<item["bytes"]<=1<<20):
            raise ValueError("Ordered complete return descriptor")
        raw=content["RETURNS.jsonl"][cursor:cursor+item["bytes"]]
        if (len(raw)!=item["bytes"] or not raw.endswith(b"\n")
            or hashlib.sha256(raw).hexdigest()!=item["sha256"]):
            raise ValueError("Complete returned metadata differs")
        value=json.loads(raw,object_pairs_hook=pairs,
            parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite original JSON")))
        if set(value)!={"sequence","label","value"} or value["sequence"]!=sequence or value["label"]!=item["label"]:
            raise ValueError("Original sequence or label differs")
        references(value["value"]);cursor+=item["bytes"]
    if (cursor!=len(content["RETURNS.jsonl"]) or len(records)!=evidence.get("sequence")
        or len(records)!=evidence.get("recorded_returns")
        or len(records)!=evidence.get("durably_retained_returns")):
        raise ValueError("Partial return tail cannot satisfy the case gate")



def validate(root,protocol,source_files,source_sha,commit,input_pin):
    root=Path(root)
    process=json.loads((root/"PROCESS.json").read_bytes())
    result=json.loads((root/"RESULT.json").read_bytes())
    after=json.loads((root/"SOURCE_AFTER.json").read_bytes())
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
        or process.get("error") is not None or process.get("finalization_errors")!=[]
        or after!={"files":source_files,"unchanged":True}
        or result.get("schema")!="hepta.initial-law.group-commit-pure-qualification.v4r2"
        or result.get("source_manifest_sha256")!=source_sha or result.get("published_commit")!=commit
        or result.get("input_binding")!=input_pin or result.get("passed") is not True
        or result.get("new_model_calls")!=0 or result.get("old_pure8_replayed") is not False
        or result.get("original_partial_cases_reexecuted")!=6
        or result.get("new_case_executions")!=10 or result.get("two_producer_case_executions")!=16
        or result.get("old_per_tick_durable_semantics_inherited") is not False):
        raise ValueError("Complete fixed pure source/process gate")
    rows=result.get("cases")
    if type(rows) is not list or [r.get("case") for r in rows]!=protocol["cases"] or len(rows)!=10:
        raise ValueError("Ten ordered complete case originals required")
    if (result.get("actual_count_totals")!=protocol["expected_count_totals"]
        or result.get("actual_literal_call_totals")!=protocol["expected_literal_call_totals"]
        or result.get("group_frame_limit")!=32 or result.get("group_byte_limit")!=8<<20
        or result.get("original_maximum_frame_bytes")!=(64<<20)-1):
        raise ValueError("Exact returned counters and group bounds")
    index=json.loads((root/"CASE_REPORT_INDEX.json").read_bytes())
    expected_index=[{"case":row["case"],"name":"cases/"+row["case"]+"/RETURN_BEFORE_ASSERT.json",
        **record(root/"cases"/row["case"]/"RETURN_BEFORE_ASSERT.json")} for row in rows]
    if index!={"schema":"hepta.single-case-report-index.v2","reports":expected_index}:
        raise ValueError("Complete single-original case report index")
    timing=json.loads((root/"HARNESS_TIMING.json").read_bytes())
    if set(timing.get("case_reports",{}))!=set(protocol["cases"]):raise ValueError("Actual case report timing coverage")
    for row in rows:
        name=row["case"];case=root/"cases"/name
        if (row.get("candidate_pass") is not True or row.get("unexpected_error") is not None
            or row.get("no_model_import_or_call") is not True or row.get("old_pure8_replayed") is not False
            or row.get("actual_counts")!=protocol["expected_case_counts"][name]
            or row.get("expected_counts")!=protocol["expected_case_counts"][name]
            or set(row.get("checks",{}))!=set(protocol["required_checks"][name])
            or any(value is not True for value in row["checks"].values())
            or row.get("independent_evidence_error") is not None
            or json.loads((case/"RETURN_BEFORE_ASSERT.json").read_bytes())!=row):
            raise ValueError("Retained actual case/check/count differs: "+name)
        validate_independent_originals(case,row["independent_originals"])
        if row.get("expected_error")!=protocol["expected_case_errors"][name]:
            raise ValueError("Fixed injected error differs")
        failed=name in protocol["expected_failed_closes"]
        if failed:
            if row.get("close_error",{}).get("type")!="OSError":raise ValueError("Expected finalization failure missing")
            if not (case/"records"/"STORAGE_FAILURE.json").is_file():raise ValueError("Original failure marker absent")
        else:
            if row.get("close_error") is not None:raise ValueError("Unexpected close failure")
            close=json.loads((case/"records"/"GROUP_CLOSE.json").read_bytes())
            if (close.get("status")!="ACKNOWLEDGED_COMPLETE" or close.get("error") is not None
                or close.get("storage_failed") is not False
                or close["file"]!={"name":"RETURNS.frames",**record(case/"records"/"RETURNS.frames")}
                or close["frontier"]["pending_complete_frames"]!=[] or close["frontier"]["open_frame"] is not None
                or close["frontier"]["durable_frames"]!=row["actual_counts"]["frames_durable"]):
                raise ValueError("Normal case whole-file/ACK closure differs")
            record(case/"records"/"GROUP_CLOSE.json")
            if any((case/"records").glob(".*.pending")):raise ValueError("Successful publication left a temporary original")
        if row["actual_final_state"]["frontier"]["closed"] is not True:
            raise ValueError("All actual recorder handles must be closed")
    if (process["setup"].get("pure_case_reports_retained")!=10
        or json.loads((root/"ENVIRONMENT_AFTER.json").read_bytes()).get("all_bound_to_original_or_explicit_three") is not True):
        raise ValueError("Complete reports and unchanged actual environment")
    return {"passed":True,"source_manifest_sha256":source_sha,"published_commit":commit,
        "RESULT":record(root/"RESULT.json"),"PROCESS":record(root/"PROCESS.json"),
        "cases":protocol["cases"],"case_reports_verified":10,"expected_failed_closes":5,
        "actual_count_totals":result["actual_count_totals"],"new_model_calls":0,
        "outer_normal_success_and_complete_archives_separately_required":True}


def admit_published_qualification(expected,current_source_files,out,runtime):
    """Read-only future consumer; every descriptor belongs to its root-frozen input.

    No actual success is supplied by this source-only candidate. The first run's
    normal result and two archives must exist before a later consumer can call it.
    """
    from checked_io import write_bytes,write_json
    from outer_support import stream_record
    import zipfile
    if expected.get("schema")!="hepta.group-storage-actual-success-input.v1":
        raise ValueError("Explicit actual qualification binding required")
    target=Path(out)/"group_storage_prior";target.mkdir(exist_ok=False)
    roles={"NORMAL_STATUS","NORMAL_LOGS","SOURCE_MANIFEST","PROTOCOL","SOURCE_AFTER",
           "RESULT","PROCESS","CHILD_PROCESS","SCIENCE_RECEIPT","OUTER_RESULT",
           "OUTER_RECEIPT","SCIENCE_MANIFEST","OUTER_MANIFEST","INPUT_BINDING","READBACK"}
    if set(expected["originals"])!=roles:raise ValueError("Complete independent success controls")
    originals={}
    for role in sorted(roles):
        raw=runtime.checked(expected["originals"][role],8<<20)
        write_bytes(target/(role+".original.json"),raw)
        originals[role]=json.loads(raw)
    status=runtime.terminal(originals["NORMAL_STATUS"])
    write_json(target/"NORMAL_RETURN_BEFORE_ASSERT.json",status)
    if (status.get("job_id")!=expected["normal_job_id"]
        or status.get("terminal_publication_confirmed") is not True
        or status.get("log_synced")!={"stdout":True,"stderr":True}
        or status.get("log_errors")!={"stdout":None,"stderr":None}):
        raise ValueError("Actual complete durable normal success is mandatory")
    for name in ("n4_meter.py","n4_retention.py","n4_return_pack.py","n4_return_reader.py","n4_fraction.py"):
        if current_source_files[name]!=originals["SOURCE_AFTER"]["files"][name]:
            raise ValueError("Recorder differs from actually qualified source: "+name)
    source_sha=expected["source_manifest_sha256"];commit=expected["published_commit"]
    if expected["originals"]["SOURCE_MANIFEST"]["sha256"]!=source_sha:
        raise ValueError("Actual source manifest identity")
    source_files=originals["SOURCE_MANIFEST"]["files"]
    pin=lambda role:{k:expected["originals"][role][k] for k in ("bytes","sha256")}
    if source_files["PROTOCOL.json"]!=pin("PROTOCOL"):
        raise ValueError("Actual protocol is not the published original")
    child=originals["CHILD_PROCESS"]
    if child.get("exit_code")!=0 or child.get("timed_out") is not False:
        raise ValueError("Actual child success is separately required")
    science=Path(expected["science_root"])
    for role,name in (("RESULT","RESULT.json"),("PROCESS","PROCESS.json"),
                      ("SOURCE_AFTER","SOURCE_AFTER.json"),("SCIENCE_MANIFEST","FILE_MANIFEST.json")):
        if record(science/name)!=pin(role):raise ValueError("Same actual science originals: "+role)
    observed=validate(science,originals["PROTOCOL"],source_files,source_sha,commit,pin("INPUT_BINDING"))
    write_json(target/"REVALIDATION_RETURN_BEFORE_ASSERT.json",observed)
    if observed!=originals["READBACK"]:raise ValueError("Actual source/process/close gate differs")
    outer=originals["OUTER_RESULT"]
    if (outer.get("passed_before_archive") is not True or outer.get("error") is not None
        or outer.get("finalization_errors")!=[] or outer.get("child")!=child
        or outer.get("validation")!=observed
        or outer.get("child_complete_archive")!=originals["SCIENCE_RECEIPT"]):
        raise ValueError("Complete outer return is required")
    archive_records={}
    for role,manifest,receipt_role,cap in (("science","SCIENCE_MANIFEST","SCIENCE_RECEIPT",128<<20),
                                         ("outer","OUTER_MANIFEST","OUTER_RECEIPT",256<<20)):
        desc=expected["archives"][role];actual=record(desc["path"])
        write_json(target/(role.upper()+"_ARCHIVE_RETURN_BEFORE_ASSERT.json"),actual)
        if actual!={k:desc[k] for k in ("bytes","sha256")} or actual["bytes"]>cap:
            raise ValueError("Actual whole original archive identity/cap")
        receipt=originals[receipt_role];archive=receipt.get("archive",{})
        if (receipt.get("passed") is not True or receipt.get("finalization_errors")!=[]
            or receipt.get("error") is not None or archive.get("errors")!=[]
            or archive.get("preservation_passed") is not True
            or archive.get("within_fixed_cap") is not True
            or archive.get("full_member_sha_and_eof_crc_checked") is not True
            or archive.get("archive_record")!=actual):
            raise ValueError("Actual successful archive/finalization receipt")
        mf=originals[manifest]
        if mf.get("inventory_errors")!=[]:raise ValueError("Original complete archive inventory")
        members={**mf["files"],"FILE_MANIFEST.json":pin(manifest)}
        with zipfile.ZipFile(desc["path"]) as z:
            names=z.namelist()
            if len(names)!=len(set(names)) or set(names)!=set(members):
                raise ValueError("Complete original ZIP membership")
            for name,wanted in members.items():
                with z.open(name) as stream:member=stream_record(stream)
                if member!=wanted:raise ValueError("Original ZIP member SHA/CRC/EOF: "+name)
        if record(desc["path"])!=actual:raise ValueError("Archive changed during validation")
        archive_records[role]=actual
    proof={"passed":True,"source_manifest_sha256":source_sha,"published_commit":commit,
        "normal_job_id":status["job_id"],"revalidation":observed,"archives":archive_records,
        "actual_normal_process_child_archives_and_matching_close_required":True,
        "new_qualification_or_model_calls":0}
    write_json(target/"ADMISSION_RETURN_BEFORE_ASSERT.json",proof)
    return proof
