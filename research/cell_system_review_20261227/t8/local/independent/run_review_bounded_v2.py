#!/usr/bin/env python3
"""One bounded independent-checker process; never launches a scientific study."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,value):
    with path.open("x") as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n");stream.flush();os.fsync(stream.fileno())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt-dir",type=Path,required=True)
    parser.add_argument("--checker",type=Path,required=True)
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--source-lock",type=Path,required=True)
    parser.add_argument("--core",type=Path,required=True)
    parser.add_argument("--study-root",type=Path,required=True)
    parser.add_argument("--preflight",action="store_true")
    parser.add_argument("--binding",type=Path)
    parser.add_argument("--binding-sha256")
    parser.add_argument("--artifact",type=Path)
    parser.add_argument("--input",action="append",default=[])
    args=parser.parse_args()
    args.attempt_dir.mkdir(parents=True,exist_ok=False)
    output=args.attempt_dir/("PREFLIGHT_RESULT.json" if args.preflight else "REVIEW_RESULT.json")
    command=[sys.executable,"-B",str(args.checker.resolve()),"--plan",str(args.plan.resolve()),
             "--source-lock",str(args.source_lock.resolve()),"--core",str(args.core.resolve()),
             "--study-root",str(args.study_root.resolve()),"--output",str(output.resolve())]
    if args.preflight:
        if args.binding is not None or args.artifact is not None or args.input:
            raise ValueError("Fixed preflight cannot accept scientific data")
        command.append("--preflight")
    else:
        if args.binding is None or args.binding_sha256 is None or args.artifact is None:
            raise ValueError("One externally bound saved attempt is required")
        command+=["--binding",str(args.binding.resolve()),"--binding-sha256",args.binding_sha256,
                  "--artifact",str(args.artifact.resolve())]
        for item in args.input:command+=["--input",item]
    timeout=60 if args.preflight else 300
    began_wall=time.monotonic();began_cpu=time.process_time()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    frozen={str(path.resolve()):digest(path) for path in (args.checker,args.plan,args.source_lock,args.core)}
    record={"schema":"hepta.cell.T8.independent-review-execution.v1","mode":"preflight" if args.preflight else "saved-results",
            "command":command,"source_hashes_before":frozen,"wall_limit_seconds":timeout,
            "new_scientific_attempts":0,"native_calls":0,"new_worlds":0,"retry":False}
    save(args.attempt_dir/"EXECUTION_PLAN.json",record)
    timed_out=False;exit_code=None;process=None;failure=None
    try:
        with (args.attempt_dir/"stdout.txt").open("xb") as stdout,(args.attempt_dir/"stderr.txt").open("xb") as stderr:
            process=subprocess.Popen(command,stdout=stdout,stderr=stderr,start_new_session=True,
                                     env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
            try:
                exit_code=process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out=True
                os.killpg(process.pid,signal.SIGKILL)
                exit_code=process.wait(timeout=5)
    except BaseException as exc:
        failure={"type":type(exc).__name__,"message":str(exc)}
        if process is not None and process.poll() is None:
            try:os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            exit_code=process.wait(timeout=5)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=None;result_parse_failure=None
    if output.is_file():
        try:result=json.loads(output.read_text())
        except BaseException as exc:
            result_parse_failure={"type":type(exc).__name__,"message":str(exc)}
    unchanged=all(Path(path).is_file() and digest(Path(path))==value for path,value in frozen.items())
    record.update({"exit_code":exit_code,"timeout":timed_out,"failure":failure,
                   "wall_seconds_through_child_exit":time.monotonic()-began_wall,
                   "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                   "supervisor_cpu_seconds_before_receipt_write":time.process_time()-began_cpu,
                   "input_sources_unchanged":unchanged,"result_exists":output.is_file(),"result_parsed_as_object":isinstance(result,dict),
                   "result_status":result.get("status") if isinstance(result,dict) else None,
                   "result_parse_failure":result_parse_failure,
                   "result_sha256":digest(output) if output.is_file() else None,
                   "result_bytes":output.stat().st_size if output.is_file() else None,
                   "success":exit_code==0 and not timed_out and unchanged and isinstance(result,dict) and result.get("verification_passed") is True,
                   "scope":"Independent verification only. Complete checker child including final report fsync; supervisor receipt write finishes afterward."})
    save(args.attempt_dir/"EXECUTION.json",record)
    print(json.dumps(record,sort_keys=True,allow_nan=False),flush=True)
    return 0 if record["success"] else 2


if __name__=="__main__":
    raise SystemExit(main())
