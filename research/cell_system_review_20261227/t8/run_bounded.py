"""Start only after root review and remote freeze; preserve the one owned attempt."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("attempt",type=Path)
    parser.add_argument("--freeze-commit",required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}",args.freeze_commit):
        raise ValueError("A complete root-reviewed remote freeze commit is required")
    protocol = json.loads((ROOT/"PROTOCOL.json").read_text())
    lock = json.loads((ROOT/"SOURCE_LOCK.json").read_text())
    for name,digest in lock["files"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("Frozen source mismatch: "+name)
    args.attempt.mkdir(parents=True,exist_ok=False)
    limits = protocol["limits"]

    def bound_child():
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        for constant,key in ((resource.RLIMIT_CPU,"child_cpu_seconds"),
                             (resource.RLIMIT_AS,"address_space_bytes"),
                             (resource.RLIMIT_FSIZE,"file_bytes")):
            resource.setrlimit(constant,(limits[key],limits[key]))

    start = time.time()
    launcher_cpu_start = time.process_time()
    child_began = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    plan = {"protocol":protocol["id"],"freeze_commit_supplied_by_root":args.freeze_commit,
        "source_lock_sha256":hashlib.sha256((ROOT/"SOURCE_LOCK.json").read_bytes()).hexdigest(),
        "execution_environment":"local Linux bounded research child","started_unix":start,
        "limits":limits,"outer_execution_timeout_seconds":protocol["outer_execution_timeout_seconds"],
        "retry":False,"protocol_change_allowed":False}
    (args.attempt/"EXECUTION_PLAN.json").write_text(json.dumps(plan,indent=2,sort_keys=True)+"\n")
    timeout = False
    with (args.attempt/"child.stdout").open("xb") as out, (args.attempt/"child.stderr").open("xb") as err:
        try:
            child_began = time.perf_counter()
            process = subprocess.run([sys.executable,"-B",str(ROOT/"run_online_guard.py")],cwd=args.attempt,
                stdout=out,stderr=err,timeout=limits["child_wall_seconds"],preexec_fn=bound_child,check=False)
            exit_code = process.returncode
        except subprocess.TimeoutExpired:
            timeout,exit_code = True,None
    child_launch_wait_wall = time.perf_counter() - child_began if child_began is not None else None
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    changed = [name for name,digest in lock["files"].items()
               if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest]
    record = {**plan,"finished_unix":time.time(),"wall_seconds":time.time()-start,
        "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        "child_launch_wait_wall_seconds":child_launch_wait_wall,
        "child_wall_scope":"Before subprocess.run through wait and child log-stream close.",
        "launcher_cpu_until_report_seconds":time.process_time()-launcher_cpu_start,
        "outer_wall_scope":"Plan persistence, child launch/wait and final source check; this final report write finishes later.",
        "exit_code":exit_code,"timeout":timeout,"successful_child":exit_code==0 and not timeout,
        "result_exists":(args.attempt/"results/RESULT.json").is_file(),"changed_sources_after_execution":changed,
        "protocol_modified_after_start":"PROTOCOL.json" in changed}
    (args.attempt/"EXECUTION.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
    print(json.dumps(record,sort_keys=True))
    return 0 if record["successful_child"] and record["result_exists"] and not changed else 1


if __name__ == "__main__":
    sys.exit(main())
