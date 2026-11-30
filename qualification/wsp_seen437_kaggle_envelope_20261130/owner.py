"""Fresh owner for one old-world diagnostic; original group supervisor is unchanged."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path,PurePosixPath
import resource
import shutil
import stat
import sys
import time
import traceback
M=1<<20
TOTAL=64*M
GROUP_SHA="e3cc2d3748d1a993ce7eda3159fddd8f8fa2389845c9999d493620cdeaa62b01"
def digest(raw):return hashlib.sha256(raw).hexdigest()
def rawjson(value):return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def save(path,data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb")as f:f.write(data);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def pin(path,cap):
    s=path.lstat()
    if not stat.S_ISREG(s.st_mode)or s.st_nlink!=1 or not 0<=s.st_size<=cap:raise ValueError("bounded owned regular file")
    h=hashlib.sha256();n=0
    with path.open("rb")as f:
        for b in iter(lambda:f.read(M),b""):h.update(b);n+=len(b)
    a=path.lstat()
    if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)or n!=s.st_size:
        raise ValueError("file changed during read")
    return dict(bytes=n,sha256=h.hexdigest())
def relative(name):
    p=PurePosixPath(name)
    if not p.parts or p.is_absolute()or "\\"in name or any(x in ("",".","..")for x in name.split("/")):raise ValueError("relative capsule member")
    return p
def export(source,destination,cap,work):
    before=pin(source,cap)
    if work["bytes_exported"]+before["bytes"]>TOTAL-2*M:raise ValueError("whole export metadata reserve")
    destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with source.open("rb")as src,destination.open("xb")as out:
        for b in iter(lambda:src.read(M),b""):out.write(b)
        out.flush();os.fsync(out.fileno())
    if pin(destination,cap)!=before or pin(source,cap)!=before:raise ValueError("complete exported byte identity")
    work["bytes_exported"]+=before["bytes"];work["files_exported"]+=1
    return before

def execute(config_path,capsule_root,work_root,output_root):
    started=time.monotonic();root=Path(capsule_root).resolve();work=Path(work_root);output=Path(output_root)
    cfg=json.loads(Path(config_path).read_bytes())
    if set(cfg)!={"schema","mode","request_id","execution_profile","scientific_protocol","capsule_files"}:
        raise ValueError("exact owner configuration")
    if cfg["schema"]!="hepta-seen437-private-provider-request-v1"or cfg["mode"]not in ("SEEN437_ORIGINAL","MANUFACTURED_CONTROL"):
        raise ValueError("explicit independent study")
    actual=cfg["mode"]=="SEEN437_ORIGINAL"
    if pin(root/"envelope/EXECUTION_PROFILE.json",M)!=cfg["execution_profile"]:raise ValueError("execution profile pin")
    profile=json.loads((root/"envelope/EXECUTION_PROFILE.json").read_bytes())
    if profile["status"]!=("FROZEN_FOR_ONE_SEEN437_KAGGLE_PREFLIGHT"if actual else "MANUFACTURED_CONTROL"):
        raise ValueError("DRAFT cannot start actual")
    if pin(root/"envelope/owned_group.py",M)["sha256"]!=GROUP_SHA:raise ValueError("original group identity")
    if pin(root/"science/SEEN_PROTOCOL.json",M)!=cfg["scientific_protocol"]or cfg["scientific_protocol"]!=profile["scientific_protocol"]:
        raise ValueError("whole independent scientific protocol")
    expected={**{"envelope/"+n:p for n,p in profile["source_files"].items() if n in ("owner.py","entry.py","numeric.py","mxcsr_reader.c","owned_group.py")},
        "envelope/EXECUTION_PROFILE.json":cfg["execution_profile"],"science/SEEN_PROTOCOL.json":cfg["scientific_protocol"],
        **{"science/"+n:p for n,p in profile["scientific_source_files"].items()},
        **{"input/"+n+".zip":p for n,p in profile["original_archives"].items()}}
    if cfg["capsule_files"]!=expected:raise ValueError("complete capsule closure")
    for name,p in expected.items():
        relative(name)
        if pin(root/name,2*M)!=p:raise ValueError("capsule file changed")
    hard=resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard not in (-1,resource.RLIM_INFINITY)and hard<485:raise ValueError("original group480/485 inheritance")
    os.umask(0o077)
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(128*M,128*M))
    work.mkdir(mode=0o700,exist_ok=False)
    if shutil.disk_usage(work).free<256*M:raise ValueError("independent private workspace reservation")
    spec=importlib.util.spec_from_file_location("seen_owned_group",root/"envelope/owned_group.py")
    group=importlib.util.module_from_spec(spec);spec.loader.exec_module(group)
    science=work/"science";science.mkdir(mode=0o700);owner=work/"owner";counts=dict(bytes_exported=0,files_exported=0)
    result=dict(schema="hepta-seen437-kaggle-owner-v1",request_id=cfg["request_id"],mode=cfg["mode"],
        diagnostic_complete=False,old_cache_parity=None,process=None,delivery_error=None,
        provider_authentication=False,export_work=counts,retention={})
    save(output/"owner/OWNER_REQUEST.json",rawjson(cfg))
    try:
        launch,process=group.supervise([os.path.abspath(sys.executable),"-B",str(root/"envelope/entry.py"),
            str(Path(config_path).resolve()),str(root),str(science)],owner,
            dict(request_sha256=digest(rawjson(cfg)),scientific_protocol=cfg["scientific_protocol"],provider="kaggle"),
            run_wall=135,cleanup_wall=10)
        result["process"]=process
        closed=process["child_reaped"]and process["cleanup_certain"]and process["process_group_terminated"]
        for name in ("OWNED_LAUNCH.json","OWNED_PROCESS.json","PROCESS_RESULT.json"):
            p=owner/name
            if p.exists():export(p,output/"owner"/name,M,counts)
        if not closed:result["delivery_error"]="UNKNOWN_WRITER; science tree and inherited logs not read"
        else:
            logs=[owner/"STDOUT.log",owner/"STDERR.log"]
            if sum(p.stat().st_size for p in logs)>2*M:raise ValueError("complete two scientific logs2MiB")
            for p in logs:export(p,output/"logs"/p.name,2*M,counts)
            paths=[]
            for p in sorted(science.rglob("*")):
                if p.is_symlink():raise ValueError("unexpected science symlink")
                if p.is_dir():continue
                relative(p.relative_to(science).as_posix());paths.append(p)
            if len(paths)>128 or sum(p.lstat().st_size for p in paths)>60*M:raise ValueError("bounded closed scientific prefix")
            for p in paths:
                name=p.relative_to(science).as_posix()
                result["retention"][name]=export(p,output/"science"/name,32*M,counts)
            er=science/"ENTRY_RESULT.json"
            if er.exists():
                r=json.loads(er.read_bytes());result["entry_result"]=pin(er,M)
                result["diagnostic_complete"]=bool(process["terminal"]=="SUCCEEDED"and r.get("status")=="COMPLETE"
                    and r.get("diagnostic_complete")is True and r.get("numeric_recheck_complete")is True)
                result["old_cache_parity"]=r.get("old_cache_parity")
    except BaseException:result["delivery_error"]=traceback.format_exc()[-8192:]
    u=resource.getrusage(resource.RUSAGE_SELF);process=result["process"]or{}
    result["owner_self_cpu_cumulative_seconds"]=u.ru_utime+u.ru_stime
    result["whole_cpu_seconds"]=u.ru_utime+u.ru_stime+process["scientific_cpu_seconds"]if process.get("scientific_cost_complete")else None
    result["wall_before_receipt_seconds"]=time.monotonic()-started
    result["owner_complete"]=bool(result["diagnostic_complete"]and result["delivery_error"]is None
        and result["whole_cpu_seconds"]is not None and result["whole_cpu_seconds"]<=120 and result["wall_before_receipt_seconds"]<=150)
    result["owner_qualified"]=actual and result["owner_complete"]
    result["scope"]="Independent NumPy2.1.3 diagnostic completion; old parity is reported separately"
    result["unmeasured_tail"]="Owner receipt and exit tail are counted by bootstrap wait4"
    save(output/"owner/OWNER_RESULT.json",rawjson(result))
    return result
if __name__=="__main__":
    r=execute(*sys.argv[1:5]);raise SystemExit(0 if r["owner_complete"]else 1)
