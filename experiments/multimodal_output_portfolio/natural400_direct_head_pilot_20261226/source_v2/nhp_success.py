"""Stdlib-only success gate; a negative pilot outcome can still complete."""
from fractions import Fraction as Q
import json
import struct
from pathlib import Path
import zipfile
from outer_support import record,checked_manifest,stream_record

def _json(path):
    info=record(path)
    if info["bytes"]>16<<20: raise ValueError("Bounded retained result metadata")
    return json.loads(Path(path).read_bytes())

def _word(value):
    if (type(value) is not dict or set(value)!={"bytes","hex","sha256"}
            or value["bytes"]!=8 or type(value["hex"]) is not str or len(value["hex"])!=16):
        raise ValueError("Original summary F64 word")
    from hashlib import sha256
    import math
    raw=bytes.fromhex(value["hex"]);number=struct.unpack("<d",raw)[0]
    if sha256(raw).hexdigest()!=value["sha256"] or not math.isfinite(number):
        raise ValueError("F64 word identity or finiteness")
    return Q.from_float(number)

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

def verify(root,plan,commit,bank_root):
    root=Path(root);science=root/"science";policy=plan["resources"]
    mf=record(science/"FILE_MANIFEST.json")
    members=checked_manifest(science,"FILE_MANIFEST.json",mf["sha256"])
    manifest=_json(science/"FILE_MANIFEST.json")
    result=_json(science/"RESULT.json");process=_json(science/"PROCESS.json")
    admission=_json(science/"ADMISSION.json");receipt=_json(root/"science.RECEIPT.json")
    before=_json(science/"ENVIRONMENT_BEFORE.json");after=_json(science/"ENVIRONMENT_AFTER.json")
    actualfiles={str(p.relative_to(science)) for p in science.rglob("*") if p.is_file()}
    if actualfiles!=set(members)|{"FILE_MANIFEST.json"} or manifest.get("inventory_errors")!=[]:
        raise ValueError("Complete actual science membership")
    if any((science/name).exists() for name in ("FAILURE.json","records/STORAGE_FAILURE.json")):
        raise ValueError("A failed prefix cannot be admitted")
    if (result.get("passed") is not True or result.get("source_manifest")!=plan["source_manifest"]
            or result.get("published_commit")!=commit or result.get("schema")!=plan["result_schema"]
            or type(result.get("accepted")) is not bool):
        raise ValueError("Complete fixed pilot result/source required")
    if (process.get("status")!="PASSED" or process.get("science_returned_passed") is not True
            or process.get("error","missing") is not None or process.get("finalization_errors")!=[]
            or receipt.get("passed") is not True or receipt.get("process")!=process
            or receipt.get("finalization_errors")!=[]
            or receipt.get("archive",{}).get("preservation_passed") is not True
            or receipt["archive"].get("within_fixed_cap") is not True
            or receipt["archive"].get("full_member_sha_and_eof_crc_checked") is not True):
        raise ValueError("Actual child finalization/archive must pass")
    archive_matches(root/"science.original.zip",manifest,receipt["archive"]["archive_record"])
    if (record(root/"science.original.zip")["bytes"]>policy["archive_cap"]
            or admission.get("role")!="single_image792_train8_pilot"
            or admission.get("source_manifest")!=plan["source_manifest"]
            or admission.get("published_commit")!=commit
            or admission.get("bank_root")!=bank_root
            or admission.get("bank_manifest_sha256")!=plan["bank_manifest_sha256"]
            or admission.get("C_binding")!=plan["binding_file"]
            or admission.get("C_binding_canonical_sha256")!=plan["binding_canonical_sha256"]
            or admission.get("limits",{}).get("actual_limits")!=policy["child_limits"]
            or admission["limits"].get("requested_limits")!=policy["child_limits"]
            or len(admission["limits"].get("affinity_after",[]))!=1):
        raise ValueError("Actual fixed source/input/limits admission differs")
    if (before.get("runtime_job_id")!=admission.get("runtime_job_id")
            or after.get("runtime_job_id")!=before.get("runtime_job_id")
            or after.get("all_before_files_unchanged") is not True
            or len(before.get("process",{}).get("affinity",[]))!=1
            or before["process"]["affinity"]!=after.get("process",{}).get("affinity")
            or before["process"].get("nice")!=15 or after.get("process",{}).get("nice")!=15
            or result.get("environment_lock")!=plan["environment_lock"]):
        raise ValueError("Original same-process environment continuity")
    if result.get("setup_actual")!=plan["expected_setup"] or process.get("setup_actual")!=plan["expected_setup"]:
        raise ValueError("Single actual original recovery and pilot are required")
    status=result.get("proposal_status")
    if status not in plan["expected_counts"]: raise ValueError("Declared one-shot solver outcome")
    counts=result["actual_counts"];expected=plan["expected_counts"][status]
    if (counts.get("calls")!=expected or counts.get("logging_errors")!=[]
            or counts.get("open_call_ids")!=[] or counts.get("arithmetic")!={}
            or counts.get("retained_by_role")!={k:v["returned"] for k,v in expected.items()}
            or counts.get("measured_after_complete_retention")!=plan["expected_measured"][status]
            or process.get("actual_counts")!=counts
            or result.get("counts",{}).get("passed") is not True
            or not all(result["counts"].get("checks",{}).values())):
        raise ValueError("Actual complete returned/retained paid call counts differ")
    p=result.get("original_C_provenance",{})
    if (p.get("split")!="train" or p.get("source_manifest")!=plan["C_source_manifest"]
            or p.get("gate",{}).get("binding_sha256")!=plan["binding_canonical_sha256"]
            or p["gate"].get("all_47_original_cases_passed") is not True
            or p.get("targets_recovered") is not False or p.get("new_models")!=0
            or p.get("new_codec_calls")!=0 or p.get("new_initializers")!=0):
        raise ValueError("Actual original C provenance differs")
    comparison=result.get("initial_baseline_comparison",{})
    if comparison.get("passed") is not True or not all(comparison.get("checks",{}).values()):
        raise ValueError("Initial full8 original C comparison failed")
    if result.get("parameter_words")!=825327 or result.get("allowed_edit_words")!=17:
        raise ValueError("Complete-owner edit layout")
    for name in plan["zero_result_fields"]:
        if type(result.get(name)) is not int or result[name]!=0:
            raise ValueError("Forbidden work/result: "+name)
    if result.get("new_dynamic_or_generalization_claim") is not False:
        raise ValueError("Exposed static pilot scope required")
    decision=result["decision"]
    if status=="candidate_materialized":
        if decision.get("invariants_passed") is not True or not all(decision.get("invariants",{}).values()):
            raise ValueError("Actual owner/output invariants failed")
        old=_word(decision["initial_ce_word"]);new=_word(decision["candidate_ce_word"])
        base=_word(decision["fixed_baseline_ce_word"])
        rows=decision.get("per_row")
        if type(rows) is not list or len(rows)!=8: raise ValueError("Full eight hard row reports")
        accepted=(rows[0]["candidate_integer"]==rows[0]["target_integer"]
                  and new-old>Q(1,10**12) and new>=base)
        tests={"selected_integer_repaired":rows[0]["candidate_integer"]==rows[0]["target_integer"],
               "strict_complete_eight_ce_improvement":new-old>Q(1,10**12),
               "fixed_historical_ce_floor":new>=base}
        if (decision.get("acceptance_tests")!=tests or decision.get("accepted") is not accepted
                or result["accepted"] is not accepted):
            raise ValueError("Actual F64 hard cohort acceptance differs")
        selected=result["candidate_owner_identity"] if accepted else result["original_owner_identity"]
    else:
        if result["accepted"] or decision.get("accepted") is not False or result.get("candidate_owner_identity") is not None:
            raise ValueError("Closed-inner rejection cannot adopt a candidate")
        selected=result["original_owner_identity"]
    if (result.get("selected_owner_identity")!=selected
            or result.get("original_owner_retained_on_rejection") is not (not result["accepted"])
            or result.get("outer_success_required_before_selected_owner_use") is not True):
        raise ValueError("Selected owner/fallback gate")
    readbacks=result.get("complete_major_readbacks")
    if (type(readbacks) is not list or not readbacks
            or len({r["capture"] for r in readbacks})!=len(readbacks)
            or result.get("selected_owner_capture") not in {r["capture"] for r in readbacks}):
        raise ValueError("Complete selected owner and major returns were not read back")
    return {"result":result,"process":process,"admission":admission,"receipt":receipt,
            "science_file_manifest":mf,"selected_owner_identity":selected,
            "accepted":result["accepted"],"archive_sha_and_eof_crc_rechecked":True,
            "scope":"Complete retained metadata/archive gate, not a new model or payload replay"}
