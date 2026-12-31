"""One-process outer resource envelope for the frozen independent saved review."""
import os
import resource
import signal
import sys
import time
STARTED = time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL, 25.0)
os.sched_setaffinity(0, {2})
resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

import hashlib
import json
from pathlib import Path
import runpy
import traceback
import uuid

ROOT = Path(__file__).resolve().parent
SOURCE_SHA = "115d361a1f00462dfb5d90effbbb62de9f7940e0844c5bd8b8e06c0afbc63058"
SOURCE = ROOT/"review_saved.py"
OUTPUT = ROOT/"REVIEW_RESULTS.json"
INPUT_ROOT = Path("/workspace/scratch/3c210f35677b/monotone_inverse_domain/run_v1")
RECEIPT = ROOT/"RUNNER_RECEIPT.json"
record = dict(schema="hepta.hcsn.r13.saved-review-local-envelope.v1",
    request_id="hcsn-r13-independent-saved-review-20261231-v1",
    execution_id=str(uuid.uuid4()), status="prepared", accepted=False,
    provider="local persistent workspace CPU", scientific_review_started=False,
    review_calls_started=0, review_calls_returned=0, new_ODE_solves=0,
    original_compiler_calls=0, managed_descendants_created=0,
    pid=os.getpid(), parent_pid=os.getppid(),
    actual_affinity=sorted(os.sched_getaffinity(0)),
    actual_AS_limits=list(resource.getrlimit(resource.RLIMIT_AS)),
    actual_CPU_limits=list(resource.getrlimit(resource.RLIMIT_CPU)),
    actual_FSIZE_limits=list(resource.getrlimit(resource.RLIMIT_FSIZE)),
    python=sys.version, executable=sys.executable,
    external_supervisor="GNU timeout --foreground --signal=KILL 25s; taskset CPU2",
    process_wall_alarm_seconds=25.0, review_acceptance_seconds=20.0,
    aggregate_supervisor_memory_claimed=False,
    source_expected_sha256=SOURCE_SHA, inputs_reused_read_only=True)

def save():
    raw=(json.dumps(record,indent=2,allow_nan=False)+"\n").encode()
    pending=RECEIPT.with_suffix(".pending")
    with pending.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(pending,RECEIPT)
    return raw

if RECEIPT.exists() or RECEIPT.with_suffix(".pending").exists() or OUTPUT.exists():
    raise SystemExit("Prior execution exists; recover it instead of rerunning")

code=2
try:
    available=os.statvfs(ROOT).f_bavail*os.statvfs(ROOT).f_frsize
    record["available_bytes_before_review"]=available
    if available < 768*1024:
        raise RuntimeError("Less than fixed 768 KiB available for bounded new evidence")
    actual=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    record["source_sha256_before"]=actual
    if actual != SOURCE_SHA:
        raise RuntimeError("Frozen checker bytes changed")
    record["runner_sha256_before"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    record["status"]="ready"; save()
    sys.argv=[str(SOURCE),
        "--r11",str(INPUT_ROOT/"INPUT_RESULTS.json"),
        "--parent",str(INPUT_ROOT/"output/RESULTS.json"),
        "--r13",str(ROOT/"R13_RESULTS.json"),
        "--fields",str(ROOT/"fields"),
        "--output",str(OUTPUT),
        "--source-sha256",SOURCE_SHA]
    record["scientific_review_started"]=True
    record["review_calls_started"]=1
    record["status"]="review_running"; save()
    try:
        runpy.run_path(str(SOURCE),run_name="__main__")
        code=0
    except SystemExit as exit_signal:
        code=exit_signal.code if isinstance(exit_signal.code,int) else 1
    record["review_calls_returned"]=1
    record["review_exit_code"]=code
    record["status"]="review_returned"
    save()
except BaseException as error:
    record["status"]="failed"
    record["failure"]=dict(type=type(error).__name__,message=str(error),
        traceback=traceback.format_exc())
finally:
    record["seconds_before_final_receipt"]=time.monotonic()-STARTED
    record["AS_limits_after"]=list(resource.getrlimit(resource.RLIMIT_AS))
    record["affinity_after"]=sorted(os.sched_getaffinity(0))
    try:
        record["source_sha256_after"]=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        record["runner_sha256_after"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if OUTPUT.is_file():
            raw=OUTPUT.read_bytes()
            record["review_result_bytes"]=len(raw)
            record["review_result_sha256"]=hashlib.sha256(raw).hexdigest()
            result=json.loads(raw)
            record["review_execution_id"]=result["execution_id"]
            record["review_accepted"]=result["accepted"]
            record["review_check_count"]=len(result["checks"])
            record["accepted"]=(code==0 and result["accepted"] is True
                and record["review_calls_started"]==record["review_calls_returned"]==1
                and record["source_sha256_after"]==SOURCE_SHA
                and record["runner_sha256_after"]==record["runner_sha256_before"]
                and record["AS_limits_after"]==[256*1024**2]*2
                and record["affinity_after"]==[2]
                and record["seconds_before_final_receipt"]<25)
    except BaseException as error:
        record["postflight_failure"]=dict(type=type(error).__name__,message=str(error))
        record["accepted"]=False
    usage=resource.getrusage(resource.RUSAGE_SELF)
    record["rusage"]=dict(user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
        maximum_rss_bytes=usage.ru_maxrss*1024)
    record["status"]="completed" if record["accepted"] else "failed"
    save()
    print(json.dumps({key:record.get(key) for key in (
        "request_id","execution_id","accepted","review_execution_id","review_check_count",
        "review_result_sha256","review_result_bytes","seconds_before_final_receipt")}),flush=True)
# Keep the non-extended outer SIGALRM armed through final writes and process exit.
raise SystemExit(0 if record["accepted"] else 2)
