"""Post-download authority/custody reader; never invokes HIA or the numerical reader.

Arguments are exact original GitHub API JSON files, not a hand-authored success
summary. Every original tool/API response is retained alongside this result.
"""
import hashlib
import io
from pathlib import Path
import resource
import signal
import sys
import time
import zipfile
# Authenticate the local frozen control before imports, including with -I -S.
_capsule=Path(sys.argv[1]).resolve(strict=True)
_manifest_raw=(_capsule/"CAPSULE_MANIFEST.json").read_bytes()
if len(_manifest_raw)>2<<20 or hashlib.sha256(_manifest_raw).hexdigest()!=sys.argv[2]:
    raise ValueError("external reader reviewed manifest")
import json
_manifest=json.loads(_manifest_raw)
for _name,_pin in _manifest["files"].items():
    if not _name.startswith("controls/"):continue
    _bytes=(_capsule/_name).read_bytes()
    if len(_bytes)!=_pin["bytes"] or hashlib.sha256(_bytes).hexdigest()!=_pin["sha256"]:
        raise ValueError("external control pin")
sys.path.insert(0,str(_capsule/"controls"))
import custody as C
import qualification_common as Q

def load_zip(raw,cap,count):
    z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist()
    C.need(len(names)==len(set(names))<=count and sum(i.file_size for i in z.infolist())<=cap,
           "complete finite archive namespace")
    for name in names:C.relative(name.rstrip("/"))
    C.need(z.testzip() is None,"all original CRC")
    return z

def verify_preparation_archive(closed,seen,worker,saved,protocol):
    """Reuse the same original authority; inspect only saved preparation bytes."""
    required=("preparation/FORMATTED_SOURCE_OVERLAY.json","preparation/FORMATTED_HARNESSES.json",
        "preparation/FINAL_SOURCE_INVENTORY.json","preparation/MUTABLE_BEFORE.json",
        "preparation/FIX_FMT_LOCK_TEXT.diff","preparation/FORMAL_BINDINGS.json",
        "preparation/PHASE_RESULTS.json","preparation/PREPARATION_SCOPE.json",
        "SOURCE_BASE_INVENTORY.json","SOURCE_FINAL_INVENTORY.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
        "ACTUAL_PRODUCTION_PARENT_IMAGES.json","SOURCE_REBASE_AUDIT.json",
        "COMPILER_BEFORE.json","COMPILER_AFTER.json","ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json",
        "NATIVE_PRODUCTS_BEFORE.json","NATIVE_PRODUCTS_AFTER.json",
        "PREPARED_INPUTS_BEFORE.json","PREPARED_INPUTS_AFTER.json")
    C.need(all(n in seen for n in required) and not any(n.startswith(("raw/","typed/")) for n in seen),
           "preparation complete artifacts with no application capture")
    C.need(worker["status"]=="prepared-for-review" and saved["status"]=="passed" and
        saved["preparation_only"] is True and worker["formal_build_invocations"]==2 and
        worker["total_application_calls"]==worker["test_runner_invocations"]==0 and
        saved["new_native_application_calls"]==saved["new_numeric_algorithm_calls"]==0 and
        worker["source_qualification_granted"] is False and worker["native_qualification_granted"] is False,
        "actual preparation result grants no application qualification")
    C.need([r["label"] for r in worker["phases"]]==protocol["preparation_phase_names"] and
        all(r["returncode"]==0 for r in worker["phases"]),"nine actual bounded preparation phases")
    def j(name):return C.strict(closed.read(name))
    for left,right in (("COMPILER_BEFORE.json","COMPILER_AFTER.json"),
            ("ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json"),
            ("NATIVE_PRODUCTS_BEFORE.json","NATIVE_PRODUCTS_AFTER.json"),
            ("PREPARED_INPUTS_BEFORE.json","PREPARED_INPUTS_AFTER.json")):
        C.need(j(left)==j(right),"complete unchanged "+left)
    initial=j("SOURCE_FINAL_INVENTORY.json");final=j("preparation/FINAL_SOURCE_INVENTORY.json")
    base_links=Q.source_link_rows(j("SOURCE_BASE_INVENTORY.json"))
    C.need(Q.source_link_rows(initial)==Q.source_link_rows(final)==base_links,
           "saved source link literal and identity retained from original checkout")
    for label in ("after_fix","after_fmt","after_locks"):
        revision=j("preparation/"+label+".inventory.json")
        C.need(Q.source_link_rows({"revision":revision["base_revision"],"files":revision["files"]})==base_links,
               "every saved intermediate source link identity")
    C.need(j("SOURCE_BEFORE.json")["inventory_sha256"]==C.pin(C.encode(initial))["sha256"] and
           j("SOURCE_AFTER.json")["inventory_sha256"]==C.pin(C.encode(final))["sha256"],
           "original before and formatted final source guards")
    proposed=j("preparation/FORMATTED_SOURCE_OVERLAY.json")
    harness=j("preparation/FORMATTED_HARNESSES.json")
    rows=proposed["files"];names=[r["path"] for r in rows]
    C.need(len(names)==len(set(names)) and len(rows)==saved["proposed_source_files"] in (23,24,25) and
           proposed["status"]=="review-required-not-qualified","all unique source proposals")
    after={r["path"]:r for r in final["files"]}
    for row in rows:
        raw=row["content"].encode()
        C.need(C.pin(raw)=={k:row[k] for k in ("bytes","sha256")} and
            hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"] and
            all(row[k]==after[row["path"]][k] for k in ("mode","bytes","sha256","git_blob")),
            "complete proposed source matches actual final inventory")
    C.need(len(harness["files"])==2 and len({r["path"] for r in harness["files"]})==2,
           "two exact final qualification-only harnesses")
    for row in harness["files"]:
        C.need(C.pin(row["content"].encode())=={k:row[k] for k in ("bytes","sha256")},
               "full actual formatted harness bytes")
    C.need(j("products/FORMAL_CUSTODY_REVIEW.json")["verified"] is True,
           "collector used verified receipt, not archive existence")

