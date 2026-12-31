"""Recompute saved-byte identities and accounting only; no model import or oracle."""
import base64,hashlib,io,json,pathlib,sys,time,zipfile
from fractions import Fraction
from datetime import datetime,timezone

def sha(raw): return hashlib.sha256(raw).hexdigest()
def git_blob(raw): return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def main(base):
    started=time.perf_counter()
    bundle=json.loads((base/"SAVED_INPUTS.json").read_text())
    checks={}
    files={}
    for row in bundle["files"]:
        raw=base64.b64decode(row["base64"],validate=True)
        if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"]:
            raise ValueError("Retained-byte identity mismatch: "+row["path"])
        files[row["path"]]=raw
    checks["all_ten_retained_byte_identities"]=len(files)==10
    packed=files["CTMC_UNIFORM_RESULTS.zip"]
    archive=zipfile.ZipFile(io.BytesIO(packed))
    members={}
    for name in archive.namelist():
        if name in members or pathlib.PurePosixPath(name).is_absolute() or ".." in pathlib.PurePosixPath(name).parts:
            raise ValueError("Unsafe or duplicate saved archive member")
        members[name]=archive.read(name)
    checks["archive_crc_and_members"]=archive.testzip() is None
    prefix="hcsn_ctmc_uniform_eec4948988c7_v1/"
    linked=[name for name in files if name.startswith(prefix)]
    checks["separately_read_files_equal_original_zip"]=all(members[name[len(prefix):]]==files[name] for name in linked)
    s=json.loads(files[prefix+"science/RESULTS.json"])
    wr=json.loads(files["CTMC_UNIFORM_RECEIPT.json"])
    ex=json.loads(files[prefix+"science/EXECUTION_RECEIPT.json"])
    resource=json.loads(files[prefix+"RESOURCE_LIMITS.json"])
    handshake=json.loads(files[prefix+"RESOURCE_HANDSHAKE.json"])
    checks["scientific_uuid_and_result_hash"]=(s["execution_id"]=="d9c48068-f64c-43c4-bdeb-7504528efe6f"
       and ex["execution_id"]==s["execution_id"] and ex["results_sha256"]==sha(files[prefix+"science/RESULTS.json"])
       and ex["results_bytes"]==len(files[prefix+"science/RESULTS.json"]))
    checks["scientific_and_wrapper_failures_retained"]=(s["status"]=="failed" and s["acceptance"] is False
       and wr["acceptance"] is False and ex["scientific_acceptance"] is False
       and wr["wrapper"]["child_returncode"]==2)
    rows=s["rows"]
    checks["only_first_configuration_attempted"]=(len(rows)==6 and rows[0]["status"]=="failed"
       and all(r["status"]=="not_started" for r in rows[1:])
       and [n["status"] for n in rows[0]["nodes"]]==["completed"]*4+["failed"]
       and rows[0]["roots"]==[0,1,2,3] and rows[0]["iterations"]==[])
    counts=s["budget"]["attempts"]
    checks["started_completed_failed_accounting"]=all(v["started"]==v["completed"]+v["failed"]
       and 0<=v["started"]<=s["budget"]["limits"][k] for k,v in counts.items())
    checks["specific_attempt_counts"]=(counts["panel"]=={"started":5,"completed":4,"failed":1}
       and counts["jet"]=={"started":10,"completed":9,"failed":1}
       and counts["complex_operation"]=={"started":3174,"completed":3173,"failed":1}
       and "split" not in counts and counts["context"]["started"]==1 and counts["tail"]["started"]==1)
    checks["failure_location_matches_saved_prefix"]=(s["error"]=="ValueError('Complex rectangle may contain zero')"
       and rows[0]["nodes"][-1]["left"]=="2" and rows[0]["nodes"][-1]["right"]=="4"
       and [e for e in s["budget"]["events"] if e["kind"]=="jet"][-1]["detail"]["omega"]==["2","4"])
    checks["six_original_primitive_checks"]=len(s["primitive_checks"])==6 and all(v is True for v in s["primitive_checks"].values())
    checks["no_new_reference_or_financial_or_trajectory"]=all(s[k]==0 for k in
       ("new_gaussian_reference_calls","new_financial_calls","new_trajectory_simulations","new_ctmc_grid_trajectories"))
    checks["real_resource_handshake_and_reaping"]=(resource["rlimit_as_actual"]==[2**30]*2
       and resource["rlimit_cpu_actual"]==[185,190] and resource["affinity_actual"]==[0]
       and resource["scientific_module_imported_before_gate"] is False
       and resource["entry_attempted"] is True and resource["arithmetic_module_present_after"] is True
       and resource["model_module_present_after"] is True and resource["parent_death_signal_readback"]==9
       and handshake["parent_limit_bytes"]==2**28
       and handshake["total_process_address_limit_bytes"]==2**28+2**30
       and wr["wrapper"]["resource_contract_verified"] is True
       and wr["wrapper"]["result_identities_verified"] is True
       and wr["wrapper"]["child_termination_confirmed"] is True and wr["wrapper"]["science_gate_writes"]==1)
    checks["full_archive_hash_and_budget"]=(wr["archive_sha256"]==sha(packed) and wr["archive_bytes"]==len(packed)
       and wr["archive_error"] is None and wr["wrapper_240_seconds"] is True
       and 0<=s["science_seconds"]<=180 and wr["wrapper_seconds_through_archive"]<=240)
    out={"schema":"hepta.hcsn.ctmc-uniform.saved-data-review.v1",
       "scope":"Original saved bytes, CRC, result identities, accounting and resource receipt; no scientific recomputation",
       "new_scientific_calls":0,"scientific_result_acceptance":s["acceptance"],
       "scientific_execution_id":s["execution_id"],"checks":checks,"review_passed":all(checks.values()),
       "scientific_seconds":s["science_seconds"],"entrypoint_seconds":ex["total_entrypoint_seconds"],
       "wrapper_seconds_through_archive":wr["wrapper_seconds_through_archive"],
       "actual_read_original_bundle_seconds":bundle["elapsed_seconds"],
       "current_review_seconds":time.perf_counter()-started,
       "source_sha256":sha(pathlib.Path(__file__).read_bytes()),"python":sys.version,
       "utc":datetime.now(timezone.utc).isoformat(),
       "files":[{"path":k,"bytes":len(v),"sha256":sha(v),"git_blob_sha1":git_blob(v)} for k,v in files.items()],
       "archive_members":[{"path":k,"bytes":len(v),"sha256":sha(v),"git_blob_sha1":git_blob(v)} for k,v in members.items()],
       "interpretation":"The original interval implementation rejected a denominator enclosure; neither all-time error qualification nor a true-error counterexample follows."}
    (base/"SAVED_DATA_REVIEW.json").write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    for name,raw in members.items():
        target=base/"raw"/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    for name in ("CTMC_UNIFORM_RESULTS.zip","CTMC_UNIFORM_RECEIPT.json","DISPATCH_PREFLIGHT.json"):
        (base/name).write_bytes(files[name])
    print(json.dumps(out,ensure_ascii=False))
    return out
if __name__=="__main__": main(pathlib.Path(sys.argv[1]))
