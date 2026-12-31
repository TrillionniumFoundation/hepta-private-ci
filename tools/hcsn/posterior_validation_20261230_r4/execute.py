"""Bound the one validation and retain its original success or failure artifacts."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import resource
import subprocess
import sys
import time
import traceback
import uuid
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
FIELDS_SHA="b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"


def launch(arguments,output,stem,timeout,receipt):
    with (output/(stem+".stdout")).open("xb") as stdout,(output/(stem+".stderr")).open("xb") as stderr:
        process=subprocess.Popen([sys.executable,"-B","-m"]+arguments,cwd=ROOT,
                                 stdout=stdout,stderr=stderr,start_new_session=True)
        receipt[stem+"_pid"]=process.pid
        try:
            return process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            receipt[stem+"_timed_out"]=True
            try:
                os.killpg(process.pid,signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)
            raise


def execute(fields_path,output,source_commit):
    fields_path,output=Path(fields_path).resolve(),Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    receipt=dict(schema="hepta.hcsn.posterior-validation-execution.v1",execution_id=str(uuid.uuid4()),
        utc=datetime.now(timezone.utc).isoformat(),source_commit=source_commit,
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
        field_archive_sha256=FIELDS_SHA,status="preparing",
        budgets=dict(main_seconds=240,checker_seconds=120,combined_scientific_seconds=360,
                     external_supervisor_seconds=420,cpu_count=1,wrapper_address_space_bytes=67108864,
                     one_active_worker_address_space_bytes=1006632960,application_address_space_sum_bytes=1073741824),
        scientific_resubmissions=0)
    exit_code=1
    manifest=None
    try:
        assert len(source_commit)==40 and all(c in "0123456789abcdef" for c in source_commit)
        assert hashlib.sha256(fields_path.read_bytes()).hexdigest()==FIELDS_SHA
        manifest=json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
        receipt["source_sha256"]={str((HERE/name).relative_to(ROOT)):hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                                  for name in manifest["own_sources"]}
        for item in manifest["dependencies"]:
            assert hashlib.sha256((ROOT/item["path"]).read_bytes()).hexdigest()==item["sha256"]
        (output/"INPUT_FIELDS.npz").write_bytes(fields_path.read_bytes())
        pipeline=time.perf_counter()
        receipt["status"]="science_running"
        main=launch(["tools.hcsn.posterior_validation_20261230_r4.run","--run",
            "--source-commit",source_commit,"--fields",str(fields_path),
            "--output-directory",str(output/"science")],output,"main",240,receipt)
        receipt["main_exit_code"]=main
        if main:
            raise RuntimeError("Original fixed validation failed; not retried")
        cold_remaining=min(60.,240-(time.perf_counter()-pipeline))
        if cold_remaining<=0:
            raise TimeoutError("Shared main/cold budget exhausted")
        cold=launch(["tools.hcsn.posterior_validation_20261230_r4.run",
            "--cold-inputs",str(output/"science/COLD_INPUTS.npy"),"--fields",str(fields_path),
            "--cold-output",str(output/"science/COLD_RESULT.json")],
            output,"cold",cold_remaining,receipt)
        receipt["cold_exit_code"]=cold
        if cold:
            raise RuntimeError("Original cold consumer failed; not retried")
        remaining=min(120.,360-(time.perf_counter()-pipeline))
        if remaining<=0:
            raise TimeoutError("Combined budget exhausted before independent checking")
        check=launch(["tools.hcsn.posterior_validation_20261230_r4.verify",
            "--directory",str(output/"science"),"--output-file",str(output/"INDEPENDENT_CHECK.json")],
            output,"checker",remaining,receipt)
        receipt["checker_exit_code"]=check
        receipt["combined_scientific_seconds"]=time.perf_counter()-pipeline
        if check:
            raise RuntimeError("Original independent check failed; not retried")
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
        main_result=output/"science/RESULTS.json"
        receipt["counts_finalized"]=False
        if main_result.exists():
            try:
                actual=json.loads(main_result.read_text())
                receipt["science_execution_id"]=actual["execution_id"]
                receipt["last_persisted_ledger"]=actual["ledger"]
                receipt["counts_finalized"]=(actual["status"]=="completed" and receipt.get("cold_exit_code")==0
                    and receipt.get("checker_exit_code")==0)
            except Exception as error:
                receipt["result_parse_error"]=type(error).__name__+": "+str(error)
        (output/"EXECUTION_IDENTITY.json").write_text(json.dumps(receipt,indent=2)+"\n")
        artifact=Path("POSTERIOR_VALIDATION_V1.zip").resolve()
        with zipfile.ZipFile(artifact,"x",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    z.write(path,"results/"+str(path.relative_to(output)))
            retained=manifest if isinstance(manifest,dict) else {}
            for name in retained.get("own_sources",["execute.py","SOURCE_MANIFEST.json"]):
                path=HERE/name
                if path.is_file():
                    z.write(path,"sources/"+str(path.relative_to(ROOT)))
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
        print(json.dumps(receipt,separators=(",",":"),allow_nan=False),flush=True)
    return exit_code


if __name__=="__main__":
    if sys.flags.optimize:
        raise RuntimeError("The frozen consumer requires assertions enabled")
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(67108864,1006632960))
    parser=argparse.ArgumentParser()
    for name in ("fields","output-directory","source-commit"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    raise SystemExit(execute(args.fields,args.output_directory,args.source_commit))
