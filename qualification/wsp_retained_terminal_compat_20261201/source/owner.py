"""One source-authenticated owner; unchanged P_ALL group supervisor, new limits."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def record(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if len(raw)>1<<20:raise ValueError("bounded owner record")
    with Path(path).open("xb") as stream:
        if stream.write(raw)!=len(raw):raise OSError("short owner record")
        stream.flush();os.fsync(stream.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)

def main():
    started=time.monotonic();os.umask(0o077)
    request_path,request_sha=sys.argv[1:]
    request_raw=Path(request_path).read_bytes()
    if pin(request_raw)["sha256"]!=request_sha:raise ValueError("original request")
    request=json.loads(request_raw)
    if set(request)!={"schema","study_identity","source_root","protocol_sha256","inputs","output","cache_root","native_executable"} or request["schema"]!="hepta-fresh5-legacy-terminal-compat-owner-request-v1":
        raise ValueError("new owner request shape")
    source=Path(request["source_root"]).resolve(strict=True)
    if source!=Path(__file__).resolve().parent:raise ValueError("fixed source root")
    raw=(source/"PROTOCOL.json").read_bytes()
    if pin(raw)["sha256"]!=request["protocol_sha256"]:raise ValueError("original protocol")
    p=json.loads(raw)
    if p["status"]!="FROZEN_FOR_ONE_LEGACY_TERMINAL_COMPAT_QUALIFICATION":raise ValueError("DRAFT owner cannot run")
    if request["study_identity"]!=p["study_identity"]:raise ValueError("one immutable new study identity")
    expected=dict(child_wall_seconds=370,cleanup_wall_seconds=5,whole_cpu_seconds=320,whole_wall_seconds=390)
    if p["owner_limits"]!=expected:raise ValueError("new explicit resource profile")
    for name,q in p["source_files"].items():
        f=source/name
        if f.is_symlink() or pin(f.read_bytes())!=q:raise ValueError("whole owner/source closure")
    if p["source_files"]["owned_process.py"]!=dict(bytes=12828,sha256="1d7f22368b547c8bdf573502e53c019b8f64453de64394904d87de87dbfd9e1a"):
        raise ValueError("original P_ALL code identity")
    inherited=sorted(os.sched_getaffinity(0))
    if not inherited:raise ValueError("nonempty initial affinity")
    if p["public_setup_policy"]["affinity"]!="minimum inherited allowed CPU, set once by owner":
        raise ValueError("predeclared CPU selection")
    os.sched_setaffinity(0,{inherited[0]})
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard!=resource.RLIM_INFINITY and hard<485:
        raise ValueError("original supervisor bootstrap requires inherited485 hardCPU")
    sys.path.insert(0,str(source))
    if "owned_process" in sys.modules:raise ValueError("fresh owner import")
    import owned_process as O
    if Path(O.__file__).resolve()!=source/"owned_process.py":raise ValueError("owner import origin")
    output=Path(request["output"])
    if not output.is_absolute():raise ValueError("frozen absolute owned output")
    available=os.statvfs(output.parent)
    if available.f_bavail*available.f_frsize<2<<30 or p["required_free_bytes"]!=2<<30:
        raise ValueError("unchanged2GiB local admission before any child")
    output.mkdir(mode=0o700,exist_ok=False)
    # This fixed root is the once-only claim. Any prior/unknown directory refuses.
    record(output/"CLAIM.json",dict(study_identity=p["study_identity"],request_sha256=request_sha,
        protocol_sha256=request["protocol_sha256"],source_files=p["source_files"],
        no_retry_or_source_upgrade_refresh=True,inherited_allowed_cpus=inherited,selected_cpu=inherited[0]))
    record(output/"REQUEST.original.json",request)
    process=None;error=None;result=dict(schema="hepta-fresh5-legacy-terminal-compat-owned-final-v1",
        status="FAILED",protocol_sha256=request["protocol_sha256"],request_sha256=request_sha,
        whole_cpu_seconds=None,whole_wall_seconds=None,archive=None,process=None,
        old_supervisor_inherited_cpu=[480,485],new_entry_cpu=[310,315],body_cpu=300,
        setup_included_in_body=True,public_setup_extra_subbudget=[15,20],
        native_leaves_in_body_and_waited_tree_total=True,prior_numeric235_status="FAILED_UNCHANGED",
        whole_budget_is_measured_acceptance=True,cloud_owner_qualification_inherited=False,
        numerical_qualification_requires_complete_science=True,production_adoption=False)
    try:
        argv=[sys.executable,"-I","-B","-S",str(source/"run.py"),str(source/"PROTOCOL.json"),
            request["protocol_sha256"],request["inputs"],str(output/"science"),str(output/"public_assets"),
            request["cache_root"],request["native_executable"]]
        provenance=dict(request_sha256=request_sha,protocol_sha256=request["protocol_sha256"],
            new_resource_profile=expected,original_supervisor_source=p["source_files"]["owned_process.py"])
        # No credentials, linker overrides or feature-disable variables enter the
        # offline child. NumPy is loaded only from the checked local wheel.
        env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","TZ") if k in os.environ}
        _,process=O.supervise(argv,output/"process",provenance,environment=env,
            run_wall=370,cleanup_wall=5)
        result["process"]=process
        if not process["cleanup_certain"] or not process["child_reaped"] or not process["process_group_terminated"]:
            result["status"]="UNKNOWN_CLEANUP"
        else:
            # No traversal is permitted until the whole writer group is reaped.
            # Fixed nested native files are folded into one flat retained ZIP.
            import native_retention
            if Path(native_retention.__file__).resolve()!=source/"native_retention.py":
                raise ValueError("native retention import origin")
            result["native_leaf_archive"]=native_retention.pack(output/"native_leafs",
                output/"science"/"NATIVE_LEAF_RESULTS.zip")
            members={}
            roots=[("science",output/"science"),("process",output/"process")]
            for prefix,root in roots:
                if not root.exists():continue
                paths=sorted(root.iterdir())
                if len(paths)>512:raise ValueError("bounded complete prefix member count")
                for path in paths:
                    st=path.lstat()
                    if (not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>32<<20):
                        raise ValueError("owned flat complete prefix")
                    members[prefix+"/"+path.name]=path.read_bytes()
            for name in ("CLAIM.json","REQUEST.original.json"):members[name]=(output/name).read_bytes()
            if len(members)>544 or sum(map(len,members.values()))>64<<20:
                raise ValueError("whole prefix retention cap")
            manifest={name:pin(body) for name,body in members.items()}
            archive=output/"RESULTS.zip"
            with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED) as z:
                for name,body in members.items():z.writestr(name,body)
                z.writestr("ARTIFACT_MEMBERS.json",json.dumps(manifest,sort_keys=True,separators=(",",":")))
            with archive.open("rb") as f:os.fsync(f.fileno())
            fd=os.open(output,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
            with zipfile.ZipFile(archive) as z:
                if len(z.namelist())!=len(manifest)+1 or set(z.namelist())!=set(manifest)|{"ARTIFACT_MEMBERS.json"} or z.testzip() is not None:
                    raise ValueError("complete numeric prefix ZIP")
                for name,body in members.items():
                    if z.read(name)!=body:raise ValueError("whole prefix byte readback")
            raw_archive=archive.read_bytes()
            if len(raw_archive)>64<<20:raise ValueError("archive byte cap")
            result["archive"]=dict(pin(raw_archive),members=len(members)+1)
            result["public_assets_retention"]="Excluded derived unpacked public wheel; original whole wheel and complete member manifest retained."
            science=json.loads(members["science/RESULT.json"]) if "science/RESULT.json" in members else {"status":"MISSING"}
            result["scientific_status"]=science["status"]
            if (process["terminal"]=="SUCCEEDED" and process["child_exit_code"]==0
                and not process["orphan_receipts"] and science["status"]=="COMPLETE"):
                result["status"]="COMPLETE"
    except BaseException as exc:
        error=exc;result["error"]=dict(type=type(exc).__name__,message=str(exc)[:2048])
        result["status"]="UNKNOWN_CLEANUP" if process is None or not process.get("cleanup_certain") else "FAILED"
        try:record(output/"OWNER_ERROR.json",dict(traceback=traceback.format_exc()))
        except BaseException as secondary:result["error_retention_failed"]=type(secondary).__name__
    finally:
        own=resource.getrusage(resource.RUSAGE_SELF)
        waited=None if process is None or not process.get("scientific_cost_complete") else process["scientific_cpu_seconds"]
        result["owner_self_cpu_seconds"]=own.ru_utime+own.ru_stime
        result["waited_child_cpu_seconds"]=waited
        result["whole_cpu_seconds"]=None if waited is None else waited+result["owner_self_cpu_seconds"]
        result["whole_wall_seconds"]=time.monotonic()-started
        if result["status"]=="COMPLETE" and (result["whole_cpu_seconds"] is None or result["whole_cpu_seconds"]>320 or result["whole_wall_seconds"]>390):
            result["status"]="FAILED";result["budget_exceeded"]=True
        result["unmeasured_tail"]="Final owner record/write/exit is accounted by the external wait4 receipt."
        record(output/"OWNER_FINAL.json",result)
        print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result["status"]=="COMPLETE" else 1

if __name__=="__main__":raise SystemExit(main())
