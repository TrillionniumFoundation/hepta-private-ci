#!/usr/bin/env python3
"""Metadata-only recovery: verify immutable inputs and record actual Python files."""
from pathlib import Path
import hashlib, importlib.util, json, os, resource, selectors, signal, stat
import subprocess, sys, time, traceback

ROOT=Path("/home/qian-qi/hepta-p15-interval-sse-d01ae8c518bc-v1")
OUT=ROOT/"runtime-v2"
created=False

def put(path, value):
    data=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())

def pin(path):
    path=Path(path);s=path.stat();h=hashlib.sha256()
    if not stat.S_ISREG(s.st_mode):raise ValueError("nonregular runtime input")
    with path.open("rb") as f:
        opened=os.fstat(f.fileno())
        if (opened.st_dev,opened.st_ino)!=(s.st_dev,s.st_ino):raise ValueError("open identity")
        for chunk in iter(lambda:f.read(1048576),b""):h.update(chunk)
        end=os.fstat(f.fileno())
    if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=(end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns):raise ValueError("changed while reading")
    return dict(path=str(path),resolved=str(path.resolve()),bytes=s.st_size,sha256=h.hexdigest(),device=s.st_dev,inode=s.st_ino,mode=oct(stat.S_IMODE(s.st_mode)))

def package(name, manifest_name, digest, count):
    base=ROOT/name;raw=(base/manifest_name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("manifest identity "+name)
    obj=json.loads(raw);seen=set()
    for row in obj["files"]:
        rel=Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"] or row["path"] in seen:raise ValueError("manifest path")
        seen.add(row["path"]);path=base/rel
        if not stat.S_ISREG(path.lstat().st_mode):raise ValueError("package type")
        actual=pin(path)
        for k in ("bytes","sha256","mode"):
            if actual[k]!=row[k]:raise ValueError("package mismatch "+name+" "+row["path"]+" "+k)
    actual_set={p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
    if actual_set!=seen|{manifest_name} or len(actual_set)!=count:raise ValueError("complete package set")
    return dict(root=str(base),manifest_sha256=digest,files=len(actual_set))

def main():
    global created
    if not __debug__:raise RuntimeError("optimized Python refused")
    if OUT.exists():raise FileExistsError(OUT)
    OUT.mkdir();created=True
    started=time.monotonic();cpu=time.process_time()
    if 31 in os.sched_getaffinity(0):os.sched_setaffinity(0,{31})
    source=package("candidate-v2","PACKAGE_MANIFEST.json","2de518c3f92a27d264ab062c5e5829b875036f96a6f57f812f779a72125e04c1",10)
    inputs=package("input-bundle-v1","INPUT_MANIFEST.json","6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5",47)
    prior=ROOT/"readiness-v1/PYTHON_RUNTIME_BASE_V1.json"
    raw=prior.read_bytes()
    if hashlib.sha256(raw).hexdigest()!="6219e0345a01f40075abff81f5cc75b4c99c022b7cefcda69cb7bd6ec5dcbb6c":raise ValueError("prior runtime manifest")
    paths=set()
    for row in json.loads(raw)["files"]:
        now=pin(row["path"])
        if now!=row:raise ValueError("prior runtime actual identity changed: "+row["path"])
        paths.add(row["path"])
    # Import declarations only. The checker main/execute functions are not called.
    checker=ROOT/"candidate-v2/source-v1/check_interval_sse_v1.py"
    spec=importlib.util.spec_from_file_location("interval_checker_metadata_only",checker)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    for module in list(sys.modules.values()):
        for attr in ("__file__","__cached__"):
            value=getattr(module,attr,None)
            if value:
                p=Path(value)
                if p.is_file() and not p.resolve().is_relative_to(ROOT.resolve()):paths.add(str(p))
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields=line.split(maxsplit=5)
        if len(fields)==6 and fields[5].startswith("/"):
            p=Path(fields[5])
            if p.is_file() and not p.resolve().is_relative_to(ROOT.resolve()):paths.add(str(p))
    paths.add(str(Path(sys.executable).resolve()))
    files=[pin(p) for p in sorted(paths)]
    runtime=dict(schema="p15-interval-python-runtime-v2",files=files,
        scope="fresh actual observed interpreter, standard-library module/bytecode and mapped native files; source/controller pinned separately; not an exhaustive syscall proof",
        actual_compilation_calls=0,new_interval_core_calls=0,new_checker_execute_calls=0,new_model_calls=0,new_solver_calls=0)
    put(OUT/"PYTHON_RUNTIME_PIN_V2.json",runtime)
    result=dict(schema="p15-interval-runtime-recovery-v2",status="SOURCE_AND_RUNTIME_VERIFIED_NO_SCIENCE",source=source,inputs=inputs,
        python_runtime=pin(OUT/"PYTHON_RUNTIME_PIN_V2.json"),observed_runtime_files=len(files),
        metadata_cpu_affinity=sorted(os.sched_getaffinity(0)),metadata_cpu_seconds=time.process_time()-cpu,metadata_wall_seconds=time.monotonic()-started,
        original_runtime_v1_exists=(ROOT/"runtime-v1").exists(),
        recovery_scope="New independent metadata output only. Original pre-reset call reported aborted-before-dispatch; no key is replayed. Three process-list observations refused the inventory source entry bound; postreset readonly job 1a29f1e6904-d253-c302 confirmed no runtime-v1 directory or matching process at its observation.",
        actual_compilation_calls=0,new_interval_core_calls=0,new_checker_execute_calls=0,new_model_calls=0,new_solver_calls=0)
    put(OUT/"RESULT.json",result)
    print(json.dumps({"result":pin(OUT/"RESULT.json"),"runtime":result["python_runtime"],"source_files":10,"input_files":47,"runtime_files":len(files)},sort_keys=True))

if __name__=="__main__":
    try:main()
    except BaseException as exc:
        if created:put(OUT/"ERROR.json",{"type":type(exc).__name__,"error":str(exc),"traceback":traceback.format_exc(),"no_compiler_or_science_called":True})
        raise
