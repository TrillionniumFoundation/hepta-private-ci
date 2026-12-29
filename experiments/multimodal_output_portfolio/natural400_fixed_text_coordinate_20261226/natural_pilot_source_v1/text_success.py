"""Stdlib-only complete pure7 result gate, no DP or primitive replay."""
import json
from pathlib import Path
import zipfile
from outer_support import record,checked_manifest,stream_record

def _json(path):
    info=record(path)
    if info["bytes"]>16<<20: raise ValueError("Bounded retained metadata")
    return json.loads(Path(path).read_bytes())

def archive_matches(path,manifest,expected):
    if record(path)!=expected: raise ValueError("Complete child archive bytes differ")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(manifest["files"])|{"FILE_MANIFEST.json"}:
            raise ValueError("Complete archived prefix membership")
        for name,wanted in manifest["files"].items():
            with z.open(name) as stream: actual=stream_record(stream)
            if actual!=wanted: raise ValueError("Archived original differs: "+name)
        with z.open("FILE_MANIFEST.json") as stream:
            if stream_record(stream)!=record(Path(path).parent/"science"/"FILE_MANIFEST.json"):
                raise ValueError("Archived manifest differs")


def verify(root,plan,commit):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json")
    result=_json(science/"RESULT.json");process=_json(science/"PROCESS.json")
    admission=_json(science/"ADMISSION.json");receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    if ({str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
         !=set(members)|{"FILE_MANIFEST.json"} or manifest.get("inventory_errors")!=[]):
        raise ValueError("Complete actual science membership required")
    if any((science/n).exists() for n in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("Known failure prefix cannot pass")
    if (result.get("schema")!=plan["result_schema"] or result.get("passed") is not True
         or result.get("source_manifest")!=plan["source_manifest"] or result.get("published_commit")!=commit):
        raise ValueError("Exact fixed result/source binding")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
         or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
         or receipt.get("passed") is not True or receipt.get("process")!=process
         or receipt.get("finalization_errors")!=[]
         or receipt.get("archive",{}).get("preservation_passed") is not True
         or receipt["archive"].get("within_fixed_cap") is not True
         or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Independent finalization/archive failure cannot be called passed")
    archive_matches(root/"science.original.zip",manifest,receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"]>policy["archive_cap"]
         or admission.get("profile")!="pure_fixed_text7"
         or admission.get("source_manifest")!=plan["source_manifest"]
         or admission.get("published_commit")!=commit
         or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
         or admission["limits"].get("requested_limits")!=policy["child_limits"]
         or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual fixed text source/resource admission differs")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
         or after.get("runtime_job_id")!=before.get("runtime_job_id")
         or after.get("all_before_files_unchanged") is not True
         or len(before.get("process",{}).get("affinity",[]))!=1
         or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
         or before["process"].get("nice")!=15 or after["process"].get("nice")!=15
         or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Same actual process/environment continuity")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("Unique actual qualification setup")
    groups=result.get("groups")
    if (type(groups) is not list or [r.get("name") for r in groups]!=plan["group_names"]
            or any(r.get("passed") is not True for r in groups)):
        raise ValueError("All seven ordered pure groups must pass")
    expected=plan["expected_counts"]
    if result.get("counts")!=expected["algorithm"]:
        raise ValueError("Fixed actual algorithm counters differ")
    for key,value in plan["expected_result_fields"].items():
        if type(result.get(key)) is not type(value) or result[key]!=value:
            raise ValueError("Fixed qualification field differs: "+key)
    observed=result.get("observed_state",{})
    retained=observed.get("retainer",{})
    if (process.get("actual_counts")!=observed
            or observed.get("qualification_returned") is not True
            or observed.get("complete_actual_counts")!=expected["algorithm"]
            or retained.get("callbacks_entered")!=expected["total_captures"]
            or retained.get("captures_acknowledged")!=expected["total_captures"]
            or retained.get("tag_counts")!=expected["tags_with_complete_return"]
            or retained.get("returned_values_observed_at_callback")!=expected["observed_returns"]
            or retained.get("checks_received")!=expected["checks"]
            or retained.get("false_checks")!=0
            or retained.get("final_algorithm_counts")!=expected["algorithm"]
            or retained.get("last_callback")!={"sequence":expected["total_captures"],
                 "name":"text_"+str(expected["total_captures"]).zfill(6),
                 "tag":"complete_function_return","capture_acknowledged":True}):
        raise ValueError("Complete actual callback/return/ack continuity")
    path=science/"READBACKS.json"
    if record(path)!=result.get("complete_typed_readbacks"):
        raise ValueError("Complete readback index identity")
    readbacks=_json(path)
    if (type(readbacks) is not list or len(readbacks)!=expected["total_captures"]
            or any(v.get("name")!="text_"+str(i).zfill(6)
                or v.get("capture_sequence")!=i or v.get("arrays")!=0
                for i,v in enumerate(readbacks,1))):
        raise ValueError("Every complete typed capture read back in order")
    if result.get("math_provider")!=_json(science/"MATH_PROVIDER_BEFORE_QUALIFICATION.json"):
        raise ValueError("Original actual math provider identity differs")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
            "science_file_manifest":mf,"complete_readback_count":len(readbacks),
            "archive_sha_and_eof_crc_rechecked":True,
            "scope":"Complete stored words, counts, identities and ZIP; no DP/math/model replay"}