def main():
    start=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(90,95));resource.setrlimit(resource.RLIMIT_AS,(2*C.GiB,2*C.GiB))
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    before_mask=signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    actual_mask=signal.pthread_sigmask(signal.SIG_BLOCK,set())
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&actual_mask),"actual unblocked wall and CPU signals")
    signal.alarm(180)
    C.need(len(sys.argv)==10,"capsule manifest artifact run jobs metadata workflow original-log-zip root-authority")
    capsule,_,binding,protocol=Q.load_capsule(sys.argv[1],sys.argv[2])
    artifact=Path(sys.argv[3]);run_raw=C.read(sys.argv[4],4*C.MiB);jobs_raw=C.read(sys.argv[5],8*C.MiB)
    meta_raw=C.read(sys.argv[6],4*C.MiB);workflow_raw=C.read(sys.argv[7],C.MiB)
    run=C.strict(run_raw);jobs=C.strict(jobs_raw);meta=C.strict(meta_raw)
    authority_raw=C.read(sys.argv[9],C.MiB);authority=C.strict(authority_raw)
    C.need(authority["schema"]=="fee-act.production.post-CAS-authority.r0" and
           authority["capsule_manifest_sha256"]==sys.argv[2] and authority["head_sha"]==run["head_sha"] and
           authority["run_id"]==run["id"] and authority["trigger_parent"]==binding["trigger_parent_commit"],
           "root-retained actual CAS and unique original run, separate from preexecution capsule")
    C.need(run["status"]=="completed" and run["conclusion"]=="success" and run["run_attempt"]==1 and
           run["event"]=="push" and run["head_branch"]=="main" and run["path"]==binding["workflow_path"],
           "actual original GitHub run completed successfully")
    C.need(run["repository"]["full_name"]==Q.REPOSITORY and type(run["id"]) is int and
           run["head_commit"]["id"]==run["head_sha"] and run["head_commit"]["message"].count(binding["sole_marker"])==1,
           "original source/run/repository binding")
    rows=jobs["jobs"];C.need(jobs["total_count"]==len(rows)==1,"complete single-job API response")
    job=rows[0]
    C.need(job["id"]==authority["job_id"],"exact independently retained original job")
    C.need(job["run_id"]==run["id"] and job["head_sha"]==run["head_sha"] and job["name"]=="qualification" and
           job["status"]=="completed" and job["conclusion"]=="success", "original job identity and terminal")
    steps={r["name"]:r for r in job["steps"]};C.need(len(steps)==len(job["steps"]),"unique original steps")
    for name in protocol["required_GitHub_step_names"]:
        C.need(name in steps and steps[name]["status"]=="completed" and steps[name]["conclusion"]=="success",
               "actual mandatory original step "+name)
    C.need(C.pin(workflow_raw)==authority["published_workflow"],"complete executed workflow source at original commit")
    expected=binding["artifact_prefix"]+"-"+run["head_sha"]+"-"+str(run["id"])+"-1"
    C.need(meta["name"]==expected and meta["expired"] is False and meta["workflow_run"]["id"]==run["id"] and
           meta["workflow_run"]["head_sha"]==run["head_sha"] and type(meta["id"]) is int,"original artifact authority")
    pin=Q.stream_pin(artifact,600*C.MiB)
    C.need(pin["bytes"]==meta["size_in_bytes"] and "sha256:"+pin["sha256"]==meta["digest"],
           "download bytes and digest equal original API artifact")
    full=C.read(artifact,600*C.MiB)
    archive=load_zip(full,650*C.MiB,100)
    file_names=[n for n in archive.namelist() if not n.endswith("/")]
    def one(suffix):
        names=[n for n in file_names if n.endswith(suffix)];C.need(len(names)==1,"one original "+suffix)
        return archive.read(names[0])
    collector=C.strict(one("/COLLECTOR_RESULT.json"));raw=one("/CLOSED_RAW.zip")
    C.need(collector["accepted"] is True and collector["failure"] is None and collector["custody_error"] is None and
        collector["closed"]["archive"]==C.pin(raw) and collector["actions"]["sha"]==run["head_sha"] and
        collector["actions"]["run_id"]==str(run["id"]) and collector["actions"]["run_attempt"]=="1",
        "original in-job collector and exact archive")
    closed=load_zip(raw,512*C.MiB,50001);manifest=C.strict(closed.read("MANIFEST.json"));seen=set();total=0
    for row in manifest["files"]:
        name=row["path"];C.need(name not in seen,"unique payload manifest");seen.add(name)
        data=closed.read(name);C.need(C.pin(data)=={k:row[k] for k in ("bytes","sha256")},"all original member bytes")
        total+=len(data)
    C.need(set(closed.namelist())==seen|{"MANIFEST.json"} and total==manifest["bytes"] and
           len(closed.namelist())==collector["closed"]["members"],"complete original closed namespace")
    C.need(not any("FAILURE" in Path(x).name.upper() for x in seen),"no original failure marker")
    original_manifest=closed.read("published_capsule/CAPSULE_MANIFEST.json")
    C.need(C.pin(original_manifest)["sha256"]==sys.argv[2],"same reviewed capsule in original evidence")
    cm=C.strict(original_manifest)
    for name,wanted in cm["files"].items():
        C.need(C.pin(closed.read("published_capsule/"+name))==wanted,"every frozen control/input in original artifact")
    outer=C.strict(closed.read("OUTER_RESULT.json"));worker=C.strict(closed.read("WORKER_RESULT.json"))
    saved=C.strict(closed.read("SAVED_REVIEW_RESULT.json"));service=C.strict(closed.read("ORIGINAL_SERVICE_CONTROL.private.json"))
    C.need(outer["accepted"] is True and outer["failure"] is None and
        outer["cgroup_observed_empty"] is True and outer["operation_mode"]==protocol["operation_mode"] and
        collector["operation_mode"]==protocol["operation_mode"],"all original control layers")
    if protocol["operation_mode"]=="preparation-only":
        verify_preparation_archive(closed,seen,worker,saved,protocol)
    else:
        C.need(outer["accepted"] is True and outer["failure"] is None and outer["cgroup_observed_empty"] is True and
            worker["status"]==saved["status"]=="passed" and worker["formal_build_invocations"]==1 and
            worker["raw_application_calls"]==8633 and worker["typed_ACT_calls"]==40 and worker["typed_forecast_calls"]==3 and
            worker["total_application_calls"]==8676,"all original qualification layers")
    before=service["unit_before"];terminal=service["unit_after_main"]
    C.need(before["MainPID"]==terminal["ExecMainPID"] and before["InvocationID"]==terminal["InvocationID"]==service["invocation"] and
        terminal["MainPID"]=="0" and terminal["ExecMainCode"]=="1" and terminal["ExecMainStatus"]=="0" and
        terminal["Result"]=="success" and service["systemd_scope_closed"] is True and
        service["cgroup_before_stop"]["original_group_empty"] is True and
        service["cgroup_after_stop"]["original_group_empty"] is True and service.get("service_cleanup_error") is None,
        "same original kernel/service identity and complete cgroup closure")
    if protocol["operation_mode"]=="qualification":
        for name in ("raw/RESULT.json","typed/RESULT.json","PURE_TESTS.junit.xml","FORMAL_BINDING.json",
                     "SOURCE_BEFORE.json","SOURCE_AFTER.json","COMPILER_BEFORE.json","COMPILER_AFTER.json",
                     "ENVIRONMENT_BEFORE.json","ENVIRONMENT_AFTER.json","CALLER_BINDINGS.json",
                     "NATIVE_PRODUCTS_BEFORE.json","NATIVE_PRODUCTS_AFTER.json","REGISTRATION_RESULTS.json","PURE_TESTS_ACCEPTANCE.json",
                     "PREPARED_INPUTS_BEFORE.json","PREPARED_INPUTS_AFTER.json"):
            C.need(name in seen,"required original "+name)
        C.need(C.strict(closed.read("PREPARED_INPUTS_BEFORE.json"))==C.strict(closed.read("PREPARED_INPUTS_AFTER.json")),
               "all original prepared inputs retained unchanged")
        C.need(C.strict(closed.read("NATIVE_PRODUCTS_BEFORE.json"))==C.strict(closed.read("NATIVE_PRODUCTS_AFTER.json")),
               "complete original B3 product identities before/after")
        C.need(sum(row["passed"] for row in C.strict(closed.read("REGISTRATION_RESULTS.json")))==9 and
               C.strict(closed.read("PURE_TESTS_ACCEPTANCE.json"))["passed"]==5,"actual registration and pure test counts")
        C.need(saved["raw_call_count"]==len(saved["raw_records"])==8633 and len(saved["typed_records"])==43 and
               saved["typed_ACT_calls"]==40 and saved["typed_forecast_calls"]==3,"complete in-job saved-byte result")
    formal_raw=closed.read("products/COMPLETE_FORMAL_NATIVE.zip")
    C.need(len(formal_raw)<=256*C.MiB,"complete native ZIP byte cap")
    native_raw_cap=(512 if protocol["operation_mode"]=="preparation-only" else 256)*C.MiB
    formal=load_zip(formal_raw,native_raw_cap,50001)
    fm=C.strict(formal.read("MANIFEST.json"))
    for row in fm["files"]:C.need(C.pin(formal.read(row["path"]))=={k:row[k] for k in ("bytes","sha256")},"all actual full B3 product bytes")
    C.need(set(formal.namelist())=={r["path"] for r in fm["files"]}|{"MANIFEST.json"},"complete B3 product namespace")
    logs_raw=C.read(sys.argv[8],256*C.MiB);logs=load_zip(logs_raw,512*C.MiB,10000)
    C.need(logs.namelist(),"complete original workflow logs retained")
    result={"schema":"fee-act.production.download-review.r0","status":"passed","run_id":run["id"],
        "job_id":job["id"],"head_sha":run["head_sha"],"attempt":1,"artifact_id":meta["id"],"original_artifact":pin,
        "closed":C.pin(raw),"complete_payloads":len(seen),"all_crc_and_sha_checked":True,
        "run_response":C.pin(run_raw),"jobs_response":C.pin(jobs_raw),"artifact_response":C.pin(meta_raw),
        "root_post_CAS_authority":C.pin(authority_raw),
        "original_workflow_logs":C.pin(logs_raw),"new_native_calls":0,"new_numeric_algorithm_calls":0,
        "in_job_full_buffer_review_retained":protocol["operation_mode"]=="qualification",
        "preparation_only":protocol["operation_mode"]=="preparation-only",
        "inherited_signal_mask":[int(x) for x in sorted(before_mask)],
        "actual_signal_mask":[int(x) for x in sorted(actual_mask)],
        "elapsed_seconds":time.monotonic()-start}
    C.need(result["elapsed_seconds"]<180,"external reader bound")
    C.save(artifact.parent/"DOWNLOAD_REVIEW_RESULT.json",result)
    C.fsync_dir(artifact.parent)
    C.need(time.monotonic()-start<180,"external reader post-save/fsync wall bound")

if __name__=="__main__":main()
