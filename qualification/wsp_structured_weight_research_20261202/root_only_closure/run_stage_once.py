"""External waited owner for one fixed produce OR validate stage; no model math."""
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


def need(ok, why):
    if not ok:
        raise ValueError(why)


def checked(spec):
    raw = Path(spec["path"]).read_bytes()
    need(len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == spec["sha256"], "complete file pin")


ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=("produce", "validate"))
ap.add_argument("--protocol", required=True)
ap.add_argument("--protocol-sha256", required=True)
a = ap.parse_args()
raw = Path(a.protocol).read_bytes()
need(hashlib.sha256(raw).hexdigest() == a.protocol_sha256, "complete stage protocol pin")
p = json.loads(raw)
need(p["review_status"] == "APPROVED_FIXED_METHOD", "complete method must first be approved")
checked(p["source"])
checked(p["owner_source"])
need(str(Path(__file__).absolute()) == p["owner_source"]["path"], "exact owner source identity")
paths = p["execution_paths"][a.mode]
out = Path(paths["owner_output"])
out.mkdir(parents=True, exist_ok=False)
child_out = Path(paths["child_output"])
need(not child_out.exists(), "one create-only scientific stage, never replace or resume")
limits = p["budgets"][a.mode]
need(limits == {"cpu_seconds": 10 if a.mode == "produce" else 30, "wall_seconds": 60}, "fixed separate stage resource limits")
env = dict(os.environ)
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[key] = "1"
started, self_cpu = time.monotonic(), time.process_time()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
process, expired = None, False
try:
    with (out/"STDOUT.raw").open("xb") as stdout, (out/"STDERR.raw").open("xb") as stderr:
        process = subprocess.Popen([sys.executable, p["source"]["path"], a.mode,
            "--protocol", a.protocol, "--protocol-sha256", a.protocol_sha256,
            "--output", str(child_out)], env=env, cwd=out, start_new_session=True,
            stdout=stdout, stderr=stderr)
        try:
            process.wait(timeout=limits["wall_seconds"])
        except subprocess.TimeoutExpired:
            expired = True
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
finally:
    if process is not None and process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    receipt = child_out/"RESULT.json"
    result, parse_error = {}, None
    if receipt.exists():
        try:
            result = json.loads(receipt.read_bytes())
        except Exception as error:
            parse_error = type(error).__name__ + ": " + str(error)
    failure = (child_out/"FAILURE.json").exists()
    own_cpu = time.process_time()-self_cpu
    wall = time.monotonic()-started
    expected = ("ONE_FIXED_QP_PROPOSAL_REQUIRES_EXACT_VALIDATION" if a.mode == "produce" else
                "PASS_ALL16_ROOT_U_EXACT_NO_OFFPATH_SAFETY_CLAIM")
    complete = (process is not None and process.returncode == 0 and not expired and
                not failure and parse_error is None and result.get("status") == expected and
                child_cpu+own_cpu <= limits["cpu_seconds"] and wall <= limits["wall_seconds"])
    summary = {"mode": a.mode, "protocol_sha256": a.protocol_sha256,
        "child_source": p["source"], "owner_source": p["owner_source"],
        "status": "COMPLETE_STAGE_WITHIN_BUDGET" if complete else "FAILED_OR_INCOMPLETE_NO_RETRY",
        "result_status": result.get("status"), "failure_file_exists": failure,
        "result_parse_error": parse_error,
        "exit_code": process.returncode if process else None, "external_wall_timeout": expired,
        "child_reaped": process is not None and process.poll() is not None,
        "waited_child_CPU_seconds": child_cpu, "owner_CPU_seconds": own_cpu,
        "combined_CPU_seconds": child_cpu+own_cpu, "wall_seconds": wall,
        "child_maxrss_KiB": after.ru_maxrss,
        "cost_scope": "complete waited child including all serialization; owner measured through receipt construction before its own final write",
        "no_automatic_restart": True}
    if receipt.exists():
        value = receipt.read_bytes()
        summary["child_result"] = {"path": str(receipt), "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    with (out/"EXTERNAL_COST.json").open("x") as f:
        json.dump(summary, f, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps(summary, sort_keys=True, allow_nan=False), flush=True)
sys.exit(0 if complete else 1)
