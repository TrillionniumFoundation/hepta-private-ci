#!/usr/bin/env python3
"""Metadata and syntax only; never import the online kernel or qualification driver."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parent.parent
DEST=ROOT/"runtime"
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(rel,value):
    data=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (DEST/rel).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    return hashlib.sha256(data).hexdigest()
def main():
    if len(sys.argv)!=2 or sys.argv[1]!="--metadata-only":
        raise SystemExit("requires explicit --metadata-only")
    DEST.mkdir(exist_ok=False)
    wall0,cpu0=time.monotonic(),time.process_time()
    result={"status":"failed","kernel_imported":False,"driver_imported":False,
            "solver_calls":0,"model_calls":0}
    code=1
    try:
        resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
        manifest=json.loads((ROOT/"PREPARATION_FILES.json").read_bytes())
        for row in manifest["files"]:
            p=ROOT/row["path"]
            if p.is_symlink() or p.stat().st_nlink!=1 or p.stat().st_size!=row["bytes"] or digest(p)!=row["sha256"]:
                raise ValueError("preparation pin mismatch: "+row["path"])
        syntax=[]
        for rel in ("source-v2/run_once_identical_v2.py","source-v2/qualify_identical_v2.py",
                    "source-v2/probe_runtime_v2.py","source-v2/online_schur_v1.py",
                    "source-v2/identical_feature_batch_v2.py","reference/qualify_online_v1.py"):
            p=ROOT/rel;tree=ast.parse(p.read_bytes(),filename=str(p))
            compile(tree,str(p),"exec")
            syntax.append({"path":rel,"sha256":digest(p),"parsed_and_compiled_only":True})
        path=ROOT/"source-v2/run_once_identical_v2.py"
        scope={"__name__":"metadata_identical_launcher_v2","__file__":str(path)}
        exec(compile(path.read_bytes(),str(path),"exec"),scope)
        warm=scope["warm_runtime"]()
        forbidden=("online_schur_v1","frozen_identical_feature_v2",
                   "frozen_online_helper_v1","frozen_identical_qualification_v2")
        if any(name in sys.modules for name in forbidden):
            raise ValueError("metadata imported a mathematical module")
        limits=scope["cgroup_limits"]()
        identity=scope["runtime_identity"]()
        if identity["python_flags"]!=scope["EXPECTED_PYTHON_FLAGS"] or identity["ld_so_preload_exists"]:
            raise ValueError("unexpected isolation/preload contract")
        affinity=sorted(os.sched_getaffinity(0))
        chosen=affinity[0]
        pinned={"identity":identity,"selected_cpu":chosen,"probe":warm,
                "expected_outer_limits":{"cpu_quota_percent":100,"memory_max_bytes":536870912},
                "kernel_or_driver_imported":False,"qualification_executed":False}
        validation=scope["verify_runtime"](pinned)
        for row in manifest["files"]:
            if digest(ROOT/row["path"])!=row["sha256"]:
                raise ValueError("preparation changed after metadata")
        pinned_sha=write("RUNTIME_PINNED_V2.json",pinned)
        syntax_sha=write("SYNTAX_ONLY.json",syntax)
        result.update(status="passed",runtime_pinned_sha256=pinned_sha,
            syntax_sha256=syntax_sha,preparation_files=len(manifest["files"]),
            unique_external_files=validation["unique_external_files_checked"],
            outer_limits=limits,affinity=affinity,selected_cpu=chosen,
            proc_meminfo=Path("/proc/meminfo").read_text(),
            disk_free_bytes=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize,
            load_average=list(os.getloadavg()))
        code=0
    except BaseException as e:
        result.update(error=type(e).__name__+": "+str(e))
    result.update(cpu_seconds=time.process_time()-cpu0,wall_seconds=time.monotonic()-wall0)
    write("METADATA_RESULT.json",result)
    print(json.dumps({k:v for k,v in result.items() if k not in
        ("proc_meminfo","affinity")},sort_keys=True))
    return code
if __name__=="__main__":
    raise SystemExit(main())
