"""Post-download original Actions/clock custody reader; no binary execution.

argv: capsule manifest_sha artifact.zip run.json jobs.json artifact.json
      executed_workflow.yml original_logs.zip root_post_CAS_authority.json
All authority files are retained original tool/API bytes, not invented summaries.
"""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

def strict_bootstrap(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            if k in out:raise ValueError("duplicate key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))

def authenticate(capsule,msha):
    path=capsule/"CAPSULE_MANIFEST.json";st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>2<<20:raise ValueError("bounded ordinary manifest")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=msha:raise ValueError("reviewed manifest SHA")
    value=strict_bootstrap(raw)
    for name,p in value["files"].items():
        if not name.startswith("controls/"):continue
        parts=Path(name).parts
        if Path(name).is_absolute() or ".." in parts:raise ValueError("relative control")
        parent=capsule
        for part in parts[:-1]:
            parent/=part
            if not stat.S_ISDIR(parent.lstat().st_mode):raise ValueError("ordinary control ancestors")
        file=capsule/name;st=file.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size>32<<20:raise ValueError("bounded ordinary control")
        fd=os.open(file,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        with os.fdopen(fd,"rb") as f:data=f.read((32<<20)+1)
        if {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}!=p:raise ValueError("every frozen external control")
    return raw

@contextlib.contextmanager
def original_zip(path,pin,raw_cap,count,end):
    """One original fd for digest, complete CRC traversal and all consumption."""
    A.free_guard(path.parent);before=path.lstat()
    C.need(stat.S_ISREG(before.st_mode) and before.st_size==pin["bytes"],"original ZIP named identity")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,"rb") as f:
        C.need(A.identity(os.fstat(f.fileno()))==A.identity(before),"held ZIP identity")
        A.member_pin(f,pin,end);f.seek(0)
        with zipfile.ZipFile(f) as z:
            infos=z.infolist();names=[x.filename for x in infos]
            C.need(len(names)==len(set(names))<=count and sum(x.file_size for x in infos)<=raw_cap,"bounded complete original ZIP")
            for info in infos:
                C.relative(info.filename.rstrip("/"))
                C.need(not info.flag_bits&1 and not stat.S_ISLNK(info.external_attr>>16),"ordinary unencrypted archive members")
                if info.is_dir():C.need(info.file_size==0,"empty directory entry");continue
                with z.open(info) as stream:
                    size=0
                    while True:
                        A.deadline(end);raw=stream.read(A.CHUNK)
                        if not raw:break
                        size+=len(raw);C.need(size<=info.file_size,"original member bounded EOF")
                    C.need(size==info.file_size,"full original CRC/EOF")
            yield z
        f.seek(0);A.member_pin(f,pin,end)
        C.need(A.identity(os.fstat(f.fileno()))==A.identity(before)==A.identity(path.lstat()),"same original ZIP after complete read")
    A.deadline(end)

def copy_member(z,name,destination,cap,end):
    info=z.getinfo(name);C.need(not info.is_dir() and info.file_size<=cap,"bounded exact member copy")
    destination.parent.mkdir(parents=True,exist_ok=True);A.free_guard(destination.parent)
    total=0;sha=hashlib.sha256()
    with z.open(info) as src,destination.open("xb") as out:
        while True:
            A.deadline(end);raw=src.read(A.CHUNK)
            if not raw:break
            total+=len(raw);C.need(total<=info.file_size<=cap,"member copy exact limit");sha.update(raw);out.write(raw)
        out.flush();os.fsync(out.fileno())
    C.need(total==info.file_size,"complete member copy EOF")
    C.fsync_dir(destination.parent);return {"bytes":total,"sha256":sha.hexdigest()}

def authority(run,jobs,meta,root,p,workflow,artifact_pin):
    C.need(root["schema"]=="hepta.clock4.post-CAS-authority.r0" and
        root["capsule_manifest_sha256"]==sys.argv[2] and root["head_sha"]==run["head_sha"] and
        root["run_id"]==run["id"] and root["trigger_parent"]==p["trigger_parent"],"root-retained actual CAS and original run")
    C.need(run["status"]=="completed" and run["conclusion"]=="success" and type(run["run_attempt"]) is int and
        run["run_attempt"]==1 and run["event"]=="push" and run["head_branch"]=="main" and
        run["path"]==p["workflow_path"] and run["repository"]["full_name"]==K.REPOSITORY and
        run["head_commit"]["id"]==run["head_sha"] and run["head_commit"]["message"].count(p["sole_marker"])==1,
        "actual original Actions run identity and success")
    C.need(jobs["total_count"]==len(jobs["jobs"])==1,"complete original single-job API page")
    job=jobs["jobs"][0]
    C.need(job["id"]==root["job_id"] and job["run_id"]==run["id"] and job["head_sha"]==run["head_sha"] and
        job["name"]=="qualification" and job["status"]=="completed" and job["conclusion"]=="success","original job terminal")
    steps={x["name"]:x for x in job["steps"]};C.need(len(steps)==len(job["steps"]),"unique original steps")
    for name in P["required_GitHub_step_names"]:
        C.need(name in steps and steps[name]["status"]=="completed" and steps[name]["conclusion"]=="success","actual mandatory step "+name)
    C.need(C.pin(workflow)==root["published_workflow"],"complete executed workflow source")
    expected=p["artifact_prefix"]+"-"+run["head_sha"]+"-"+str(run["id"])+"-1"
    C.need(meta["name"]==expected and meta["expired"] is False and meta["workflow_run"]["id"]==run["id"] and
        meta["workflow_run"]["head_sha"]==run["head_sha"] and type(meta["id"]) is int,"original artifact authority")
    C.need(meta["size_in_bytes"]==artifact_pin["bytes"] and meta["digest"]=="sha256:"+artifact_pin["sha256"],"original API size/digest")
    return job

def service_identity(service,outer,run,msha):
    a=service["actions"];before=service["unit_before"];terminal=service["unit_after_main"]
    C.need(a["sha"]==run["head_sha"] and a["run_id"]==str(run["id"]) and type(a["run_attempt"]) is int and a["run_attempt"]==1,"same service run")
    C.need(before["Id"]==terminal["Id"]==service["unit"]+".service" and
        before["Description"]==terminal["Description"]==service["description"] and msha in service["description"] and
        before["MainPID"]==terminal["ExecMainPID"] and
        before["InvocationID"]==terminal["InvocationID"]==service["invocation"] and
        before["ControlGroup"]==service["cgroup"] and terminal["ControlGroup"] in ("",service["cgroup"]) and
        terminal["MainPID"]=="0" and terminal["ExecMainCode"]=="1" and terminal["ExecMainStatus"]=="0" and
        terminal["Result"]=="success" and terminal["ActiveState"]=="active" and terminal["SubState"]=="exited",
        "original retained successful service; failure cleanup is not success")
    C.need(service["main_pidfd_exited"] is True and service["systemd_scope_closed"] is True and
        service["cgroup_before_stop"]["original_group_empty"] is True and service["cgroup_after_stop"]["original_group_empty"] is True and
        service.get("service_cleanup_error") is None and service["stop_returncode"]==0,"held original kernel task/cgroup closure")
    C.need(service["cgroup_limits"]=={"memory.max":str(12*C.GiB),"memory.swap.max":"0","pids.max":"4096","cpu.max":"200000 100000"},
        "actual kernel resource ceilings")
    C.need(outer["original_unit"]==service["unit"] and outer["original_invocation"]==service["invocation"] and
        outer["accepted"] is True and outer["failure"] is None and outer["cgroup_observed_empty"] is True and
        outer["elapsed_seconds"]<7250,"same original outer acceptance")

def main():
    global C,K,A,P
    started=time.monotonic();end=started+180
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(120,125))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,((3<<30)+(16<<20),)*2)
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    before_mask=signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(180)
    if len(sys.argv)!=10:raise ValueError("capsule, manifest, artifact, run, jobs, artifact metadata, workflow, logs, root authority")
    capsule=Path(sys.argv[1]).resolve(strict=True);authenticate(capsule,sys.argv[2])
    sys.path.insert(0,str(capsule/"controls"))
    import custody as C
    import clock_common as K
    import archive_stream as A
    import read_saved as R
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),"actual unmasked reader limits")
    capsule,manifest,binding,P=K.load_capsule(capsule,sys.argv[2])
    artifact=Path(sys.argv[3]).resolve(strict=True);K.free_guard(artifact.parent)
    raw_inputs=[C.read(sys.argv[n],cap) for n,cap in ((4,4*C.MiB),(5,8*C.MiB),(6,4*C.MiB),(7,C.MiB),(9,C.MiB))]
    run,jobs,meta=C.strict(raw_inputs[0]),C.strict(raw_inputs[1]),C.strict(raw_inputs[2])
    root=C.strict(raw_inputs[4]);artifact_pin=A.stream_pin(artifact,A.EVIDENCE_CAP,end)
    job=authority(run,jobs,meta,root,binding,raw_inputs[3],artifact_pin)
    work=artifact.parent/("clock4-external-"+str(run["id"])+"-1");work.mkdir(mode=0o700)
    evidence=work/"evidence";evidence.mkdir(mode=0o700)
    failure=None
    try:
        C.save(work/"READER_INTENT.json",{"schema":"hepta.clock4.external-reader-intent.r0","run_id":run["id"],
            "job_id":job["id"],"artifact":artifact_pin,"capsule_manifest_sha256":sys.argv[2],
            "source_inputs":[{"path":sys.argv[n],**C.pin(raw)} for n,raw in zip((4,5,6,7,9),raw_inputs)],
            "new_candidate_calls":0,"retries":0})
        with original_zip(artifact,artifact_pin,A.EVIDENCE_CAP,100,end) as outer_zip:
            files=[n for n in outer_zip.namelist() if not n.endswith("/")]
            def one(suffix):
                rows=[n for n in files if n.endswith(suffix)]
                C.need(len(rows)==1,"one original "+suffix);return rows[0]
            collector=C.strict(A.read_small_member(outer_zip,one("/COLLECTOR_RESULT.json"),8*C.MiB,end))
            C.need(collector["accepted"] is True and collector["failure"] is None and collector["custody_error"] is None and
                collector["operation_mode"]=="clock4-qualification" and collector["elapsed_seconds"]<240,
                "actual original collector accepted")
            ca=collector["actions"]
            C.need(ca["sha"]==run["head_sha"] and ca["run_id"]==str(run["id"]) and ca["run_attempt"]==1,"collector original authority")
            copied=copy_member(outer_zip,one("/CLOSED_RAW.zip"),work/"CLOSED_RAW.original.zip",3*C.GiB,end)
            C.need(copied==collector["closed"]["archive"],"same original closed bytes")
        closed=work/"CLOSED_RAW.original.zip"
        checked=A.verify_zip(closed,copied,end,raw_cap=A.EVIDENCE_CAP,zip_cap=3*C.GiB,member_cap=A.ZIP_CAP)
        C.need(checked==collector["closed"],"all original closed manifest/CRC/SHA")
        with original_zip(closed,copied,A.EVIDENCE_CAP,200001,end) as z:
            saved_manifest=C.strict(A.read_small_member(z,"MANIFEST.json",32*C.MiB,end))
            names={r["path"] for r in saved_manifest["files"]}
            C.need(not any("FAILURE" in Path(n).name.upper() for n in names),"no original failure marker")
            for row in saved_manifest["files"]:
                n=row["path"]
                cap=A.ZIP_CAP if n=="products/COMPLETE_PRODUCTS.zip" else 32*C.MiB
                pin=copy_member(z,n,evidence/C.relative(n),cap,end)
                C.need(pin=={k:row[k] for k in ("bytes","sha256")},"all extracted exact original bytes")
        published=evidence/"published_capsule"
        C.need(C.read(published/"CAPSULE_MANIFEST.json",2*C.MiB)==C.read(capsule/"CAPSULE_MANIFEST.json",2*C.MiB),"original frozen capsule manifest")
        for name,wanted in manifest["files"].items():
            C.need(C.pin(C.read(published/name,32*C.MiB))==wanted,"all original reviewed inputs")
        worker=C.strict(C.read(evidence/"WORKER_RESULT.json",8*C.MiB))
        saved=C.strict(C.read(evidence/"SAVED_REVIEW_RESULT.json",8*C.MiB))
        outer=C.strict(C.read(evidence/"OUTER_RESULT.json"))
        service=C.strict(C.read(evidence/"ORIGINAL_SERVICE_CONTROL.private.json",16*C.MiB))
        service_identity(service,outer,run,sys.argv[2])
        C.need(worker["status"]=="passed" and worker["clock_tests"]==7 and worker["test_runner_invocations"]==1 and
            worker["ordinary_default_lib_builds_completed"]==1 and worker["nextest_list_invocations"]==1,
            "actual seven tests and one ordinary library")
        C.need([r["label"] for r in worker["phases"]]==P["worker_phase_names"] and
            all(r["returncode"]==0 for r in worker["phases"]),"all14 actual original phases")
        for key in ("HIA_B3_builds","application_ACT_forecast_prior_calls","worker_dispatches","owner_adoptions","automatic_retries"):
            C.need(type(worker[key]) is int and worker[key]==0,"exact clock-only scope "+key)
        R.phase_receipts(evidence,["saved_reader"])
        recomputed=R.audit(evidence,capsule,P,end)
        old=dict(saved);old.pop("elapsed_seconds")
        C.need(recomputed==old,"same saved-output interpretation; no test/clock binary rerun")
        product_review=C.strict(C.read(evidence/"products/PRODUCT_CUSTODY_REVIEW.json"))
        C.need(product_review["verified"] is True and product_review["complete"]==recomputed["product_custody"],"receipt-qualified original product capture")
        logs=Path(sys.argv[8]).resolve(strict=True);logs_pin=A.stream_pin(logs,256*C.MiB,end)
        with original_zip(logs,logs_pin,512*C.MiB,10000,end) as z:C.need(z.namelist(),"complete original workflow logs")
        result={"schema":"hepta.clock4.external-original-review.r0","status":"passed",
            "run_id":run["id"],"job_id":job["id"],"head_sha":run["head_sha"],"attempt":1,"artifact_id":meta["id"],
            "original_artifact":artifact_pin,"original_closed":copied,"closed_custody":checked,"original_logs":logs_pin,
            "clock_tests":7,"ordinary_default_lib_builds":1,"selected_skipped":0,"selected_retries":0,
            "filtered_not_executed":recomputed["filtered_not_executed"],"full_test_ELF_verified":True,
            "all_original_payload_SHA_CRC_verified":True,"new_candidate_calls":0,"new_Rust_builds":0,
            "new_HIA_B3_functions":0,"new_owner_calls":0,"inherited_signal_mask":[int(s) for s in sorted(before_mask)],
            "elapsed_seconds":time.monotonic()-started}
        C.save(work/"RESULT.json",result,8*C.MiB);C.fsync_dir(work)
        A.deadline(end);K.free_guard(work);signal.alarm(0)
    except BaseException as error:
        failure={"schema":"hepta.clock4.external-original-failure.r0","status":"failed","new_candidate_calls":0,
            "error":{"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()},
            "elapsed_seconds":time.monotonic()-started}
        C.save(work/"FAILURE.json",failure,8*C.MiB);C.fsync_dir(work);raise

if __name__=="__main__":main()
