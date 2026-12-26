"""Complete retained success gate. Normal h terminal exit is checked by root."""
import hashlib
import json
from pathlib import Path
import resource
import zipfile
from head_edit_filesystem import checked_manifest,file_sha

CASE_NAMES=(tuple("cell_%02d"%i for i in range(8))+
 ("extra_video_coordinate","text_positive_margin","outer_tie_is_only_necessary",
  "inner_infeasible_does_not_exclude_original_tie","same_feature_conflicting_targets",
  "clipped_numeric_projection","already_feasible_zero_change","outside_box_exact_farkas",
  "original_hard_payload_and_same_head_static")+
 tuple("refusal_"+x for x in (
 "pcm_minus32768","bool_mode","float_target","inner_zero_guard","negative_metric",
 "nonfinite_feature","short_feature","duplicate_row_id","ascii32","ascii127","text_extent",
 "visible_text_changed","atanh_plus_one","atanh_minus_one","atanh_endpoint_bits",
 "forged_solution","negative_dual","arithmetic_budget","materializer_changed_request",
 "materializer_visible_offset")))

def verify_inner(root,role,identity):
    if role!="qualify":raise ValueError("No scientific training/deployment role in this profile")
    root=Path(root);mf=checked_manifest(root)
    if (root/"FAILURE.json").exists() or (root/"CLOSE_FAILURE.json").exists():
        raise ValueError("Failed prefix cannot be admitted")
    records={n:json.loads((root/(n+".json")).read_bytes())
             for n in ("ADMISSION","PROCESS","RESULT","JOURNAL_CLOSE")}
    a,p,r,c=(records[x] for x in ("ADMISSION","PROCESS","RESULT","JOURNAL_CLOSE"))
    for record in (a,p,r):
        for key in ("role","source_manifest_sha256","executor_manifest_sha256","commit"):
            if record.get(key)!=identity[key]:raise ValueError("Successful identity mismatch")
    if (p["status"]!="PASSED" or p["error"] is not None or p["finalization_errors"]
            or r["passed"] is not True or c["closed"] is not True
            or p["captured_runtime_job"]!=p["current_runtime_job"]
            or a["runtime_job"]!=p["captured_runtime_job"]):
        raise ValueError("Inner success records disagree")
    limits={str(resource.RLIMIT_CPU):[55,60],str(resource.RLIMIT_AS):[1<<30,1<<30],
            str(resource.RLIMIT_FSIZE):[16<<20,16<<20],str(resource.RLIMIT_NOFILE):[64,64]}
    if a["requested_limits"]!=limits or a["actual_limits"]!=limits or len(a["affinity"])!=1:
        raise ValueError("Requested/actual limits differ")
    if a["numpy"]["version"]!="2.3.5":raise ValueError("Frozen NumPy version differs")
    raw=(root/"events.jsonl").read_bytes()
    events=[json.loads(line) for line in raw.splitlines()]
    if (hashlib.sha256(raw).hexdigest()!=c["journal_sha256"] or len(events)!=c["events"]
            or [e["sequence"] for e in events]!=list(range(len(events)))
            or events[-1]["tag"]!="journal_close" or events[-2]["tag"]!="role_passed"):
        raise ValueError("Complete terminal journal differs")
    names=tuple(e["data"]["name"] for e in events if e["tag"]=="case_passed")
    if names!=CASE_NAMES or tuple(c["cases"])!=CASE_NAMES or tuple(r["cases"])!=CASE_NAMES:
        raise ValueError("The exact 37 fixed case sequence is incomplete")
    if any(e["tag"] in ("call_raised","returned_but_unretained") for e in events):
        raise ValueError("Unexpected failed call in successful qualification")
    retained=[e["data"] for e in events if e["tag"]=="call_retained"]
    intents=[e["data"] for e in events if e["tag"]=="call_intent"]
    refusals=[e["data"] for e in events if e["tag"]=="refusal_intent"]
    if [e["name"] for e in retained]!=[e["name"] for e in intents] or len(refusals)!=20:
        raise ValueError("Actual operation/capture sequence differs")
    observed={"attempted":len(intents)+20,"returned":len(retained),
              "retained":len(retained),"raised":20}
    if c["calls"]!=observed or r["calls"]!=observed:raise ValueError("Actual call counts differ")
    returned_names=[e["name"] for e in retained]
    if (len(retained)!=144 or len(events)!=437
            or sum(n.endswith("_compose") for n in returned_names)!=4
            or sum(n.endswith("_hard_score") for n in returned_names)!=4
            or sum(n in ("old_head_forward","new_head_forward") for n in returned_names)!=2):
        raise ValueError("Frozen actual operator and event counts differ")
    for item in retained:
        loc=item["locator"];path=root/loc["path"]
        if path.stat().st_size!=loc["bytes"] or file_sha(path)!=loc["sha256"]:
            raise ValueError("Retained complete returned value differs")
    if (r["math"]["math_groups"]!=16 or r["math"]["numeric_projection_calls"]!=12
            or r["math"]["text_closed_form_calls"]!=1
            or r["math"]["independent_reference"]["exp_requests"]!=52
            or r["hard"]["head_forward_calls"]!=2 or r["hard"]["compose_calls"]!=4
            or r["hard"]["score_calls"]!=4 or r["refusals"]["passed"]!=20
            or r["full400_QVI_calls"]!=0 or r["real_data_reads"]!=0):
        raise ValueError("Frozen qualification counts/scope differ")
    return {"manifest":mf,"admission":a,"process":p,"result":r,"close":c}


