"""Exclusive, source-bound, one-attempt wrapper; preserves every terminal outcome."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time
import traceback


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--expected-freeze-sha256",required=True)
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}",args.source_commit):
        raise ValueError("source commit must be a full Git SHA")
    if not re.fullmatch("[0-9a-f]{64}",args.expected_freeze_sha256):
        raise ValueError("freeze identity must be a full SHA256")
    source = Path(__file__).resolve().parent
    output = Path(args.output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    started = time.monotonic()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {"schema":"pft.functional-kl-solver.synthetic-execution.v1",
               "started_utc":now(),"source_commit":args.source_commit,
               "source_commit_supplied_by_coordinator":True,
               "expected_freeze_sha256":args.expected_freeze_sha256,
               "source_directory":str(source),"output_directory":str(output),
               "executable":sys.executable,"child_started":False,"accepted":False,
               "synthetic_attempt":1,"model_calls":0,"actual_feature_arrays_opened":0}
    write_json(output/"STARTED.json",receipt)
    freeze = None
    stdout,stderr = "", ""

    def snapshot():
        rows = []
        for entry in freeze["files"]:
            path = source/entry["path"]
            if Path(entry["path"]).name != entry["path"] or path.is_symlink():
                raise ValueError("source entries must be local regular basenames")
            value = path.read_bytes()
            sha = hashlib.sha256(value).hexdigest()
            rows.append({"path":entry["path"],"bytes":len(value),"sha256":sha,
                         "matches":len(value)==entry["bytes"] and sha==entry["sha256"]})
        return rows

    try:
        receipt["actual_freeze_sha256"] = digest(source/"SOURCE_FREEZE.json")
        if receipt["actual_freeze_sha256"] != args.expected_freeze_sha256:
            raise ValueError("source freeze digest differs")
        freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
        receipt["source_before"] = snapshot()
        if not all(row["matches"] for row in receipt["source_before"]):
            raise ValueError("source preflight failed")
        protocol = json.loads((source/"PROTOCOL.json").read_text())
        runtime = {"python":platform.python_version(),"numpy":version("numpy"),
                   "scipy":version("scipy"),"threadpoolctl":version("threadpoolctl")}
        receipt["runtime"] = runtime
        if runtime != protocol["execution"]["runtime"]:
            raise ValueError("runtime differs from frozen synthetic protocol")
        overrides = {"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1",
                     "VECLIB_MAXIMUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1",
                     "PYTHONHASHSEED":"0","PYTHONDONTWRITEBYTECODE":"1"}
        receipt["environment_overrides"] = overrides
        environment = dict(os.environ)
        environment.update(overrides)
        command = [sys.executable,str(source/"run_synthetic_review.py"),"--output",str(output)]
        receipt["command"] = command
        receipt["timeout_seconds"] = protocol["execution"]["wrapper_timeout_seconds"]
        receipt["child_started"] = True
        try:
            completed = subprocess.run(command,cwd=source,env=environment,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,text=True,timeout=receipt["timeout_seconds"],check=False)
            stdout,stderr = completed.stdout,completed.stderr
            receipt["process_exit_code"] = completed.returncode
            receipt["process_status"] = "exited"
        except subprocess.TimeoutExpired as error:
            stdout = error.stdout or ""
            stderr = error.stderr or ""
            if isinstance(stdout,bytes):
                stdout = stdout.decode("utf-8",errors="replace")
            if isinstance(stderr,bytes):
                stderr = stderr.decode("utf-8",errors="replace")
            receipt.update(process_status="timeout",process_exit_code=None)
        if (output/"RESULTS.json").exists():
            result = json.loads((output/"RESULTS.json").read_text())
            receipt.update(suite_passed=bool(result["passed"]),completed_check_groups=len(result["checks"]),
                           results_sha256=digest(output/"RESULTS.json"))
        else:
            receipt.update(suite_passed=False,completed_check_groups=len(list((output/"cases").glob("*.json"))))
        receipt["source_after"] = snapshot()
        receipt["freeze_unchanged"] = digest(source/"SOURCE_FREEZE.json")==args.expected_freeze_sha256
        receipt["sources_unchanged"] = all(row["matches"] for row in receipt["source_after"])
        receipt["accepted"] = bool(receipt.get("process_exit_code")==0 and receipt["suite_passed"]
                                   and receipt["sources_unchanged"] and receipt["freeze_unchanged"])
        receipt["status"] = "passed" if receipt["accepted"] else "preserved_failed_attempt"
    except Exception as error:
        receipt.update(status="wrapper_rejection",error=repr(error),traceback=traceback.format_exc())
        if freeze is not None:
            try:
                receipt["source_after"] = snapshot()
            except Exception as check_error:
                receipt["source_after_error"] = repr(check_error)
    finally:
        with (output/"stdout.log").open("x") as stream:
            stream.write(stdout)
        with (output/"stderr.log").open("x") as stream:
            stream.write(stderr)
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(finished_utc=now(),wall_seconds=time.monotonic()-started,
                       child_user_cpu_seconds=usage_after.ru_utime-usage_before.ru_utime,
                       child_system_cpu_seconds=usage_after.ru_stime-usage_before.ru_stime,
                       child_max_rss_kib=usage_after.ru_maxrss)
        receipt["original_files"] = [{"path":str(path.relative_to(output)),"bytes":path.stat().st_size,
                                      "sha256":digest(path)}
                                     for path in sorted(output.rglob("*")) if path.is_file()]
        write_json(output/"EXECUTION_RECEIPT.json",receipt)
        print(json.dumps(receipt,allow_nan=False),flush=True)
    return 0 if receipt["accepted"] else 1


if __name__=="__main__":
    raise SystemExit(main())
