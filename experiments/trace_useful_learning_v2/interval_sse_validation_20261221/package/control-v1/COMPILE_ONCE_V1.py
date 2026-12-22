#!/usr/bin/env python3
"""One separately admitted interval-core compilation; zero numerical execution."""
from pathlib import Path
import hashlib,json,os,re,sys,time,traceback
from runner_common_v1 import *

RUN=ROOT/"build-v1-codegen1"
ELF=RUN/"interval_sse_v1"
RUSTC=Path("/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin/rustc")
COMPILER_MANIFEST=ROOT/"readiness-v1/COMPILER_RUNTIME_BASE_V1.json"
COMPILER_SHA="a65ba77b0f879fd04f4c432605a215f6bb74f192a7fab7a414e6ff9af67958df"
PYTHON_MANIFEST=ROOT/"runtime-v2/PYTHON_RUNTIME_PIN_V2.json"
PYTHON_SHA="66615e6dfc28e6ce74516c37bc923fa6dce278db6219f5e73955f358a1cfb138"
PER_FILE=8*1024*1024
TOTAL=32*1024*1024
run_created_here=False

def runtime_libraries(text,budget):
    paths=set()
    for line in text.splitlines():
        if "not found" in line:raise RuntimeError("unresolved ELF dependency")
        value=line.strip()
        if "=>" in value:value=value.split("=>",1)[1].strip()
        if value.startswith("/"):
            path=value.split(" (",1)[0].strip()
            if not Path(path).is_absolute():raise RuntimeError("dependency path")
            paths.add(path)
    if not paths or not any("ld-linux" in p for p in paths):raise RuntimeError("ELF interpreter not observed")
    return [file_pin(p,budget) for p in sorted(paths)]

def main():
    global run_created_here
    if len(sys.argv)!=2 or not re.fullmatch("[0-9a-f]{64}",sys.argv[1]):raise ValueError("expected frozen control-manifest SHA256")
    control_sha=sys.argv[1]
    if RUN.exists():raise FileExistsError("once-only output already exists: "+str(RUN))
    RUN.mkdir(mode=0o700);run_created_here=True
    budget=None
    result={"schema":"p15-interval-compile-control-v1","status":"FAILED","compiler_calls_attempted":0,
        "new_interval_core_calls":0,"new_checker_execute_calls":0,"new_model_calls":0,"new_solver_calls":0,
        "automatic_retry":False,"control_manifest_sha256":control_sha}
    argv=[str(RUSTC),"--edition=2021","-C","opt-level=3","-C","codegen-units=1",
          str(BUNDLE/"source-v1/interval_sse_v1.rs"),"-o",str(ELF)]
    try:
        budget=Budget(RUN,PER_FILE,TOTAL)
        json_new(RUN/"START.json",{"schema":"p15-interval-compile-start-v1","argv":argv,
            "run":str(RUN),"control_manifest_sha256":control_sha,"initial_resources":budget.measures(),
            "limits":{"cpu_seconds":CPU_SECONDS,"wall_seconds":WALL_SECONDS,"as_bytes":AS,
                "compiler_artifact_bytes":PER_FILE,"scientific_log_bytes":SCIENCE_FILE,"total_output_bytes":TOTAL}})
        result["precheck"]={"control":check_controls(control_sha,budget),"source":check_bundle(budget),
            "input":check_inputs(budget),"compiler_runtime":check_runtime(COMPILER_MANIFEST,COMPILER_SHA,budget),
            "python_runtime":check_runtime(PYTHON_MANIFEST,PYTHON_SHA,budget)}
        (RUN/"temporary").mkdir(mode=0o700)
        result["compiler_calls_attempted"]+=1
        result["compiler_stage"]=budget.run_stage("compile",argv,{"TMPDIR":str(RUN/"temporary")})
        header=ELF.read_bytes()[:64]
        if len(header)!=64 or header[:6]!=b"\x7fELF\x02\x01" or int.from_bytes(header[18:20],"little")!=62:
            raise RuntimeError("expected little-endian x86_64 ELF")
        os.chmod(ELF,0o700)
        result["elf"]=file_pin(ELF,budget)
        if result["elf"]["bytes"]>PER_FILE:raise RuntimeError("ELF output cap")
        # The actual loader is already pinned in the Python runtime closure.
        # --list does not enter the interval executable's main function.
        result["dependency_observation_stage"]=budget.run_stage("loader_metadata",["/lib64/ld-linux-x86-64.so.2","--list",str(ELF)])
        libraries=runtime_libraries((RUN/"loader_metadata.stdout").read_text(),budget)
        runtime={"schema":"p15-interval-actual-elf-runtime-v1","elf":result["elf"],"libraries":libraries,
            "platform":list(os.uname()),"source_manifest_sha256":MANIFEST_SHA,"input_manifest_sha256":INPUT_MANIFEST_SHA,
            "compiler_manifest_sha256":COMPILER_SHA,"python_manifest_sha256":PYTHON_SHA,"control_manifest_sha256":control_sha,
            "scope":"Actual built ELF plus --list-observed native dependencies from the pinned dynamic loader. No ELF main or numerical checker was invoked."}
        json_new(RUN/"ELF_RUNTIME_PIN_V1.json",runtime)
        result["elf_runtime_manifest"]=file_pin(RUN/"ELF_RUNTIME_PIN_V1.json",budget)
        result["postcheck"]={"control":check_controls(control_sha,budget),"source":check_bundle(budget),
            "input":check_inputs(budget),"compiler_runtime":check_runtime(COMPILER_MANIFEST,COMPILER_SHA,budget),
            "python_runtime":check_runtime(PYTHON_MANIFEST,PYTHON_SHA,budget)}
        require_pin(ELF,result["elf"],budget,exact_inode=True)
        for row in libraries:require_pin(row["path"],row,budget,exact_inode=True)
        result["status"]="SUCCEEDED"
    except BaseException as exc:
        result["error"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    return finish(RUN,budget,result,PER_FILE,TOTAL)

if __name__=="__main__":
    try:code=main()
    except BaseException as exc:
        if run_created_here:
            try:json_new(RUN/"LAUNCHER_ERROR.json",{"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
            except BaseException:pass
        raise
    raise SystemExit(code)