def verify_outer(root,identity,expected_manifest):
    """Read-only originals check; root still confirms the authoritative h job."""
    root=Path(root);mf=checked_manifest(root,expected_manifest)
    receipt=json.loads(root.with_name(root.name+".RECEIPT.json").read_bytes())
    process=json.loads((root/"EXECUTION.json").read_bytes())
    admission=json.loads((root/"ADMISSION.json").read_bytes())
    if (receipt["passed"] is not True or receipt["errors"] or receipt["role"]!="qualify"
            or process["child_status"]!="exited" or process["child_exit_code"]!=0
            or receipt["child_status"]!="exited" or receipt["child_exit_code"]!=0
            or process["errors_before_finalization"]
            or process["captured_runtime_job"]!=process["current_runtime_job"]
            or admission["captured_runtime_job"]!=process["captured_runtime_job"]):
        raise ValueError("Original outer execution did not complete successfully")
    for key in ("role","source_manifest_sha256","executor_manifest_sha256","commit"):
        if admission[key]!=identity[key]:raise ValueError("Outer identity differs")
    archive=root.with_name(root.name+".original.zip")
    if (receipt["archive"] is None or archive.stat().st_size!=receipt["archive"]["bytes"]
            or file_sha(archive)!=receipt["archive"]["sha256"] or archive.stat().st_size>64<<20):
        raise ValueError("Complete original archive identity/cap differs")
    members=dict(mf["files"])
    members["FILE_MANIFEST.json"]={"bytes":(root/"FILE_MANIFEST.json").stat().st_size,
                                  "sha256":file_sha(root/"FILE_MANIFEST.json")}
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist())!=len(members) or set(z.namelist())!=set(members) or z.testzip() is not None:
            raise ValueError("Original complete archive members/CRC differ")
        for name,item in members.items():
            raw=z.read(name)
            if len(raw)!=item["bytes"] or hashlib.sha256(raw).hexdigest()!=item["sha256"]:
                raise ValueError("Original archive member differs")
    snap=root/"source_snapshot"
    if file_sha(snap/"SOURCE_MANIFEST.json")!=identity["source_manifest_sha256"]:
        raise ValueError("Original source snapshot differs")
    for name,item in json.loads((snap/"SOURCE_MANIFEST.json").read_bytes())["files"].items():
        if (snap/name).stat().st_size!=item["bytes"] or file_sha(snap/name)!=item["sha256"]:
            raise ValueError("Original science snapshot member differs")
    if file_sha(snap/"execution"/"EXECUTOR_MANIFEST.json")!=identity["executor_manifest_sha256"]:
        raise ValueError("Original executor snapshot differs")
    for name,item in json.loads((snap/"execution"/"EXECUTOR_MANIFEST.json").read_bytes())["files"].items():
        if (snap/"execution"/name).stat().st_size!=item["bytes"] or file_sha(snap/"execution"/name)!=item["sha256"]:
            raise ValueError("Original executor member differs")
    result=verify_inner(root/"science","qualify",identity)
    result["outer_manifest"]=mf;result["receipt"]=receipt
    return result
