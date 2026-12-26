"""One explicitly authorized phase on the normal host; no retry or phase chaining."""
import argparse
import hashlib
import importlib.metadata
import platform
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback
import zipfile

def digest(raw):return hashlib.sha256(raw).hexdigest()
def exact(desc,cap):
    from fresh_io import stable
    if type(desc) is not dict or set(desc)!={"path","bytes","sha256"}:raise ValueError("Absolute pinned original")
    raw=stable(desc["path"],cap)
    if len(raw)!=desc["bytes"] or digest(raw)!=desc["sha256"]:raise ValueError("Original input identity")
    return raw
def source(root,pin):
    from fresh_io import stable,parse
    raw=stable(root/"SOURCE_MANIFEST.json",262144)
    if digest(raw)!=pin:raise ValueError("Frozen source manifest")
    manifest=parse(raw);originals={"SOURCE_MANIFEST.json":raw}
    for row in manifest["members"]:
        name=row["path"]
        if "/" in name or name in ("",".","..") or name in originals:raise ValueError("Flat exact source closure")
        body=stable(root/name,1048576)
        if len(body)!=row["bytes"] or digest(body)!=row["sha256"]:raise ValueError("Complete source identity: "+name)
        originals[name]=body
    return originals

def execute(role,p,output,store):
    if role=="registry":
        import fresh_registry as r
        if set(p)!={"metadata"} or set(p["metadata"])!=set(r.PINS):raise ValueError("Five fixed metadata inputs")
        raw,pin=r.freeze_selection({k:exact(v,262144) for k,v in p["metadata"].items()})
        file=output.put("SELECTED_METADATA.json",raw)
        return {"selected_manifest":file,"new_annotation_or_media_reads":0,"new_models":0}
    if role=="head":
        import fresh_fetch as a
        if set(p)!={"selected"}:raise ValueError("HEAD inputs")
        selected=exact(p["selected"],65536)
        result=a.head(selected,p["selected"]["sha256"],output=output)
        file=output.json("HEAD_PLAN.json",result)
        return {"head_plan":file,"actual_selected_sources":16,"source_body_reads":0}
    if role=="get":
        import fresh_fetch as a
        if set(p)!={"selected","head_plan"}:raise ValueError("Full GET inputs")
        result=a.get(exact(p["selected"],65536),p["selected"]["sha256"],
            exact(p["head_plan"],262144),p["head_plan"]["sha256"],output=output)
        file=output.json("MEDIA_MANIFEST.json",result)
        return {"media_manifest":file,"actual_full_sources":16,"automatic_substitution":False}
    if role=="prepare":
        import fresh_prepare as a
        required={"selected","media_manifest","media_root","annotation_train","annotation_validation"}
        if set(p)!=required:raise ValueError("Private preparation inputs")
        return a.prepare(exact(p["selected"],65536),p["selected"]["sha256"],p["media_root"],
            exact(p["media_manifest"],262144),p["media_manifest"]["sha256"],
            {"train":exact(p["annotation_train"],10*1024**2),"validation":exact(p["annotation_validation"],2*1024**2)},
            output=output,store=store)
    if role=="encode":
        import fresh_encode as a
        if set(p)!={"observed_manifest","observed_root","model_root","model_api","runtime_lock"}:raise ValueError("Observed encoder inputs")
        return a.run(p["observed_root"],exact(p["observed_manifest"],262144),p["observed_manifest"]["sha256"],
            p["model_root"],exact(p["model_api"],65536),exact(p["runtime_lock"],65536),output=output,store=store)
    if role=="generate_score":
        import fresh_owner as owner_api
        import fresh_generate as gen
        import fresh_score as score
        from fresh_io import parse
        from n4_meter import Meter
        required={"observed_manifest","observed_root","embedding_manifest","embedding_root",
                  "owner_manifest","owner_root","private_manifest","private_root"}
        if set(p)!=required:raise ValueError("Fixed source/owner/cohort assessment inputs")
        meter=Meter(store);meter.phase="fresh_3arm";meter.case="prospective16"
        try:
            owner=owner_api.load(p["owner_root"],exact(p["owner_manifest"],65536),
                                 p["owner_manifest"]["sha256"],store=store)
            observed=exact(p["observed_manifest"],262144);encoded=exact(p["embedding_manifest"],262144)
            cohort,gate=gen.run(owner,p["observed_root"],observed,p["observed_manifest"]["sha256"],
                p["embedding_root"],encoded,p["embedding_manifest"]["sha256"],meter=meter)
            output.json("GENERATION_BEFORE_ANY_TARGET_OPEN.json",gate)
            # This is the first private-target manifest read in this process.
            targets=score.release_targets(cohort,gate,parse(observed),p["private_root"],
                exact(p["private_manifest"],65536),p["private_manifest"]["sha256"],meter=meter)
            assessed=score.score(cohort,targets,meter=meter)
            analytic=score.analytic_matched_policy(cohort,assessed,meter=meter)
            meter.snapshot("fresh_complete_assessment",{"actual":assessed,"analytic_only":analytic})
            return {"schema":"natural400.fresh-three-arm-result.v2","generation":gate,
                "summaries":assessed["summaries"],"actual_meter":meter.record(),
                "analytic_only_matched_policy_rows":16,"actual_qvi_ticks":0,
                "actual_actor_calls":0,"actual_innovation_calls":0,"actual_c0_calls":0,
                "automatic_selection_training_or_deployment":False}
        finally:meter.finish()
    raise ValueError("Unknown fixed phase")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",required=True);parser.add_argument("--authorization",required=True)
    parser.add_argument("--source-manifest",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root))
    from fresh_io import stable,parse,canonical,write,Output
    config_raw=stable(args.config,262144);auth_raw=stable(args.authorization,65536)
    config,auth=parse(config_raw),parse(auth_raw)
    if set(config)!={"schema","role","parameters","normal_h_idempotency_key","python_executable_sha256","prior_success_authorizations","runtime_lock"} or config["schema"]!="natural400.fresh-phase-config.v2":
        raise ValueError("Root-frozen exact phase configuration")
    role=config["role"]
    plans=parse(stable(root/"EXECUTION_PLAN.json",65536))
    if role not in plans["roles"]:raise ValueError("One fixed role")
    plan=plans["roles"][role]
    if (auth.get("schema")!="natural400.fresh-phase.root-authorization.v2"
        or auth.get("config_sha256")!=digest(config_raw) or auth.get("source_manifest_sha256")!=args.source_manifest
        or auth.get("role")!=role or auth.get("execution_authorized") is not True
        or auth.get("all_source_bytes_verified") is not True
        or auth.get("normal_h_idempotency_key")!=config["normal_h_idempotency_key"]
        or not isinstance(auth.get("actual_source_commit"),str) or len(auth["actual_source_commit"])!=40):
        raise ValueError("Actual root source/config/publication authorization required")
    p=config["parameters"]
    expected={"registry":{},
        "head":{"registry":"selected"},
        "get":{"registry":"selected","head":"head_plan"},
        "prepare":{"registry":"selected","get":"media_manifest"},
        "encode":{"prepare":"observed_manifest"},
        "generate_score":{"prepare":"observed_manifest","encode":"embedding_manifest"}}[role]
    prior=config["prior_success_authorizations"]
    if type(prior) is not list or len(prior)!=len(expected) or {r.get("role") for r in prior}!=set(expected):
        raise ValueError("Exact predecessor role set")
    for row in prior:
        if (row.get("actual_terminal_exit0") is not True or row.get("full_archive_verified") is not True
            or row.get("source_manifest_sha256")!=args.source_manifest
            or row.get("result_payload_sha256")!=p[expected[row["role"]]]["sha256"]):
            raise ValueError("Root-authorized predecessor and exact input payload binding")
    originals=source(root,args.source_manifest)
    actual_runtime=None
    if role in ("prepare","encode","generate_score"):
        from fresh_model_admission import LOCK_SHA
        lock_raw=exact(config["runtime_lock"],65536)
        if digest(lock_raw)!=LOCK_SHA:raise ValueError("Fixed complete scientific environment lock")
        lock=parse(lock_raw)
        packages={d.metadata["Name"].lower().replace("_","-").replace(".","-"):d.version
            for d in importlib.metadata.distributions() if d.metadata.get("Name")}
        if platform.python_version()!=lock["python"] or packages!=lock["packages"] or platform.system()!="Linux":
            raise ValueError("Actual complete numerical environment differs")
        actual_runtime={"lock_sha256":LOCK_SHA,"python":platform.python_version(),"packages":packages}
        if role=="encode" and p["runtime_lock"]!=config["runtime_lock"]:raise ValueError("One encoder environment binding")
    elif config["runtime_lock"] is not None:raise ValueError("Metadata stages do not import a numerical environment")
    executable=Path(sys.executable).resolve()
    if digest(stable(executable,64*1024**2))!=config["python_executable_sha256"]:raise ValueError("Actual Python executable identity")
    outroot=Path(args.output)
    if not outroot.is_absolute() or outroot.resolve()!=outroot:raise ValueError("Fresh canonical output")
    if shutil.disk_usage(outroot.parent).free<plan["free_bytes"]:raise ValueError("Fixed available-space admission")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    for n,v in {"CPU":(plan["cpu_seconds"],plan["cpu_seconds"]+30),"AS":(plan["memory_bytes"],)*2,
                "FSIZE":(plan["archive_bytes"],)*2,"NOFILE":(128,128),"CORE":(0,0)}.items():
        resource.setrlimit(getattr(resource,"RLIMIT_"+n),v)
    job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    os.umask(0o077)
    output=Output(outroot,plan["work_seconds"],plan["output_bytes"]);store=None
    failed=None;final_errors=[];result=None
    try:
        output.put("CONFIG.original.json",config_raw);output.put("AUTHORIZATION.original.json",auth_raw)
        for name,raw in originals.items():output.put("source/"+name,raw)
        output.json("ADMISSION.json",{"role":role,"source_manifest_sha256":args.source_manifest,
            "actual_commit":auth["actual_source_commit"],"actual_runtime":actual_runtime,"python":str(executable),"python_sha256":config["python_executable_sha256"],
            "normal_h_job":job,"requested_plan":plan,
            "actual_rlimits":{n:list(resource.getrlimit(getattr(resource,"RLIMIT_"+n))) for n in ("CPU","AS","FSIZE","NOFILE","CORE")},
            "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
            "prior_success_authority":"Root checked actual terminal and full archive; this field is not a cryptographic attestation"})
        if role in ("prepare","encode","generate_score"):
            from n4_retention import Store
            store=Store(outroot/"returns",seconds=plan["work_seconds"],raw_cap=plan["return_raw_bytes"])
            store.deadline=min(store.deadline,output.deadline)
        result=execute(role,config["parameters"],output,store)
        output.json("RESULT.json",{"status":"PASSED","role":role,"source_manifest_sha256":args.source_manifest,"result":result})
    except BaseException as e:
        failed={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        try:output.json("FAILURE.json",failed)
        except BaseException as x:final_errors.append({"stage":"failure","error":repr(x)})
    finally:
        if store is not None:
            try:store.close()
            except BaseException as x:final_errors.append({"stage":"return_store_close","error":repr(x)})
        if os.environ.get("HEPTA_RUNTIME_JOB_ID")!=job:final_errors.append({"stage":"normal_job_identity","error":"changed"})
        try:
            for name,raw in originals.items():
                if stable(root/name,1048576)!=raw:raise ValueError("Source changed: "+name)
        except BaseException as x:final_errors.append({"stage":"source_after","error":repr(x)})
        try:output.finish("PASSED" if failed is None and not final_errors else "FAILED",
            {"primary":failed,"finalization_errors":final_errors} if failed or final_errors else None)
        except BaseException as x:final_errors.append({"stage":"phase_finalization","error":repr(x)})
    # Always attempt a full original prefix archive after computation/finalization failure.
    archive=outroot.with_suffix(".original.zip");archive_record=None
    try:
        members=[]
        for path in sorted(outroot.rglob("*")):
            if path.is_symlink():raise ValueError("Unexpected output symlink")
            if path.is_file():
                h=hashlib.sha256();n=0
                with path.open("rb") as handle:
                    for chunk in iter(lambda:handle.read(1048576),b""):n+=len(chunk);h.update(chunk)
                members.append({"name":path.relative_to(outroot).as_posix(),"bytes":n,"sha256":h.hexdigest()})
        write(outroot/"FULL_PREFIX_MANIFEST.json",canonical({"members":members,"failed":failed,"finalization_errors":final_errors}))
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for path in sorted(outroot.rglob("*")):
                if path.is_file():z.write(path,path.relative_to(outroot).as_posix())
        with archive.open("rb") as handle:os.fsync(handle.fileno())
        h=hashlib.sha256();n=0
        with archive.open("rb") as handle:
            for chunk in iter(lambda:handle.read(1048576),b""):n+=len(chunk);h.update(chunk)
        if n>plan["archive_bytes"]:raise ValueError("Full original archive exceeds frozen gate")
        with zipfile.ZipFile(archive) as z:
            if z.testzip() is not None:raise ValueError("Original archive CRC differs")
        archive_record={"path":str(archive),"bytes":n,"sha256":h.hexdigest()}
    except BaseException as x:final_errors.append({"stage":"full_prefix_archive","error":repr(x)})
    receipt={"status":"PASSED" if failed is None and not final_errors and archive_record else "FAILED",
        "role":role,"normal_h_job":job,"source_manifest_sha256":args.source_manifest,"primary_error":failed,
        "finalization_errors":final_errors,"original_archive":archive_record,
        "no_retry":True,"models_or_targets_replayed":False}
    try:write(outroot.with_suffix(".RECEIPT.json"),canonical(receipt))
    except BaseException as x:
        receipt["status"]="FAILED";receipt["receipt_error"]=repr(x)
    print(json.dumps(receipt,sort_keys=True,allow_nan=False),flush=True)
    return 0 if receipt["status"]=="PASSED" else 1

if __name__=="__main__":raise SystemExit(main())
