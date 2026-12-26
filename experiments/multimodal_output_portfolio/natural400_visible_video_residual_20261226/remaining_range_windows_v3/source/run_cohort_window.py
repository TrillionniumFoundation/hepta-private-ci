"""One separately bounded original remaining window; no HEAD/selector replay."""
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

IO_SHA="cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4"
RAW_CAP=192*1024*1024
ZIP_CAP=256*1024*1024

def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(xs):
        out={}
        for k,v in xs:
            if k in out:raise ValueError("Duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Nonfinite JSON")))
def read(path,cap):
    p=Path(path)
    if not p.is_absolute() or any(x.is_symlink() for x in (p,*p.parents)):raise ValueError("Absolute nonsymlink original")
    with p.open("rb") as h:
        a=os.fstat(h.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded regular file")
        raw=h.read(cap+1);b=os.fstat(h.fileno())
    token=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Original file changed")
    return raw

def source_admission(args):
    root=Path(args.source)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical frozen source")
    mf=read(root/"SOURCE_MANIFEST.json",65536)
    if desc(mf)["sha256"]!=args.source_manifest_sha256:raise ValueError("Source manifest pin")
    value=parse(mf)
    if value.get("schema")!="natural400.remaining-range-window-source.v3":raise ValueError("Source profile")
    members=value["members"]
    if not 10<=len(members)<=32 or set(p.name for p in root.iterdir())!=set(members)|{"SOURCE_MANIFEST.json"}:
        raise ValueError("Exact complete source directory")
    originals={}
    for name,pin in members.items():
        if not re.fullmatch(r"[A-Za-z0-9_]+[.][A-Za-z0-9_]+",name):raise ValueError("Frozen filename")
        raw=read(root/name,1024*1024)
        if desc(raw)!=pin:raise ValueError("Source differs: "+name)
        originals[name]=raw
    originals["SOURCE_MANIFEST.json"]=mf
    if sum(map(len,originals.values()))>2*1024*1024:raise ValueError("Small source closure")
    if desc(originals["fresh_io.py"])["sha256"]!=IO_SHA:raise ValueError("Original checked IO helper")
    if Path(__file__).resolve()!=root/"run_cohort_window.py":raise ValueError("Execute admitted entry")
    plan=parse(originals["EXECUTION_PLAN.json"])
    if (plan.get("schema")!="natural400.remaining-range-execution-plan.v3"
        or plan.get("indices")!=list(range(1,16)) or plan.get("max_concurrent_jobs")!=1):
        raise ValueError("Fixed independent-window schedule")
    expected=Path(plan["owned_root"])/("first_window_%02d_v3"%args.selection_index)
    if args.child:expected=expected/"science"
    if str(expected)!=args.output:raise ValueError("One create-only output per original index")

    spec=importlib.util.spec_from_file_location("fresh_io",root/"fresh_io.py")
    io=importlib.util.module_from_spec(spec);sys.modules["fresh_io"]=io;spec.loader.exec_module(io)
    pub_raw=read(args.publication,262144)
    if desc(pub_raw)["sha256"]!=args.publication_sha256:raise ValueError("Actual source publication bytes")
    pub=parse(pub_raw)
    if (pub.get("schema")!="natural400.remaining-range-window-publication.v3"
        or pub.get("repository")!="TrillionniumFoundation/hepta-private-ci"
        or pub.get("commit")!=args.published_commit or not re.fullmatch("[0-9a-f]{40}",args.published_commit)
        or not re.fullmatch("[0-9a-f]{40}",pub.get("tree",""))
        or pub.get("source_manifest_sha256")!=args.source_manifest_sha256
        or pub.get("all_source_paths_verified") is not True
        or pub.get("source_files")!={k:desc(v) for k,v in originals.items()}):
        raise ValueError("Actual root publication provenance")
    binding_raw=read(args.input_binding,262144)
    if desc(binding_raw)["sha256"]!=args.input_binding_sha256:raise ValueError("Actual root input binding")
    return originals,io,pub_raw,pub,binding_raw

def child(args,originals,io,pub_raw,pub,binding_raw):
    root=Path(args.output)
    root.mkdir(mode=0o700)
    primary=None;result=None;out=None;pure_stats=None
    sys.path.insert(0,args.source)
    try:
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"INPUT_BINDING.original.json",binding_raw)
        out=io.Output(root/"window",960,RAW_CAP)
        out.json("SOURCE_ADMISSION.json",{"source_manifest_sha256":args.source_manifest_sha256,
            "files":{k:desc(v) for k,v in originals.items()},"publication":pub,
            "input_binding_sha256":args.input_binding_sha256,"new_pure_calls_at_source_admission":0,
            "planned_pure_cases":3 if args.selection_index==1 else 0})
        from range_dns_cases import initial_stats,run as run_dns_cases
        pure_stats=initial_stats()
        run_dns_cases(out,args.selection_index,pure_stats)
        from range_cohort_runtime import environment,verify_files,verify_native
        from range_cohort_inputs import admit
        source,row,codec_binding,input_report=admit(binding_raw,args.input_binding_sha256,
                                                   args.selection_index,originals,out)
        from range_prior_failures import admit_seed
        seed,recovery_report=admit_seed(args.selection_index,source,originals,out)
        av,np,env=environment(codec_binding,originals["CODEC_INSTALL_PLAN.json"],out)
        import neural_media_codecs as codec
        from range_cohort_window import run
        result=run(source,row,av=av,np=np,codec=codec,output=out,seed=seed,recovery_report=recovery_report,
                   producer_identity={"source_profile":"natural400.remaining-range-window-source.v3",
                       "source_manifest_sha256":args.source_manifest_sha256,"source_commit":args.published_commit,
                       "publication_sha256":args.publication_sha256,"input_binding_sha256":args.input_binding_sha256})
        if not result["complete"]:raise ValueError("Complete one-window return")
        after=verify_files(env["codec_environment"])
        native_after=verify_native(env["codec_environment"],out,"AFTER")
        out.json("ENVIRONMENT_AFTER.json",{"complete_same_inventory":after,"native_after":native_after,
            "actual_environment":env})
    except BaseException as exc:
        primary=exc
        try:io.write(root/"FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"returned_complete_result":result is not None}))
        except BaseException as other:exc.add_note("Additional failure retention: "+repr(other))
    finally:
        try:
            after={name:desc(read(Path(args.source)/name,1024*1024)) for name in originals}
            same=after=={name:desc(raw) for name,raw in originals.items()}
            io.write(root/"SOURCE_AFTER.json",canonical({"same":same,"files":after}))
            if not same:raise ValueError("Source changed")
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional source after: "+repr(exc))
        if out is not None:
            try:out.finish("PASSED" if primary is None else "FAILED",
                           None if primary is None else {"class":type(primary).__name__,"message":str(primary)})
            except BaseException as exc:
                if primary is None:primary=exc
                else:primary.add_note("Additional output finalization: "+repr(exc))
        try:io.write(root/"CHILD_RESULT.json",canonical({"passed":primary is None,
            "complete_window_returned":result is not None,
            "new_pure_calls":0 if pure_stats is None else pure_stats["top_level_calls_attempted"],
            "pure_classification":pure_stats,
            "error":None if primary is None else {"class":type(primary).__name__,"message":str(primary)},
            "new_encoder_calls":0,"new_model_calls":0}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional child result: "+repr(exc))
    if primary is not None:raise primary
    print(json.dumps({"complete_window":True,"episode_id":result["episode_id"],"fixed_selection_index":args.selection_index,"GETs":len(result["cache"]["GET_attempts"]),
        "partial_source_bytes":result["cache"]["committed_bytes"],"full_media_MD5_verified":False},sort_keys=True))
    return 0

def child_limits(role):
    if role!="window":raise ValueError("No annotations/network role in this revision")
    resource.setrlimit(resource.RLIMIT_CPU,(180,190))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,64*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def validate(root,io,ordinal):
    from range_cohort_validate import validate as readback
    return readback(root,io,ordinal)

def archive(root,io):
    members={}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():raise ValueError("No archive symlink")
        if path.is_file():members[path.relative_to(root).as_posix()]=desc(io.stable(path,64*1024*1024))
    if len(members)>40000 or sum(v["bytes"] for v in members.values())>240*1024*1024:
        raise ValueError("Bounded complete archival payload")
    mf_raw=canonical({"schema":"natural400.single-range-archive.v1","members":members})
    if len(mf_raw)>16*1024*1024:raise ValueError("Bounded complete archive manifest")
    mf=io.write(root/"FILE_MANIFEST.json",mf_raw)
    members["FILE_MANIFEST.json"]=mf
    target=Path(str(root)+".original.zip")
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(members):z.writestr(name,io.stable(io.relative(root,name),64*1024*1024))
    if target.stat().st_size>ZIP_CAP:raise ValueError("Frozen complete ZIP cap")
    with zipfile.ZipFile(target) as z:
        if len(z.infolist())!=len(members) or set(z.namelist())!=set(members):raise ValueError("Exact archive membership")
        for name,pin in members.items():
            if desc(z.read(name))!=pin:raise ValueError("Original ZIP SHA/CRC/EOF")
    h=hashlib.sha256();n=0
    with target.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1048576),b""):h.update(chunk);n+=len(chunk)
    return {"path":str(target),"bytes":n,"sha256":h.hexdigest(),"members":len(members),
            "all_member_SHA_CRC_EOF":True,"private_originals_included":True}

def outer(args,originals,io,pub_raw,pub,binding_raw):
    root=Path(args.output)
    if not root.is_absolute() or root.resolve()!=root:raise ValueError("Canonical owned output")
    if shutil.disk_usage(root.parent).free<1024**3:raise ValueError("One GiB original-preservation space")
    root.mkdir(mode=0o700)
    primary=None;terminal=None;verified=None;arch=None
    try:
        (root/"source").mkdir(mode=0o700)
        for name,raw in originals.items():io.write(root/"source"/name,raw)
        io.write(root/"PUBLICATION.original.json",pub_raw)
        io.write(root/"INPUT_BINDING.original.json",binding_raw)
        command=[sys.executable,"-I","-B",str(root/"source"/"run_cohort_window.py"),"--child","--role",args.role,
                 "--source",str(root/"source"),"--source-manifest-sha256",args.source_manifest_sha256,
                 "--publication",str(root/"PUBLICATION.original.json"),"--publication-sha256",args.publication_sha256,
                 "--published-commit",args.published_commit,"--input-binding",str(root/"INPUT_BINDING.original.json"),
                 "--input-binding-sha256",args.input_binding_sha256,"--selection-index",str(args.selection_index),
                 "--output",str(root/"science")]
        wait_seconds=1080
        normal_seconds=1140
        io.write(root/"REQUEST.json",canonical({"command":command,"role":args.role,"child_wait_seconds":wait_seconds,
            "normal_timeout_seconds":normal_seconds,"source_manifest_sha256":args.source_manifest_sha256,
            "input_binding_sha256":args.input_binding_sha256,"no_operator_replay":True,
            "transport_max_attempts_per_block":4,"transport_max_reconnects":6,
            "transport_socket_seconds":60,"retry_delays_seconds":[2,5,10],"serialized_cohort":True,
            "pure_classification_cases":3 if args.selection_index==1 else 0,
            "fixed_selection_index":args.selection_index,
            "normal_key_expected":"ndu-original-range-window-%02d-29c21622-20261226-v3"%args.selection_index}))
        started=time.monotonic();killed=False
        with (root/"stdout.original").open("xb") as out,(root/"stderr.original").open("xb") as err:
            process=subprocess.Popen(command,cwd=root,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                                     preexec_fn=lambda:child_limits(args.role))
            try:code=process.wait(timeout=wait_seconds)
            except subprocess.TimeoutExpired:
                killed=True;process.kill();code=process.wait()
            out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
        terminal={"command":command,"exit_code":code,"timed_out":killed,
                  "wall_seconds":time.monotonic()-started,"stdout":desc(io.stable(root/"stdout.original",64*1024*1024)),
                  "stderr":desc(io.stable(root/"stderr.original",64*1024*1024)),
                  "normal_operator_complete_durable_exit0_separately_required":True}
        io.write(root/"PROCESS.json",canonical(terminal))
        if killed or code!=0:raise RuntimeError("Original first child did not complete")
        sys.path.insert(0,str(root/"source"))
        verified=validate(root/"science",io,args.selection_index)
        io.write(root/"READBACK.json",canonical(verified))
    except BaseException as exc:
        primary=exc
        try:io.write(root/"OUTER_FAILURE.json",canonical({"class":type(exc).__name__,"message":str(exc),
            "traceback":traceback.format_exc(),"terminal":terminal}))
        except BaseException as other:exc.add_note("Additional outer failure capture: "+repr(other))
    finally:
        try:io.write(root/"OUTER_RESULT.json",canonical({"validation":verified,
             "error":None if primary is None else {"class":type(primary).__name__,"message":str(primary)},
             "archive_and_normal_terminal_still_required":True}))
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional outer-result finalization: "+repr(exc))
        try:
            arch=archive(root,io)
            receipt_raw=canonical(arch)
            if len(receipt_raw)>1024*1024:raise ValueError("Bounded post-archive control")
            io.write(root/"ARCHIVE_RECEIPT.json",receipt_raw)
        except BaseException as exc:
            if primary is None:primary=exc
            else:primary.add_note("Additional archival failure: "+repr(exc))
            try:io.write(root/"FINALIZATION_FAILURE.json",canonical({"error":repr(exc)}))
            except BaseException:pass
    if primary is not None:raise primary
    print(json.dumps({"validation":verified,"archive":arch},sort_keys=True))
    return 0

def main():
    parser=argparse.ArgumentParser()
    for name in ("source","source-manifest-sha256","publication","publication-sha256",
                 "published-commit","input-binding","input-binding-sha256","output"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--child",action="store_true")
    parser.add_argument("--selection-index",type=int,required=True)
    parser.add_argument("--role",choices=("window",),required=True)
    args=parser.parse_args()
    if not 1<=args.selection_index<=15:raise ValueError("Fixed remaining index")
    for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        if os.environ.get(name)!="1":raise ValueError("Explicit single-thread operator environment")
    originals,io,pub_raw,pub,binding_raw=source_admission(args)
    return child(args,originals,io,pub_raw,pub,binding_raw) if args.child else outer(args,originals,io,pub_raw,pub,binding_raw)
if __name__=="__main__":raise SystemExit(main())
