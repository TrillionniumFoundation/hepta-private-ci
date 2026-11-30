"""Kaggle-only envelope around four unchanged, already frozen scientific files."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import time
import traceback

M = 1 << 20
TOTAL = 512 * M
GROUP_SHA = "e3cc2d3748d1a993ce7eda3159fddd8f8fa2389845c9999d493620cdeaa62b01"
CODES = ((261650,"ad6e1f08f28c4b11feaa8919842eaaa79110cefbf8e4493cb3825d8f5e9017fa"),
         (261650,"d96c35c0121079b0866290d804c0b810b74fcc2cf0732b153858fdc962130071"),
         (261694,"83ae87a8e3f02bb3b45ad8c4e7229c116accce6a847bd731f608fd332540726a"),
         (261694,"4b65b49f9970f9208ee394a1f9214b84dd922d92282fb7fc74b6c08fd68993fb"))
NAMES = tuple(f"GROUP_{i:02}.frames" for i in range(29)) + ("CURRENT_WORLD.bin","MANIFEST.json","LEDGER.jsonl")

def digest(data): return hashlib.sha256(data).hexdigest()
def canonical(value): return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def save(path,data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as f: f.write(data);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def pin(path,cap):
    s=path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_size>cap: raise ValueError("bounded owned regular file")
    h=hashlib.sha256();size=0
    with path.open("rb") as f:
        for block in iter(lambda:f.read(M),b""):h.update(block);size+=len(block)
    a=path.lstat()
    if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) or size!=s.st_size:
        raise ValueError("owned file changed")
    return dict(bytes=size,sha256=h.hexdigest())
def file_cap(name):
    if name.startswith("GROUP_"):return 64*M
    if name=="CURRENT_WORLD.bin":return 32*M
    return 4*M
def export(source,destination,cap,work):
    before=pin(source,cap)
    if work["bytes_exported"]+before["bytes"]>TOTAL-2*M:raise ValueError("retention total including metadata reserve")
    destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with source.open("rb") as src,destination.open("xb") as out:
        for block in iter(lambda:src.read(M),b""):out.write(block)
        out.flush();os.fsync(out.fileno())
    if pin(destination,cap)!=before or pin(source,cap)!=before:raise ValueError("complete exported byte identity")
    work["bytes_exported"]+=before["bytes"];work["files_exported"]+=1
    return before

def execute(config,code_path,group_path,work_root,output_root):
    started=time.monotonic();work_root=Path(work_root);output_root=Path(output_root)
    code_path=Path(code_path);group_path=Path(group_path)
    actual=config["mode"]=="FROZEN_ORIGINAL"
    if not actual and config["mode"]!="MANUFACTURED_CONTROL":raise ValueError("explicit execution scope")
    ordinal=config["ordinal"]
    if type(ordinal)is not int or not 0<=ordinal<4:raise ValueError("four fixed ordinals")
    code_pin=pin(code_path,2*M)
    if actual and (code_pin["bytes"],code_pin["sha256"])!=CODES[ordinal]:raise ValueError("unchanged original whole code")
    if code_pin!=config["original_code"] or pin(group_path,M)["sha256"]!=GROUP_SHA:
        raise ValueError("source closure before scientific child")
    if config["scientific_protocol_sha256"]!="16f2304d4a8817743dd93bbd223c11bcbda3f221edc6d2ac7f8a836bfd7bf6e9":
        raise ValueError("original scientific protocol")
    if resource.getrlimit(resource.RLIMIT_CPU)[1] not in (-1,resource.RLIM_INFINITY) and resource.getrlimit(resource.RLIMIT_CPU)[1]<485:
        raise ValueError("inherited CPU hard ceiling before original child480/485")
    os.umask(0o077);work_root.mkdir(mode=0o700,exist_ok=False)
    if shutil.disk_usage(work_root).free<1280*M:raise ValueError("independent workspace plus full export reservation")
    for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[k]="1"
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30));resource.setrlimit(resource.RLIMIT_FSIZE,(128*M,128*M))
    source=importlib.util.spec_from_file_location("kaggle_owned_group",group_path)
    group=importlib.util.module_from_spec(source);source.loader.exec_module(group)
    original_cwd=Path.cwd();science=work_root/"science";science.mkdir(mode=0o700)
    owner=work_root/"owner";counts=dict(bytes_exported=0,files_exported=0)
    result=dict(schema="hepta-upper-kaggle-owner-v1",mode=config["mode"],request_id=config["request_id"],
        ordinal=ordinal,original_code=code_pin,scientific_protocol_sha256=config["scientific_protocol_sha256"],
        original_resource_admission_is_historical=True,provider_authentication=False,
        numerical_or_statistical_replay_performed=False,scientific_complete=False,
        process=None,retention={},delivery_error=None,export_work=counts)
    save(output_root/"owner"/"OWNER_REQUEST.json",canonical(config))
    try:
        os.chdir(science)
        launch,process=group.supervise([os.path.abspath(sys.executable),"-B",str(code_path.resolve())],owner,
            dict(request_sha256=digest(canonical(config)),original_code=code_pin,provider="kaggle"),
            run_wall=540 if actual else config.get("control_wall",2),cleanup_wall=20 if actual else 2)
        result["process"]=process
        # An unknown writer forbids reading the scientific tree and inherited logs.
        closed=process["child_reaped"] and process["cleanup_certain"] and process["process_group_terminated"]
        for name in ("OWNED_LAUNCH.json","OWNED_PROCESS.json","PROCESS_RESULT.json"):
            path=owner/name
            if path.exists():export(path,output_root/"owner"/name,M,counts)
        if closed:
            logs=[owner/"STDOUT.log",owner/"STDERR.log"]
            if sum(p.stat().st_size for p in logs)>8*M:raise ValueError("complete combined scientific logs exceed8MiB")
            for path in logs:export(path,output_root/"logs"/path.name,8*M,counts)
            retained=science/"retained"
            if retained.exists():
                if retained.is_symlink() or not retained.is_dir():raise ValueError("owned retained directory")
                names={p.name for p in retained.iterdir()}
                if not names<=set(NAMES)|{"MANIFEST.pending"}:raise ValueError("unexpected retained member")
                if sum((retained/n).stat().st_size for n in names if n.startswith("GROUP_"))>448*M:raise ValueError("original group total")
                for name in sorted(names):
                    result["retention"][name]=export(retained/name,output_root/"retained"/name,file_cap(name),counts)
                if set(NAMES)<=names:
                    manifest=json.loads((retained/"MANIFEST.json").read_bytes())
                    result["scientific_complete"]=(process["terminal"]=="SUCCEEDED" and names==set(NAMES)
                        and manifest.get("complete")is True and len(manifest.get("worlds",[]))==512
                        and manifest.get("cloud_setup",{}).get("stage")=="ALL512_SCIENTIFIC_CALLS_COMPLETED")
        else:result["delivery_error"]="UNKNOWN_WRITER; scientific tree and logs were not read"
    except BaseException:
        result["delivery_error"]=traceback.format_exc()[-8192:]
    finally:os.chdir(original_cwd)
    u=resource.getrusage(resource.RUSAGE_SELF);process=result["process"] or {}
    result["owner_self_cpu_cumulative_seconds"]=u.ru_utime+u.ru_stime
    result["owner_wall_before_receipt_seconds"]=time.monotonic()-started
    result["whole_cpu_seconds"]=(u.ru_utime+u.ru_stime+process["scientific_cpu_seconds"]
        if process.get("scientific_cost_complete")else None)
    result["owner_qualified"]=(actual and result["scientific_complete"] and result["delivery_error"]is None
        and result["whole_cpu_seconds"]is not None and result["whole_cpu_seconds"]<=480
        and result["owner_wall_before_receipt_seconds"]<=585)
    result["cost_scope"]="Fresh owner cumulative self plus complete waited descendants; receipt tail belongs to bootstrap wait4"
    save(output_root/"owner"/"OWNER_RESULT.json",canonical(result))
    return result

if __name__=="__main__":
    config=json.loads(Path(sys.argv[1]).read_bytes())
    execute(config,*sys.argv[2:6])
