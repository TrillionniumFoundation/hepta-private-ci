"""Single fixed compile + real N2 integration. No retry/test or production authority."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from integration_io import save,write,record,read_bound,source_manifest,inventory,sha

PYTHON="/usr/bin/python3.14"
CARGO="/home/qian-qi/.cargo/bin/cargo"
RUSTC="/home/qian-qi/.cargo/bin/rustc"
SOURCE_COMMIT="7fe55e7b930a38ed7f6db42b777b478fa428fa31"
NATIVE_COMMIT="b066437990dae3b4950ac2711bcf3f7ac8f54d08"
THREADS=("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")

def actual_limits():
    available=sorted(os.sched_getaffinity(0))
    if not available:raise ValueError("No CPU available")
    os.sched_setaffinity(0,{available[0]})
    rows={"RLIMIT_CPU":(200,210),"RLIMIT_AS":(1610612736,1610612736),
          "RLIMIT_FSIZE":(1288490188,1288490188),"RLIMIT_CORE":(0,0)}
    for name,value in rows.items():resource.setrlimit(getattr(resource,name),value)
    actual={name:list(resource.getrlimit(getattr(resource,name))) for name in rows}
    if actual!={k:list(v) for k,v in rows.items()}:raise ValueError("Outer limit mismatch")
    return {"limits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.getpriority(os.PRIO_PROCESS,0)}

def copy_manifest(source,dest,rows):
    dest.mkdir()
    for name in sorted(set(rows)|{"SOURCE_MANIFEST.json"}):
        raw=(source/name).read_bytes()
        write(dest/name,raw)

def run_process(output,name,argv,cwd,timeout,env):
    save(output/(name+"_REQUEST.json"),{"argv":argv,"cwd":str(cwd),"timeout_seconds":timeout,
        "environment":{k:env.get(k) for k in (*THREADS,"PYTHONDONTWRITEBYTECODE",
            "CARGO_TARGET_DIR","CARGO_NET_OFFLINE","RUSTC","RUSTFLAGS")},
        "automatic_retry":False})
    started=time.monotonic();p=None;timed=False;failure=None
    stdout=output/(name+".stdout");stderr=output/(name+".stderr")
    try:
        with stdout.open("xb",buffering=0) as out,stderr.open("xb",buffering=0) as err:
            p=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                stdout=out,stderr=err,start_new_session=True,close_fds=True)
            save(output/(name+"_START.json"),{"pid":p.pid,"argv":argv})
            try:p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed=True;os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
            finally:os.fsync(out.fileno());os.fsync(err.fileno())
    except BaseException as e:
        failure={"type":type(e).__name__,"message":str(e)}
        if p is not None and p.poll() is None:
            try:os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=5)
            except BaseException:pass
    row={"argv":argv,"pid":None if p is None else p.pid,
         "actual_exit_code":None if p is None else p.returncode,
         "timed_out":timed,"error":failure,"wall_seconds":time.monotonic()-started,
         "stdout":record(stdout.resolve(),cap=8<<20) if stdout.exists() else None,
         "stderr":record(stderr.resolve(),cap=8<<20) if stderr.exists() else None}
    save(output/(name+"_RETURN.json"),row)
    if failure or timed or row["actual_exit_code"]!=0:
        raise RuntimeError(name+" did not return actual exit zero")
    return row

def validate_executor(expected):
    raw=(HERE/"EXECUTOR_MANIFEST.json").read_bytes()
    if sha(raw)!=expected:raise ValueError("Executor manifest differs")
    rows=json.loads(raw)["files"]
    actual={p.name for p in HERE.iterdir() if p.is_file()}
    if actual!=set(rows)|{"EXECUTOR_MANIFEST.json"}:raise ValueError("Complete executor membership")
    for name,r in rows.items():
        if Path(name).name!=name or record((HERE/name).resolve(),cap=1<<20)!=r:
            raise ValueError("Executor original differs: "+name)
    return rows

def package(output):
    manifest={"files":inventory(output),"archive_scope":"All output originals except this self manifest; build target remains an explicit separate compiler cache"}
    save(output/"FILE_MANIFEST.json",manifest)
    files=inventory(output)
    if sum(x["bytes"] for x in files.values())>1200<<20:raise ValueError("Archive input cap")
    path=output.with_name(output.name+".original.zip")
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for name in files:z.write(output/name,name)
    rec=record(path.resolve(),cap=1<<30)
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())!=len(files) or len(set(z.namelist()))!=len(files):
            raise ValueError("Archive membership mismatch")
        for name,r in files.items():
            h=hashlib.sha256();count=0
            with z.open(name) as stream:
                while b:=stream.read(1<<20):h.update(b);count+=len(b)
            if {"bytes":count,"sha256":h.hexdigest()}!=r:raise ValueError("Archive member mismatch")
    return {"path":str(path),"members":len(files),**rec,"all_member_sha_and_CRC_readback":True}

def main():
    ap=argparse.ArgumentParser()
    for flag in ("source","output","commit","source-manifest","executor-manifest","publication"):
        ap.add_argument("--"+flag,required=True)
    args=ap.parse_args()
    root=Path(args.source).resolve(strict=True)
    output=Path(args.output)
    if (not output.is_absolute() or output.name!="first_qualification_q1"
            or output.parent.resolve()!=root.parent or root.name!="source"):
        raise ValueError("One fixed independent first output directory")
    if re.fullmatch("[0-9a-f]{40}",args.commit) is None:raise ValueError("Actual published candidate commit")
    output.mkdir(exist_ok=False)
    error=None;final_errors=[];status=1;archive=None;returns={}
    start=time.monotonic();source_rows=None;exec_rows=None
    try:
        source_rows=source_manifest(root,args.source_manifest)
        exec_rows=validate_executor(args.executor_manifest)
        plan=json.loads((HERE/"PLAN.json").read_bytes())
        if (plan["source_manifest_sha256"]!=args.source_manifest or
                plan["source_commit_base"]!=SOURCE_COMMIT or plan["test_commands"]!=0):
            raise ValueError("Plan identity mismatch")
        rawpub=Path(args.publication).read_bytes();pub=json.loads(rawpub)
        if (pub.get("schema")!="ndu.native-c0.real-tree.publication.v1"
            or pub.get("commit")!=args.commit
            or pub.get("source_manifest_sha256")!=args.source_manifest
            or pub.get("executor_manifest_sha256")!=args.executor_manifest
            or pub.get("authorize_once")!="first_qualification_q1"
            or pub.get("source_full_readback_passed") is not True
            or pub.get("paired372_train_only_original_success_verified") is not True):
            raise ValueError("Root source/input publication and once authorization required")
        write(output/"PUBLICATION.original.json",rawpub)
        write(output/"PLAN.original.json",(HERE/"PLAN.json").read_bytes())
        copy_manifest(root,output/"source",source_rows)
        (output/"execution_source").mkdir()
        for name in set(exec_rows)|{"EXECUTOR_MANIFEST.json"}:
            write(output/"execution_source"/name,(HERE/name).read_bytes())
        limits=actual_limits()
        if limits["nice"]!=15 or any(os.environ.get(k)!="1" for k in THREADS):
            raise ValueError("Normal fixed nice15/thread1 required")
        if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:
            raise ValueError("Outer requires -I -S -B")
        runtime_id=os.environ.get("HEPTA_RUNTIME_JOB_ID")
        if not runtime_id:raise ValueError("Normal durable runtime job required")
        save(output/"OUTER_ADMISSION.json",{"runtime_job_id":runtime_id,
            "source_manifest_sha256":args.source_manifest,"executor_manifest_sha256":args.executor_manifest,
            "commit":args.commit,"argv":sys.argv,"limits":limits,"free_disk":shutil.disk_usage(output).free,
            "normal_host":"rog","old25_and10_test_runs":0})
        if shutil.disk_usage(output).free<3<<30:raise ValueError("At least 3 GiB output/build headroom")
        lock=json.loads((root/"bindings/ENVIRONMENT_LOCK.json").read_bytes())
        python=lock["python"]
        if record(Path(PYTHON),cap=64<<20)!={k:python[k] for k in ("bytes","sha256")}:
            raise ValueError("Frozen interpreter differs")
        tool=json.loads((root/"bindings/TOOLCHAIN.original.json").read_bytes())["metadata"]
        for item in tool["files"]:
            if item["exists"]:
                resolved=Path(item["requested"]).resolve(strict=True)
                if str(resolved)!=item["resolved"] or record(resolved,cap=64<<20)!={k:item[k] for k in ("bytes","sha256")}:
                    raise ValueError("Frozen rustup invocation differs")
        env=dict(os.environ);env.update({k:"1" for k in THREADS})
        env.update(PYTHONDONTWRITEBYTECODE="1",CARGO_NET_OFFLINE="true",RUSTC=RUSTC,RUSTFLAGS="")
        for index,prior in enumerate(tool["versions"]):
            key="TOOLCHAIN_%d"%index
            returns[key]=run_process(output,key,prior["args"],output,5,env)
            if ((output/(key+".stdout")).read_bytes().hex()!=prior["stdout_hex"] or
                (output/(key+".stderr")).read_bytes().hex()!=prior["stderr_hex"]):
                raise ValueError("Frozen compiler version differs")
        build=output/"build_source";shutil.copytree(root/"build_seed",build)
        target=output.parent/(output.name+".build_target")
        target.mkdir(exist_ok=False);env["CARGO_TARGET_DIR"]=str(target)
        cargo=[CARGO,"build","--offline","--locked","--release","--bin","ndu-finite-law-numeric"]
        returns["COMPILE"]=run_process(output,"COMPILE",cargo,build,60,env)
        built=target/"release/ndu-finite-law-numeric"
        built_record=record(built.resolve(),cap=16<<20)
        binary=output/"ndu-finite-law-numeric"
        write(binary,built.read_bytes());binary.chmod(0o700)
        if record(binary.resolve(),cap=16<<20)!=built_record:raise ValueError("Built binary copy differs")
        binding={"profile":"ndu.native-c0.numeric.v1","base_native_commit":NATIVE_COMMIT,
            "binary_path":str(binary),"binary_sha256":built_record["sha256"],
            "build_source_manifest_sha256":args.source_manifest}
        save(output/"BUILD_BINDING.json",binding)
        save(output/"BUILD_RETURN_BEFORE_SCIENCE.json",{"binary":built_record,
            "build_seed_manifest":inventory(root/"build_seed"),
            "compiler_cache_path":str(target),"cache_in_archive":False,
            "test_runs":0,"full_workspace_CI_claimed":False})
        child=[PYTHON,"-I","-B",str(output/"source/validation/run_integration.py"),
            "--source-manifest",args.source_manifest,"--build-binding",str(output/"BUILD_BINDING.json"),
            "--output",str(output/"science")]
        returns["SCIENCE"]=run_process(output,"SCIENCE",child,output,128,env)
        process=json.loads((output/"science/PROCESS.json").read_bytes())
        result=json.loads((output/"science/RESULT.json").read_bytes())
        save(output/"CHILD_PRODUCTS_RETURN_BEFORE_ASSERT.json",{"process":process,"result":result})
        if process["status"]!="PASSED" or process["error"] is not None or process["finalization_errors"] or result["passed"] is not True:
            raise ValueError("Complete science success required")
        sm=json.loads((output/"science/FILE_MANIFEST.json").read_bytes())
        if sm["finalization_errors"]:raise ValueError("Science manifest errors")
        for name,r in sm["files"].items():
            if record((output/"science"/name).resolve(),cap=1<<30)!=r:raise ValueError("Science saved member differs")
        from_source=source_manifest(output/"source",args.source_manifest)
        if from_source!=source_rows:raise ValueError("Executed snapshot changed")
        status=0
    except BaseException as e:
        status=1;error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
        try:save(output/"OUTER_FAILURE.json",error)
        except BaseException as x:final_errors.append({"stage":"failure_save","error":repr(x)})
    finally:
        try:
            rows=source_manifest(root,args.source_manifest)
            if source_rows is not None and rows!=source_rows:raise ValueError("Source changed")
            save(output/"SOURCE_AFTER.json",{"files":rows,"unchanged":True})
        except BaseException as e:final_errors.append({"stage":"source_after","error":repr(e)})
        try:
            rows=validate_executor(args.executor_manifest)
            if exec_rows is not None and rows!=exec_rows:raise ValueError("Executor changed")
            save(output/"EXECUTOR_AFTER.json",{"files":rows,"unchanged":True})
        except BaseException as e:final_errors.append({"stage":"executor_after","error":repr(e)})
        if final_errors:status=1
        execution={"status":"PASSED" if status==0 else "FAILED","error":error,
            "finalization_errors":final_errors,"returns":returns,"elapsed":time.monotonic()-start,
            "no_retry":True,"old_test_execution":0}
        try:save(output/"EXECUTION.json",execution)
        except BaseException as e:
            status=1;final_errors.append({"stage":"execution","error":repr(e)})
        try:archive=package(output)
        except BaseException as e:
            status=1;final_errors.append({"stage":"archive","error":repr(e)})
        receipt={"status":"PASSED" if status==0 else "FAILED","error":error,
            "finalization_errors":final_errors,"archive":archive,"returns":returns,
            "elapsed":time.monotonic()-start,"source_manifest_sha256":args.source_manifest,
            "executor_manifest_sha256":args.executor_manifest,"commit":args.commit}
        try:save(output.with_name(output.name+".RECEIPT.json"),receipt)
        except BaseException:status=1
    try:print(json.dumps({"status":"PASSED" if status==0 else "FAILED",
        "output":str(output),"archive":archive},sort_keys=True),flush=True)
    except BaseException:status=1
    return status
if __name__=="__main__":raise SystemExit(main())
