#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os,re,sys,traceback,types
COMMON_SHA="35c0d8f63e391a4d74f52ee3db38e1f4f8d7483d711fc6d722fd2aee5e9c0fc9"
common_path=Path(__file__).with_name("runner_common_v1.py")
common_raw=common_path.read_bytes()
if hashlib.sha256(common_raw).hexdigest()!=COMMON_SHA:
    raise RuntimeError("frozen runner helper identity")
C=types.ModuleType("p15_f64_runner_common")
exec(compile(common_raw,str(common_path),"exec"),C.__dict__)
RUN=C.ROOT/"build-v1-codegen1"
RUSTC="/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc"
COMPILER_PIN=C.ROOT/"preparation/COMPILER_RUNTIME_PIN_V1.json"
COMPILER_PIN_SHA="d5d9296618f3913cad0343ba579bd85dff291a8aaac5045ccca876823b4ece50"
PYTHON_PIN=C.ROOT/"preparation/PYTHON_RUNTIME_PIN_V1.json"
PYTHON_PIN_SHA="bd6967d5a6a28310f2831841d34246c53f2b7e9fbda489f7c5876cdc876d6222"
CORE_SHA="add54da65925553c0b191f2d3d848f45d6c0028b47b717ca8a2bab96dc3f53d9"
PER_FILE=8*1024*1024
TOTAL=32*1024*1024

def main():
    created_here=False;budget=None
    result={"schema":"hepta.p15.f64-qr.compile-once.v1","status":"FAILED",
      "compiler_calls_attempted":0,"compiler_successes":0,"solver_calls":0,
      "model_calls":0,"automatic_retry":False,"source_and_runtime_postcheck":False}
    try:
        RUN.mkdir(exist_ok=False);created_here=True
        budget=C.Budget(RUN,PER_FILE,TOTAL)
        result["source_before"]=C.check_bundle(budget)
        result["runtime_before"]=C.check_runtime(COMPILER_PIN,COMPILER_PIN_SHA,budget)
        result["python_runtime_before"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
        core=C.BUNDLE/"source-v1/f64_shared_qr_v1.rs"
        if C.file_pin(core,budget)["sha256"]!=CORE_SHA:raise RuntimeError("core source identity")
        temp=RUN/"tmp";temp.mkdir()
        elf=RUN/"f64_shared_qr_v1"
        argv=[RUSTC,"--edition=2021","-C","opt-level=3","-C","codegen-units=1",str(core),"-o",str(elf)]
        C.json_new(RUN/"START.json",{"argv":argv,"source_manifest_sha256":C.MANIFEST_SHA,
          "core_sha256":CORE_SHA,"compiler_runtime_pin_sha256":COMPILER_PIN_SHA,
          "resources":{"cpu_count":1,"affinity":[0],"nice":19,"address_space_bytes":C.AS,
          "CPU_seconds":60,"wall_seconds":90,"retained_output_bytes":TOTAL,
          "compiler_artifact_file_bytes":PER_FILE,"stdout_stderr_file_bytes":C.SCIENCE_FILE},
          "no_target_native_or_fast_math":True,"source_only_std":True})
        result["compiler_calls_attempted"]=1
        budget.run_stage("compiler",argv,{"TMPDIR":str(temp)})
        result["compiler_successes"]=1
        with elf.open("rb") as stream:
            if stream.read(4)!=b"\x7fELF":raise RuntimeError("compiler output is not ELF")
        elf_pin=C.file_pin(elf,budget)
        if not 0<elf_pin["bytes"]<=PER_FILE:raise RuntimeError("ELF output extent")
        result["elf"]=elf_pin
        budget.run_stage("elf-loader-metadata",["/usr/bin/ldd",str(elf)])
        text=(RUN/"elf-loader-metadata.stdout").read_text()
        paths={str(elf)}
        for line in text.splitlines():
            found=re.search(r"=> (/[^ ]+)",line) or re.match(r"\s*(/[^ ]+)\s+\(",line)
            if found:paths.add(found.group(1))
        if len(paths)<2 or "not found" in text:raise RuntimeError("ELF dependency metadata")
        runtime={"schema":"hepta.p15.f64-qr.actual-elf-runtime.v1",
          "elf":elf_pin,"source_sha256":CORE_SHA,
          "files":[C.file_pin(Path(p),budget) for p in sorted(paths)],
          "scope":"actual new ELF and resolved ldd dependencies; ELF main was not invoked"}
        C.json_new(RUN/"ELF_RUNTIME_PIN_V1.json",runtime)
        result["elf_runtime_manifest"]=C.file_pin(RUN/"ELF_RUNTIME_PIN_V1.json",budget)
        result["source_after"]=C.check_bundle(budget)
        result["runtime_after"]=C.check_runtime(COMPILER_PIN,COMPILER_PIN_SHA,budget)
        result["python_runtime_after"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
        C.require_pin(elf,elf_pin,budget,exact_inode=True)
        result["source_and_runtime_postcheck"]=True
        budget.check()
        result["status"]="SUCCEEDED"
    except BaseException as exc:
        if not created_here:
            print("create-only compile refused; old run unchanged: "+str(exc),file=sys.stderr)
            return 2
        result["failure"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        if budget is not None:
            try:
                result["source_after"]=C.check_bundle(budget)
                result["runtime_after"]=C.check_runtime(COMPILER_PIN,COMPILER_PIN_SHA,budget)
                result["python_runtime_after"]=C.check_runtime(PYTHON_PIN,PYTHON_PIN_SHA,budget)
                result["source_and_runtime_postcheck"]=True
            except BaseException as post:
                result["postcheck_error"]=type(post).__name__+": "+str(post)
    return C.finish(RUN,budget,result,PER_FILE,TOTAL)

if __name__=="__main__":raise SystemExit(main())
