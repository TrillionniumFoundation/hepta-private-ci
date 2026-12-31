"""One bounded validation, sequential workers, and original failure retention."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile

from . import admission as A

HERE,ROOT=A.HERE,A.ROOT
ARTIFACT="FRESH_POSITIVE_VALIDATION_V1.zip"


STOP_SIGNALS={signal.SIGTERM,signal.SIGINT,signal.SIGALRM}
_STOP_REQUESTED=False

def owner_stop_signal(signum,frame):
    global _STOP_REQUESTED
    if _STOP_REQUESTED:
        return
    _STOP_REQUESTED=True
    signal.setitimer(signal.ITIMER_REAL,0)
    if signum==signal.SIGALRM:
        raise TimeoutError("Original whole-payload deadline expired")
    raise InterruptedError("Owner payload process-group cancellation: "+str(signum))


def terminate_child(process):
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except ProcessLookupError:
            pass
        process.wait(timeout=1)


def launch(arguments,output,stem,timeout,receipt):
    if timeout<=0 or not math.isfinite(timeout):
        raise TimeoutError("No positive remaining budget for "+stem)
    with (output/(stem+".stdout")).open("xb") as stdout,(output/(stem+".stderr")).open("xb") as stderr:
        process=None
        previous=signal.pthread_sigmask(signal.SIG_BLOCK,STOP_SIGNALS)
        try:
            try:
                # This stdlib-only supervisor is single-threaded. Restore the
                # inherited mask in the leaf child before its Python exec.
                process=subprocess.Popen([sys.executable,"-B","-m"]+arguments,cwd=ROOT,
                    stdout=stdout,stderr=stderr,start_new_session=False,
                    preexec_fn=lambda:signal.pthread_sigmask(signal.SIG_SETMASK,previous))
                receipt[stem+"_pid"]=process.pid
                receipt[stem+"_pgid"]=os.getpgid(process.pid)
                if receipt[stem+"_pgid"]!=os.getpgrp():
                    raise RuntimeError("Leaf worker escaped owner payload process group")
            finally:
                # A pending stop is delivered only after process is registered
                # and the enclosing cleanup is already active.
                signal.pthread_sigmask(signal.SIG_SETMASK,previous)
            return process.wait(timeout=timeout)
        except BaseException as error:
            receipt[stem+"_timed_out"]=isinstance(error,(subprocess.TimeoutExpired,TimeoutError))
            raise
        finally:
            if process is not None:
                previous_cleanup=signal.pthread_sigmask(signal.SIG_BLOCK,STOP_SIGNALS)
                try:
                    terminate_child(process)
                finally:
                    signal.pthread_sigmask(signal.SIG_SETMASK,previous_cleanup)

def execute(fields_path,output,source_commit,source_freeze_sha256):
    fields_path,output=Path(fields_path).resolve(),Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    outer_start=time.monotonic()
    outer_raw=os.environ.get("HCSN_OUTER_DEADLINE_MONOTONIC")
    outer_deadline=min(float(outer_raw),outer_start+420) if outer_raw is not None else outer_start+420
    os.environ["HCSN_OUTER_DEADLINE_MONOTONIC"]=str(outer_deadline)
    receipt=dict(schema="hepta.hcsn.posterior-nonnegative-validation-execution.bd7197.v1",
        execution_id=str(uuid.uuid4()),utc=datetime.now(timezone.utc).isoformat(),
        historical_base_commit=source_commit,new_source_git_commit=None,
        source_freeze_sha256=source_freeze_sha256,
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),status="preparing",
        budgets=dict(main_and_cold_share_seconds=240,cold_seconds_maximum=60,checker_seconds=120,
            combined_scientific_seconds=360,external_payload_seconds=420,
            inherited_outer_deadline=outer_raw is not None,outer_remaining_at_entry=outer_deadline-outer_start,
            finalization_reserve_seconds=10,cpu_count=1,wrapper_address_space_bytes=67108864,
            one_active_worker_address_space_bytes=1006632960,application_address_space_sum_bytes=1073741824),
        scientific_resubmissions=0,scientific_stage_attempted=False,field_selection=False,
        worker_process_group_policy="INHERIT_OWNER_PAYLOAD_GROUP_LEAF_V1",
        payload_pgid=os.getpgrp(),leaf_worker_contract=True)
    exit_code=1
    manifest=None
    artifact=Path(ARTIFACT).resolve()
    def remaining(cap):
        return min(cap,outer_deadline-time.monotonic()-10)
    try:
        if not math.isfinite(outer_deadline) or remaining(420)<=0:
            raise TimeoutError("Whole payload budget exhausted before scientific admission")
        inherited_timer=signal.getitimer(signal.ITIMER_REAL)[0]
        timer_remaining=outer_deadline-time.monotonic()
        if inherited_timer>0:
            timer_remaining=min(timer_remaining,inherited_timer)
        signal.setitimer(signal.ITIMER_REAL,max(.001,timer_remaining))
        if source_commit!=A.BASE_COMMIT:
            raise ValueError("--source-commit identifies only the historical R4 base")
        if artifact.exists():
            raise FileExistsError("The fixed artifact already exists; no overwrite or replay")
        receipt["source_identity"]=A.verify_source_freeze(source_freeze_sha256,fields_path)
        receipt["source_sha256"]=A.fingerprint()
        manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
        admitted,receipt["admission_identity"]=A.snapshot_admission(fields_path,output/"inputs")
        (output/"SOURCE_FREEZE.json").write_bytes((HERE/"SOURCE_FREEZE.json").read_bytes())
        pipeline=time.perf_counter()
        receipt["status"]="science_running"
        receipt["scientific_stage_attempted"]=True
        main=launch([A.MODULE+".run","--run","--source-commit",source_commit,
            "--source-freeze-sha256",source_freeze_sha256,"--fields",str(admitted),
            "--output-directory",str(output/"science")],output,"main",remaining(240),receipt)
        receipt["main_exit_code"]=main
        if main:
            raise RuntimeError("Original fixed validation failed; not retried")
        cold_remaining=remaining(min(60.,240-(time.perf_counter()-pipeline)))
        cold=launch([A.MODULE+".run","--cold-inputs",str(output/"science/COLD_INPUTS.npy"),
            "--fields",str(admitted),"--source-freeze-sha256",source_freeze_sha256,
            "--cold-output",str(output/"science/COLD_RESULT.json")],output,"cold",cold_remaining,receipt)
        receipt["cold_exit_code"]=cold
        if cold:
            raise RuntimeError("Original cold consumer failed; not retried")
        check_remaining=remaining(min(120.,360-(time.perf_counter()-pipeline)))
        check=launch([A.MODULE+".verify","--directory",str(output/"science"),
            "--output-file",str(output/"INDEPENDENT_CHECK.json")],output,"checker",check_remaining,receipt)
        receipt["checker_exit_code"]=check
        receipt["combined_scientific_seconds"]=time.perf_counter()-pipeline
        if check:
            raise RuntimeError("Original independent check failed; not retried")
        if A.fingerprint()!=receipt["source_sha256"] or A.load_admission(fields_path)[2]!=receipt["admission_identity"]:
            raise ValueError("Source or original admitted input changed during the pipeline")
        A.verify_source_freeze(source_freeze_sha256,fields_path)
        receipt["status"]="completed"
        exit_code=0
    except Exception as error:
        receipt.update(status="failed",error=type(error).__name__+": "+str(error))
        (output/"wrapper_exception.log").write_text(traceback.format_exc())
    finally:
        receipt["wrapper_seconds"]=time.perf_counter()-started
        receipt["wrapper_maximum_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        receipt["maximum_worker_rss_bytes"]=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024
        receipt["measured_application_rss_upper_bound_bytes"]=receipt["wrapper_maximum_rss_bytes"]+receipt["maximum_worker_rss_bytes"]
        receipt["counts_finalized"]=False
        main_result=output/"science/RESULTS.json"
        if main_result.exists():
            try:
                actual=json.loads(main_result.read_text())
                receipt["science_execution_id"]=actual["execution_id"]
                receipt["last_persisted_ledger"]=actual["ledger"]
                receipt["counts_finalized"]=(actual["status"]=="completed" and receipt.get("cold_exit_code")==0
                    and receipt.get("checker_exit_code")==0)
            except Exception as error:
                receipt["result_parse_error"]=type(error).__name__+": "+str(error)
        (output/"EXECUTION_IDENTITY.json").write_text(json.dumps(receipt,indent=2,allow_nan=False)+"\n")
        if not artifact.exists():
            with zipfile.ZipFile(artifact,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for path in sorted(output.rglob("*")):
                    if path.is_file():
                        z.write(path,"results/"+str(path.relative_to(output)))
                retained=manifest if isinstance(manifest,dict) else {}
                for name in retained.get("own_sources",["execute.py","admission.py","SOURCE_MANIFEST.json"]):
                    path=HERE/name
                    if path.is_file():
                        z.write(path,"sources/"+str(path.relative_to(ROOT)))
                if (HERE/"SOURCE_FREEZE.json").is_file():
                    z.write(HERE/"SOURCE_FREEZE.json","sources/"+str((HERE/"SOURCE_FREEZE.json").relative_to(ROOT)))
                for item in retained.get("dependencies",[]):
                    path=ROOT/item["path"]
                    if path.is_file():
                        z.write(path,"sources/"+item["path"])
            receipt["artifact_bytes"]=artifact.stat().st_size
            digest=hashlib.sha256()
            with artifact.open("rb") as stream:
                for chunk in iter(lambda:stream.read(1048576),b""):
                    digest.update(chunk)
            receipt["artifact_sha256"]=digest.hexdigest()
            if receipt["artifact_bytes"]>33554432:
                receipt["artifact_size_refused"]=True
                exit_code=1
        else:
            receipt["preexisting_artifact_preserved"]=True
            exit_code=1
        print(json.dumps(receipt,separators=(",",":"),allow_nan=False),flush=True)
    return exit_code


if __name__=="__main__":
    # The external owner cancels this shared payload group; all three fixed
    # workers are leaves and inherit it. PID-only cancellation is not claimed.
    for stop_signal in STOP_SIGNALS:
        signal.signal(stop_signal,owner_stop_signal)
    if sys.flags.optimize:
        raise RuntimeError("The frozen consumer requires assertions enabled")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(67108864,1006632960))
    for variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[variable]="1"
    parser=argparse.ArgumentParser()
    for name in ("fields","output-directory","source-commit","source-freeze-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    raise SystemExit(execute(args.fields,args.output_directory,args.source_commit,args.source_freeze_sha256))
