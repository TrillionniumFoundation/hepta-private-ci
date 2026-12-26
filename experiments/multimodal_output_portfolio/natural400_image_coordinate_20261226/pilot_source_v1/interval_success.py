"""Stdlib-only complete-result gate; does not recompute interval functions."""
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
         or admission.get("profile")!="pure_exact_interval18"
         or admission.get("source_manifest")!=plan["source_manifest"]
         or admission.get("published_commit")!=commit
         or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
         or admission["limits"].get("requested_limits")!=policy["child_limits"]
         or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual fixed pure source/resource admission differs")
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
    rows=result.get("cases")
    if (type(rows) is not list or [r.get("case") for r in rows]!=plan["case_names"]
         or any(r.get("passed") is not True or r.get("matched_error") is not True
                or not r.get("checks") or not all(v is True for v in r["checks"].values()) for r in rows)):
        raise ValueError("All fixed18 cases and preserved expected failures required")
    expected=plan["expected_counts"];actual=result.get("actual",{})
    if (result.get("expected")!=expected
         or set(actual)!=set(expected)-{"keep_calls_after_final_assertion"}
         or any(type(actual[k]) is not int or actual[k]!=v for k,v in expected.items()
                if k!="keep_calls_after_final_assertion")
         or result.get("final_keep_requested")!=201 or result.get("final_keep_returned")!=201):
        raise ValueError("Actual whole-prefix operation counts differ")
    if result.get("expected_admission_errors")!=5 or result.get("expected_injected_callback_errors")!=4:
        raise ValueError("Expected rejection and injection scopes differ")
    for field in ("math_exp_calls","math_log_calls","model_calls","bank_reads","head_or_codec_calls"):
        if type(result.get(field)) is not int or result[field]!=0:
            raise ValueError("Forbidden pure qualification work: "+field)
    if result.get("adoption") is not False:
        raise ValueError("No owner adoption in pure qualification")
    observed=result.get("observed_state",{})
    if (process.get("actual_counts")!=observed or observed.get("qualified_passed") is not True
         or observed.get("keep_requested")!=201 or observed.get("keep_returned")!=201
         or observed.get("completed_case_invocations")!=18
         or observed.get("returned_case_invocations")!=9
         or observed.get("failed_case_invocations")!=9
         or observed.get("retained_prefixes")!=144
         or observed.get("complete_actual_counts")!=actual):
        raise ValueError("Complete actual state/cost continuity")
    readbacks=result.get("complete_typed_readbacks")
    if (type(readbacks) is not list or len(readbacks)!=202
         or len({v.get("name") for v in readbacks})!=202
         or "complete_qualification_return" not in {v["name"] for v in readbacks}
         or any(v.get("arrays")!=0 or v.get("byte_values")!=0 for v in readbacks)):
        raise ValueError("Every original typed pure return must be read back")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
            "science_file_manifest":mf,"archive_sha_and_eof_crc_rechecked":True,
            "scope":"Stored counts/identities and complete original archive, no arithmetic or model replay"}
