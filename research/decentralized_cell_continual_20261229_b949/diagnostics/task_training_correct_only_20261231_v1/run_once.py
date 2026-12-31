"""One 60-second fixed-source invocation; no automatic retry."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
def pin(path):
    b=path.read_bytes()
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def write(path,value):
    with path.open("x") as f: json.dump(value,f,indent=2);f.write("\n")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--r2-archive",type=Path,required=True)
    parser.add_argument("--r3-archive",type=Path,required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit): raise ValueError("Fixed source commit required")
    out=args.output_directory.resolve();out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();deadline=started+60
    result=dict(schema="hepta.training-reachability-wrapper.v1",source_commit=args.source_commit,
        started_at_utc=datetime.now(timezone.utc).isoformat(),maximum_seconds=60,
        returncode=None,timed_out=False,status="not_started",automatic_retry=False)
    child=None
    try:
        manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
        original_manifest=pin(HERE/"SOURCE_MANIFEST.json")
        source_before={n:pin(HERE/n) for n in manifest["files"]}
        if source_before!=manifest["files"]: raise ValueError("Fixed source changed")
        runtime=json.loads((HERE/"RUNTIME_PIN.json").read_text())
        if sys.executable!=runtime["executable"]: raise ValueError("Interpreter identity changed")
        runtime_before={v["path"]:pin(Path(v["path"])) for v in runtime["files"]}
        if any(runtime_before[v["path"]]!=dict(bytes=v["bytes"],sha256=v["sha256"]) for v in runtime["files"]):
            raise ValueError("Pinned solver implementation changed")
        inputs={"r2":args.r2_archive.resolve(),"r3":args.r3_archive.resolve()}
        input_before={k:pin(v) for k,v in inputs.items()}
        if input_before!=manifest["inputs"]: raise ValueError("Frozen input archive changed")
        command=[sys.executable,"-B",str(HERE/"run_diagnostic.py"),
            "--r2-archive",str(inputs["r2"]),"--r3-archive",str(inputs["r3"]),
            "--output-directory",str(out/"diagnostic")]
        write(out/"EXECUTION_INTENT.json",dict(source_commit=args.source_commit,command=command,
            source_before=source_before,input_before=input_before,runtime_before=runtime_before,
            source_manifest=original_manifest,maximum_child_and_preparation_seconds=60,
            maximum_lp_calls=2,per_lp_time_limit_seconds=10,per_lp_maxiter=10000,
            no_model_forward=True,no_validation_or_test_selection=True))
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
        env.pop("PYTHONPATH",None);env.pop("PYTHONHOME",None)
        remaining=deadline-time.monotonic()
        if remaining<=0: raise TimeoutError("Preparation exhausted the absolute budget")
        with (out/"stdout.log").open("xb") as stdout,(out/"stderr.log").open("xb") as stderr:
            child=subprocess.Popen(command,cwd=HERE,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            result["pid"]=child.pid
            try: result["returncode"]=child.wait(timeout=max(0,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                result["timed_out"]=True
                try: os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                result["returncode"]=child.wait()
        after={n:pin(HERE/n) for n in manifest["files"]}
        inputs_after={k:pin(v) for k,v in inputs.items()}
        runtime_after={n:pin(Path(n)) for n in runtime_before}
        result.update(source_before=source_before,source_after=after,input_before=input_before,
            input_after=inputs_after,runtime_before=runtime_before,runtime_after=runtime_after,
            source_manifest_unchanged=pin(HERE/"SOURCE_MANIFEST.json")==original_manifest,
            sources_and_inputs_unchanged=after==source_before and inputs_after==input_before and runtime_after==runtime_before)
        child_result=out/"diagnostic/RESULT.json"
        result["child_result"]=json.loads(child_result.read_text()) if child_result.is_file() else None
        result["output_files"]={str(p.relative_to(out)):pin(p) for p in sorted(out.rglob("*")) if p.is_file()}
        result["output_bytes"]=sum(v["bytes"] for v in result["output_files"].values())
        result["within_absolute_budget"]=time.monotonic()<=deadline
        complete=(result["returncode"]==0 and not result["timed_out"] and
            result["sources_and_inputs_unchanged"] and result["source_manifest_unchanged"] and
            result["within_absolute_budget"] and result["output_bytes"]<=4*1024*1024 and
            result["child_result"] is not None and result["child_result"]["status"]=="completed" and
            result["child_result"]["counts"]["lp_started"]==result["child_result"]["counts"]["lp_returned"]==2)
        result["status"]="completed_two_fixed_diagnostics" if complete else "failed_or_incomplete"
    except BaseException as error:
        result.update(status="failed_preserved",error=dict(type=type(error).__name__,message=str(error)))
        if child is not None and child.returncode is None:
            try:
                os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            except BaseException as cleanup_error:
                result["cleanup_error"]=dict(type=type(cleanup_error).__name__,message=str(cleanup_error))
            try:
                result["returncode"]=child.wait()
            except BaseException as wait_error:
                result["wait_error"]=dict(type=type(wait_error).__name__,message=str(wait_error))
    result["wrapper_seconds_before_receipt"]=time.monotonic()-started
    result["finished_at_utc"]=datetime.now(timezone.utc).isoformat()
    write(out/"WRAPPER_RESULT.json",result)
    print(json.dumps(dict(status=result["status"],returncode=result["returncode"],
        timed_out=result["timed_out"],seconds=result["wrapper_seconds_before_receipt"])))
    return 0 if result["status"]=="completed_two_fixed_diagnostics" else 1
if __name__=="__main__": raise SystemExit(main())
