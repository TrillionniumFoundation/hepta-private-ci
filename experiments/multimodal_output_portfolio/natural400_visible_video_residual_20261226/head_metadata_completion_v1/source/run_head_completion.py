"""Normal, create-only metadata supervisor; one fixed fifteen-HEAD child, no GET."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

PYTHON="/usr/bin/python3.14"
PYTHON_SHA="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
IO_SHA="cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4"
SOURCE_CAP=1024*1024
RAW_CAP=32*1024*1024
ARCHIVE_CAP=64*1024*1024

def raw_file(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError("Absolute nonsymlink file")
    with p.open("rb") as h:
        a=os.fstat(h.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:
            raise ValueError("Bounded regular file")
        raw=h.read(cap+1);b=os.fstat(h.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("File changed")
    return raw

def descriptor(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def strict_json(raw):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError("Duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))

def json_raw(v):
    return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def admit_source(root,pin):
    root=Path(root)
    if not root.is_absolute() or root.resolve()!=root or not re.fullmatch("[0-9a-f]{64}",pin):
        raise ValueError("Frozen source root/pin")
    mf=raw_file(root/"SOURCE_MANIFEST.json",65536)
    if hashlib.sha256(mf).hexdigest()!=pin:raise ValueError("Source manifest SHA")
    data=strict_json(mf)
    if data.get("schema")!="natural400.remaining-head-source.v1":raise ValueError("Source schema")
    members=data["members"]
    if type(members) is not dict or not 6<=len(members)<=16:raise ValueError("Small frozen source closure")
    if set(p.name for p in root.iterdir())!=set(members)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Exact source directory inventory")
    originals={};total=0
    for name,expected in members.items():
        if not re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name):raise ValueError("Frozen member filename")
        raw=raw_file(root/name,262144);total+=len(raw)
        if descriptor(raw)!=expected:raise ValueError("Source bytes differ: "+name)
        originals[name]=raw
    if total>SOURCE_CAP:raise ValueError("Source aggregate cap")
    if descriptor(originals["fresh_io.py"])["sha256"]!=IO_SHA:raise ValueError("Original checked IO bytes")
    if Path(__file__).resolve()!=root/"run_head_completion.py":
        raise ValueError("Execute only this admitted source copy")
    originals["SOURCE_MANIFEST.json"]=mf
    spec=importlib.util.spec_from_file_location("fresh_io",root/"fresh_io.py")
    io=importlib.util.module_from_spec(spec);sys.modules["fresh_io"]=io;spec.loader.exec_module(io)
    return originals,io

def admit_publication(path,pin,commit,source_sha,originals):
    raw=raw_file(path,262144)
    if descriptor(raw)["sha256"]!=pin:raise ValueError("Root actual publication bytes")
    pub=strict_json(raw)
    if (pub.get("schema")!="natural400.remaining-head-publication.v1"
        or pub.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or not re.fullmatch("[0-9a-f]{40}",commit)
        or pub.get("commit")!=commit or not re.fullmatch("[0-9a-f]{40}",pub.get("tree",""))
        or pub.get("source_manifest_sha256")!=source_sha
        or pub.get("all_source_paths_readback_equal") is not True
        or pub.get("source_files")!={k:descriptor(v) for k,v in originals.items()}):
        raise ValueError("Actual root publication/source binding")
    return raw,pub

def environment():
    executable=Path(sys.executable).resolve()
    if executable!=Path(PYTHON) or sys.version_info[:3]!=(3,14,4):
        raise ValueError("Original observed Python profile")
    binary=raw_file(executable,16*1024*1024)
    if hashlib.sha256(binary).hexdigest()!=PYTHON_SHA:raise ValueError("Actual Python binary changed")
    return {"executable":str(executable),"version":sys.version,"python_sha256":PYTHON_SHA,
            "pid":os.getpid(),"uid":os.getuid(),"affinity":sorted(os.sched_getaffinity(0)),
            "runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "model_imports":0,"new_GET_attempts":0}

def child(args,originals,io,pub_raw,pub,env):
    output=io.Output(Path(args.output),270,RAW_CAP)
    primary=None;result=None
    try:
        output.put("PUBLICATION.original.json",pub_raw)
        output.json("ADMISSION.json",{"source_manifest_sha256":args.source_manifest_sha256,
            "source_files":{k:descriptor(v) for k,v in originals.items()},"publication":pub,
            "environment":env,"actual_scope":"only remaining HEAD indices 1..15"})
        sys.path.insert(0,str(Path(args.source)))
        from head_remaining import complete
        result=complete(originals["SELECTED_METADATA.json"],originals["PRIOR_HEAD_original.json"],output=output)
    except BaseException as exc:
        primary=exc
        try:output.json("FAILURE.json",{"type":type(exc).__name__,"message":str(exc),
                                      "traceback":traceback.format_exc(),"complete_counts_unknown":result is None})
        except BaseException as failure:exc.add_note("Additional failure-record error: "+repr(failure))
    finally:
        try:
            after,_=admit_source(Path(args.source),args.source_manifest_sha256)
            output.json("SOURCE_AFTER.json",{"same_original_bytes":after==originals,
                "files":{k:descriptor(v) for k,v in after.items()}})
            if after!=originals:raise ValueError("Source changed after observations")
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional source-after error: "+repr(exc))
        try:output.finish("PASSED" if primary is None else "FAILED",
                         None if primary is None else {"type":type(primary).__name__,"message":str(primary)})
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional finalization error: "+repr(exc))
    if primary is not None:raise primary
    print(json.dumps({"complete_fixed_matrix":True,"new_HEADs":15,"inherited_HEADs":1,
        "all_new_HEAD_HTTP200":result["all_new_HEAD_HTTP200"],"new_GETs":0,"output":args.output},sort_keys=True))
    return 0

def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(60,65))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024*1024,64*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def check_return(root,io):
    for name in ("RESULT.json","PROCESS.json","OUTPUT_INDEX.json","ACTUAL_PREFIX.json"):
        raw=io.stable(root/name,RAW_CAP)
        if not raw:raise ValueError("Complete child file required")
    if (root/"FAILURE.json").exists() or (root/"FINALIZATION_FAILURE.json").exists():
        raise ValueError("Original child failure remains")
    result=io.parse(io.stable(root/"RESULT.json",RAW_CAP))
    process=io.parse(io.stable(root/"PROCESS.json",RAW_CAP))
    index=io.parse(io.stable(root/"OUTPUT_INDEX.json",RAW_CAP))
    prefix=io.parse(io.stable(root/"ACTUAL_PREFIX.json",RAW_CAP))
    if (result.get("schema")!="natural400.remaining-head-metadata-result.v1"
        or result.get("complete_fixed_matrix") is not True or result.get("new_HEAD_attempts")!=15
        or result.get("new_HEAD_responses_or_errors_observed")!=15
        or result.get("new_HEAD_returns_or_errors_retained")!=15
        or result.get("inherited_HEAD_observations")!=1
        or any(result.get(k)!=0 for k in ("new_index_zero_HEADs","new_GET_attempts","new_Range_requests",
            "response_body_read_calls","response_body_bytes","retries","redirects_followed","substitutions"))
        or result.get("prior_phase_remains_FAILED") is not True):
        raise ValueError("Exact remaining observation matrix")
    for key in ("attempts","observed_returns_or_errors","retained_returns"):
        if [r["index"] for r in prefix[key]]!=list(range(1,16)):
            raise ValueError("No replay, substitution or omitted attempt")
    selected=io.parse(io.stable(root/"SELECTED_METADATA.original.json",16384))
    prior_raw=io.stable(root/"PRIOR_HEAD.original.json",1024)
    if descriptor(prior_raw)["sha256"]!="7ca0296666547d196e7bb6d9627394fc17c9205a92bb7e062ed368fb86e4b53a":
        raise ValueError("Original first HEAD unchanged")
    observations=result["raw_observations"]
    if (len(observations)!=16 or observations[0]!=io.parse(prior_raw)
        or result.get("selected_sha256")!="7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
        or result.get("prior_head_sha256")!="7ca0296666547d196e7bb6d9627394fc17c9205a92bb7e062ed368fb86e4b53a"):
        raise ValueError("All sixteen fixed observations")
    for position,value in enumerate(observations):
        row=selected["selected"][position]
        if (value["index"]!=position or value["episode_id"]!=row["episode_id"]
            or value["url"]!=row["source_url"]):
            raise ValueError("Immutable source/order binding")
        if position and (value["method"]!="HEAD" or value["response_body_read_calls"]!=0
                         or value["response_body_bytes"]!=0):
            raise ValueError("HEAD only actual-return scope")
    if result["all_new_HEAD_HTTP200"]!=all(v.get("status")==200 and v.get("error") is None for v in observations[1:]):
        raise ValueError("Observed HTTP outcome summary")
    if prefix["error"] is not None or process["status"]!="PASSED" or process["error"] is not None:
        raise ValueError("Child processing failed")
    if process["finalization_errors"] or index["finalization_errors"] or process["pending"] is not None:
        raise ValueError("Child seal failed")
    declared={}
    for row in index["members"]:
        if row["name"] in declared:raise ValueError("Duplicate retained child member")
        io.checked(root,row,RAW_CAP);declared[row["name"]]=row
    expected_process=descriptor(io.stable(root/"PROCESS.json",RAW_CAP))
    if index["process"]!=expected_process:raise ValueError("Original process binding")
    for row in prefix["retained_returns"]:
        rec=row["record"]
        if declared.get(rec["name"])!=rec:raise ValueError("Return descriptor not in retained inventory")
        value=io.parse(io.checked(root,rec,RAW_CAP))
        if value!=result["raw_observations"][row["index"]]:raise ValueError("Raw result/record mismatch")
    return {"complete_observation_success":True,"all_new_HEAD_HTTP200":result["all_new_HEAD_HTTP200"],
            "new_HEADs":15,"inherited_HEADs":1,"media_readiness_not_asserted":True,
            "result":descriptor(io.stable(root/"RESULT.json",RAW_CAP))}

def archive(root,io):
    members={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("No archive symlink")
        if path.is_file():
            name=path.relative_to(root).as_posix()
            raw=io.stable(path,ARCHIVE_CAP);members[name]=descriptor(raw)
    if len(members)>256 or sum(v["bytes"] for v in members.values())>48*1024*1024:
        raise ValueError("Frozen archive inventory bounds")
    mf=io.write(root/"FILE_MANIFEST.json",io.canonical({"schema":"natural400.remaining-head-archive.v1","members":members}))
    members["FILE_MANIFEST.json"]=mf
    target=Path(str(root)+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(members):
            z.writestr(name,io.stable(io.relative(root,name),ARCHIVE_CAP))
    if target.stat().st_size>ARCHIVE_CAP:raise ValueError("Frozen outer ZIP cap")
    with zipfile.ZipFile(target,"r") as z:
        if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):
            raise ValueError("Exact ZIP member names")
        for name,expected in members.items():
            actual=z.read(name)
            if descriptor(actual)!=expected:raise ValueError("Full ZIP SHA/CRC/EOF verification")
    raw=io.stable(target,ARCHIVE_CAP)
    return {"path":str(target),**descriptor(raw),"members":len(members),
            "all_member_SHA_CRC_EOF_verified":True}

def supervise(args,originals,io,pub_raw,pub,env):
    root=Path(args.output)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical owned output")
    if shutil.disk_usage(root.parent).free<128*1024*1024:raise ValueError("128 MiB required free preservation space")
    root.mkdir(parents=False,exist_ok=False,mode=0o700)
    primary=None;terminal=None;success=None;arch=None
    try:
        (root/"source").mkdir(mode=0o700)
        for name,raw in originals.items():io.write(root/"source"/name,raw)
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"REQUEST.json",io.canonical({"source":args.source,
            "source_manifest_sha256":args.source_manifest_sha256,"publication":pub,
            "environment":env,"child_timeout_seconds":300,"cooperative_seconds":270,
            "normal_timeout_seconds":360,"head_socket_seconds":15,"new_HEAD_cap":15,"new_GET_cap":0}))
        command=[PYTHON,"-I","-S","-B",str(root/"source"/"run_head_completion.py"),
            "--child","--source",str(root/"source"),"--source-manifest-sha256",args.source_manifest_sha256,
            "--publication",str(root/"PUBLICATION.original.json"),"--publication-sha256",args.publication_sha256,
            "--published-commit",args.published_commit,"--output",str(root/"metadata")]
        started=time.monotonic();timed_out=False
        with (root/"stdout.original").open("xb") as out,(root/"stderr.original").open("xb") as err:
            child_process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=out,stderr=err,preexec_fn=limits)
            try:code=child_process.wait(timeout=300)
            except subprocess.TimeoutExpired:
                timed_out=True;child_process.kill();code=child_process.wait()
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        terminal={"command":command,"exit_code":code,"timed_out":timed_out,
            "wall_seconds":time.monotonic()-started,"stdout":descriptor(io.stable(root/"stdout.original",RAW_CAP)),
            "stderr":descriptor(io.stable(root/"stderr.original",RAW_CAP)),
            "normal_operator_status_separately_required":True}
        io.write(root/"CHILD_TERMINAL.json",io.canonical(terminal))
        if timed_out or code!=0:raise RuntimeError("Original child did not complete")
        success=check_return(root/"metadata",io)
        io.write(root/"READBACK.json",io.canonical(success))
    except BaseException as exc:
        primary=exc
        try:io.write(root/"OUTER_FAILURE.json",io.canonical({"type":type(exc).__name__,
            "message":str(exc),"traceback":traceback.format_exc(),"terminal":terminal}))
        except BaseException as secondary:exc.add_note("Additional outer failure retention: "+repr(secondary))
    finally:
        try:io.write(root/"OUTER_RESULT.json",io.canonical({"observation_validation":success,
            "error":None if primary is None else {"type":type(primary).__name__,"message":str(primary)},
            "archive_and_normal_exit_zero_still_required":True,"no_media_GET":True}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional outer result failure: "+repr(exc))
        try:
            arch=archive(root,io)
            io.write(root/"ARCHIVE_RECEIPT.json",io.canonical(arch))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional archive failure: "+repr(exc))
            try:io.write(root/"FINALIZATION_FAILURE.json",io.canonical({"error":repr(exc)}))
            except BaseException:pass
    if primary is not None:raise primary
    print(json.dumps({"observation_validation":success,"archive":arch,"no_media_GET":True},sort_keys=True))
    return 0

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--publication",required=True)
    parser.add_argument("--publication-sha256",required=True)
    parser.add_argument("--published-commit",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--child",action="store_true")
    args=parser.parse_args()
    originals,io=admit_source(Path(args.source),args.source_manifest_sha256)
    pub_raw,pub=admit_publication(args.publication,args.publication_sha256,args.published_commit,
                                args.source_manifest_sha256,originals)
    env=environment()
    return child(args,originals,io,pub_raw,pub,env) if args.child else supervise(args,originals,io,pub_raw,pub,env)

if __name__=="__main__":
    raise SystemExit(main())
