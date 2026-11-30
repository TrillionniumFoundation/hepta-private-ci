"""Owned entry API; whole source admission precedes numerical imports."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import sys
import time


def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def unique(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate JSON key")
        out[key]=value
    return out


def parse(raw):
    def invalid(value):raise ValueError("nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def pin(raw):return dict(bytes=len(raw),sha256=digest(raw))


def save(path,value):
    raw=canonical(value)+b"\n"
    with Path(path).open("xb") as f:
        if f.write(raw)!=len(raw):raise OSError("whole diagnostic JSON write")
        f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(raw)


def modules(root,p,work,budget):
    for name,expected in p["source_files"].items():
        parts=Path(name).parts
        if Path(name).is_absolute() or not parts or any(x in (".","..") for x in parts):
            raise ValueError("relative source closure")
        path=root/name
        if path.is_symlink() or not path.is_file():raise ValueError("complete regular source closure")
        budget();raw=path.read_bytes()
        work["source_bytes_read"]=work.get("source_bytes_read",0)+len(raw)
        if pin(raw)!=expected:raise ValueError("whole source SHA differs: "+name)
        work["source_files_verified"]=work.get("source_files_verified",0)+1
    names=("data_contract","value_graph","own_context","exact_dag_certificate","world_journal",
        "frame_groups","paired_retention","seen_inputs","seen_replay")
    for name in names:
        old=sys.modules.get(name)
        if old is not None and Path(getattr(old,"__file__","")).resolve()!=(root/(name+".py")).resolve():
            raise ValueError("foreign preloaded research module: "+name)
    sys.path.insert(0,str(root))
    result={}
    for name in names:
        obj=importlib.import_module(name)
        if Path(obj.__file__).resolve()!=(root/(name+".py")).resolve():
            raise ValueError("wrong research module origin")
        result[name]=obj
    return result


def run(config,out,budget,numeric_capsule):
    """No fork/download/provider/entropy; outer owns original setup origin and cleanup."""
    started=time.process_time();wall=time.monotonic();work={};verified={};loaded={};ctx=None
    report=dict(schema="hepta-seen437-numpy213-study-v1",status="STARTED",work=work,
        original_inputs=verified,old_cached_parity=None,actual_fresh_worlds=0,entropy_draws=0,
        production_adoption=False,complete_old_worlds=0,arithmetic_audit=None,
        numeric_profile_authority_checked_by_outer=False)
    root=Path(config["source_root"]).resolve();out=Path(out)
    if out.is_symlink() or not out.is_dir() or any(out.iterdir()):
        raise ValueError("unique owned empty diagnostic output directory")
    events=(out/"PREFIX.jsonl").open("xb",buffering=0)
    def event(stage):
        raw=canonical(dict(stage=stage,work=dict(work),verified_inputs=dict(verified),
            cpu_body_seconds=time.process_time()-started,wall_body_seconds=time.monotonic()-wall))+b"\n"
        if events.tell()+len(raw)>1<<20:raise ValueError("bounded diagnostic prefix")
        if events.write(raw)!=len(raw):raise OSError("whole prefix record")
        os.fsync(events.fileno());budget()
    try:
        if set(config)!={"capacity_archive","cohort_archive","source_root","protocol_sha256"}:
            raise ValueError("exact predeclared entry configuration")
        raw=(root/"SEEN_PROTOCOL.json").read_bytes()
        work["protocol_bytes_read"]=len(raw)
        if digest(raw)!=config["protocol_sha256"]:raise ValueError("whole frozen protocol identity")
        p=parse(raw)
        if p["status"]!="FROZEN_FOR_ONE_SEEN437_NUMPY213_PREFLIGHT":
            raise ValueError("DRAFT cannot execute actual private inputs")
        if Path(__file__).resolve()!=root/"seen_run.py":raise ValueError("entry source origin")
        event("SOURCE_ADMISSION_STARTED");loaded=modules(root,p,work,budget)
        import numpy as np
        if (np.__version__!="2.1.3" or sys.version_info[:2]!=(3,13) or sys.platform!="linux"
                or platform.machine()!="x86_64" or not sys.dont_write_bytecode or
                type(numeric_capsule) is not dict or numeric_capsule.get("numpy_version")!="2.1.3"):
            raise ValueError("independent CPython3.13/Linuxx86_64/NumPy2.1.3/-B profile")
        report["numeric_capsule"]=numeric_capsule
        report["numeric_capsule_file"]=save(out/"NUMERIC_CAPSULE.json",numeric_capsule)
        I=loaded["seen_inputs"];J=loaded["world_journal"];G=loaded["frame_groups"]
        vg=loaded["value_graph"];original_before=dict(vg.WORK)
        report["source_protocol"]=pin(raw);event("SOURCE_ADMISSION_COMPLETED")
        files={name:I.archive(config[name+"_archive"],p["original_archives"][name],work,budget,
            verified,name) for name in ("capacity","cohort")}
        event("ORIGINAL_ARCHIVES_VERIFIED")
        data=I.recover(files["capacity"],files["cohort"],p["fixed_case"],np,J,G,work,budget)
        report["original_current"]=data["original_current"]
        report["selected_original_members"]=data["selected_original_members"]
        report["old_numeric_profile"]="Original stored ROG NumPy2.3.5 results, not requalified here"
        event("ORIGINAL_FRAME_AND_HEADS_RECOVERED")
        semantic={name:dict(path=str(root/item["path"]),bytes=item["bytes"],sha256=item["sha256"])
            for name,item in p["semantic_sources"].items()}
        work["semantic_source_loads_attempted"]=1;budget()
        ctx=loaded["own_context"].load(semantic);work["semantic_source_loads_completed"]=1
        event("SEMANTIC_SOURCE_READY")
        science=out/"REPLAY";science.mkdir(mode=0o700);J.sync_directory(out)
        result=loaded["seen_replay"].replay(data,science,ctx,vg,loaded["exact_dag_certificate"],
            loaded["data_contract"],work,budget)
        report.update(status="COMPLETE",old_cached_parity=result["old_cached_parity"],replay=result,
            original_work_delta={k:vg.WORK[k]-original_before[k] for k in original_before},
            arithmetic_audit=dict(ctx.arithmetic_audit),
            body_cpu_seconds=time.process_time()-started,body_wall_seconds=time.monotonic()-wall,
            complete_old_worlds=1,actual_new_graph_builds=0,actual_new_candidates=0,
            new_profile_quality_and_full_owner_authentication_required=True)
        event("DIAGNOSTIC_COMPLETED")
        save(out/"RESULT.json",report)
        budget()
        return report
    except BaseException as error:
        report.update(status="FAILED",error=dict(type=type(error).__name__,message=str(error)[:2048]),
            body_cpu_seconds=time.process_time()-started,body_wall_seconds=time.monotonic()-wall)
        report["arithmetic_audit"]=None if ctx is None else dict(ctx.arithmetic_audit)
        if "value_graph" in loaded:
            report["original_work_counters_observed"]=dict(loaded["value_graph"].WORK)
        try:
            save(out/("FAILURE_AFTER_RESULT.json" if (out/"RESULT.json").exists() else "RESULT.json"),report)
        except BaseException as secondary:
            report["failure_record_unknown"]=dict(type=type(secondary).__name__,message=str(secondary)[:512])
        raise
    finally:
        events.close()
