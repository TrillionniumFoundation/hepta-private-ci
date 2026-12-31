"""A single 60-second fixed-source evaluation; no automatic retry or selection."""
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
    raw=path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def write(path,value):
    with path.open("x",encoding="utf-8") as handle:
        json.dump(value,handle,indent=2,allow_nan=False)
        handle.write("\n")

def main():
    started=time.monotonic()
    deadline=started+60
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--r2-archive",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args()
    if re.fullmatch("[0-9a-f]{40}",args.source_commit) is None:
        raise ValueError("A full frozen source commit is required")
    out=args.output_directory.resolve()
    out.mkdir(parents=True,exist_ok=False)
    result=dict(schema="hepta.fixed-field-evaluation-wrapper.v1",source_commit=args.source_commit,
        started_at_utc=datetime.now(timezone.utc).isoformat(),maximum_seconds=60,
        maximum_accepted_output_bytes=16*1024*1024,returncode=None,timed_out=False,
        status="not_started",automatic_retry=False)
    child=None
    try:
        manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
        manifest_before=pin(HERE/"SOURCE_MANIFEST.json")
        source_before={name:pin(HERE/name) for name in manifest["files"]}
        if source_before!=manifest["files"]:
            raise ValueError("Frozen source/doc bytes changed")
        runtime=json.loads((HERE/"RUNTIME_PIN.json").read_text())
        if sys.executable!=runtime["executable"] or sys.version!=runtime["python"]:
            raise ValueError("Actual fixed interpreter changed")
        runtime_before={r["path"]:pin(Path(r["path"])) for r in runtime["files"]}
        if any(runtime_before[r["path"]]!={k:r[k] for k in ("bytes","sha256")} for r in runtime["files"]):
            raise ValueError("Pinned numeric/runtime file changed")
        inputs={"r2":args.r2_archive.resolve(),"candidate":args.candidate.resolve()}
        input_before={key:pin(path) for key,path in inputs.items()}
        if input_before!=manifest["inputs"]:
            raise ValueError("Frozen source archive or one candidate changed")
        command=[sys.executable,"-B",str(HERE/"evaluate.py"),"--source-commit",args.source_commit,
            "--r2-archive",str(inputs["r2"]),"--candidate",str(inputs["candidate"]),
            "--output-directory",str(out/"evaluation")]
        write(out/"EXECUTION_INTENT.json",dict(source_commit=args.source_commit,command=command,
            source_before=source_before,runtime_before=runtime_before,input_before=input_before,
            manifest_before=manifest_before,maximum_preparation_child_acceptance_seconds=60,
            fixed_field_row_readouts=3840,fixed_dot_product_output_slots=7680,
            zero_optimizer_calls=True,zero_model_feature_forward=True,
            fixed_candidate_not_selected_from_evaluation=True))
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",
                 OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
        env.pop("PYTHONPATH",None);env.pop("PYTHONHOME",None)
        if time.monotonic()>=deadline:
            raise TimeoutError("Preparation exhausted the common deadline")
        with (out/"stdout.log").open("xb") as stdout,(out/"stderr.log").open("xb") as stderr:
            child=subprocess.Popen(command,cwd=HERE,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
            result["child_pid"]=child.pid
            try:
                result["returncode"]=child.wait(timeout=max(0.,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                result["timed_out"]=True
                try: os.killpg(child.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                result["returncode"]=child.wait()
        source_after={name:pin(HERE/name) for name in manifest["files"]}
        runtime_after={path:pin(Path(path)) for path in runtime_before}
        input_after={key:pin(path) for key,path in inputs.items()}
        result.update(source_before=source_before,source_after=source_after,
            runtime_before=runtime_before,runtime_after=runtime_after,input_before=input_before,
            input_after=input_after,source_manifest_unchanged=pin(HERE/"SOURCE_MANIFEST.json")==manifest_before,
            all_pins_unchanged=source_after==source_before and runtime_after==runtime_before and input_after==input_before)
        child_path=out/"evaluation"/"RESULT.json"
        child_result=json.loads(child_path.read_text()) if child_path.is_file() else None
        result["child_result"]=child_result
        files={str(path.relative_to(out)):pin(path) for path in sorted(out.rglob("*")) if path.is_file()}
        result["output_files_before_wrapper_receipt"]=files
        result["output_bytes_before_wrapper_receipt"]=sum(p["bytes"] for p in files.values())
        result["within_common_deadline"]=time.monotonic()<=deadline
        valid=(child_result is not None and child_result["status"]=="completed" and
            child_result["all_original_splits_complete"] and child_result["hand_controls"]["passed"]==4 and
            child_result["counts"]["head_readout_attempts"]==
            child_result["counts"]["head_readouts_completed"]==
            child_result["counts"]["score_enclosures_passed"]==3840 and
            child_result["counts"]["dot_product_outputs_completed"]==7680 and
            child_result["counts"]["lp_calls"]==child_result["counts"]["core_feature_forward_calls"]==0 and
            child_result["versions"]["numpy"]==runtime["numpy"])
        complete=(result["returncode"]==0 and not result["timed_out"] and valid
            and result["all_pins_unchanged"] and result["source_manifest_unchanged"]
            and result["within_common_deadline"]
            and result["output_bytes_before_wrapper_receipt"]<=16*1024*1024)
        result["status"]="completed_one_fixed_evaluation" if complete else "failed_or_incomplete"
    except BaseException as error:
        result.update(status="failed_preserved",error=dict(type=type(error).__name__,message=str(error)))
        if child is not None and child.returncode is None:
            try: os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            except BaseException as cleanup_error:
                result["cleanup_error"]=dict(type=type(cleanup_error).__name__,message=str(cleanup_error))
            try: result["returncode"]=child.wait()
            except BaseException as wait_error:
                result["wait_error"]=dict(type=type(wait_error).__name__,message=str(wait_error))
    result["wrapper_seconds_before_receipt"]=time.monotonic()-started
    result["finished_at_utc"]=datetime.now(timezone.utc).isoformat()
    result["deadline_scope"]="Result acceptance and child termination attempt; synchronous source/filesystem I/O and final receipt cannot be hard-preempted."
    result["failure_cost_scope"]="On interruption, before-call events preserve attempted work; absence of a complete result is not zero compute."
    write(out/"WRAPPER_RESULT.json",result)
    print(json.dumps(dict(status=result["status"],returncode=result["returncode"],
        timed_out=result["timed_out"],seconds=result["wrapper_seconds_before_receipt"])),flush=True)
    return 0 if result["status"]=="completed_one_fixed_evaluation" else 1

if __name__=="__main__":
    raise SystemExit(main())
