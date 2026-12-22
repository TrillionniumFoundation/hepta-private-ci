"""Own exactly one bounded restricted-upper propagation; never retry."""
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

started = time.monotonic()
phase_start = time.process_time()
parser = argparse.ArgumentParser()
parser.add_argument("--protocol", required=True)
parser.add_argument("--protocol-sha256", required=True)
args = parser.parse_args()
raw = Path(args.protocol).read_bytes()
assert hashlib.sha256(raw).hexdigest() == args.protocol_sha256
p = json.loads(raw)
assert p["review_status"] == "APPROVED_FIXED_METHOD"
assert p["budget"] == {"cpu_seconds": 10, "wall_seconds": 20}
for key in ("source", "owner_source"):
    spec = p[key]
    content = Path(spec["path"]).read_bytes()
    assert len(content) == spec["bytes"] and hashlib.sha256(content).hexdigest() == spec["sha256"]
assert p["owner_source"]["path"] == str(Path(__file__).absolute())
out = Path(p["owner_output"])
out.mkdir(parents=True, exist_ok=False)
child_out = Path(p["output"])
assert not child_out.exists()
env = dict(os.environ)
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[key] = "1"
before = resource.getrusage(resource.RUSAGE_CHILDREN)
process = None
expired = False
try:
    with (out / "STDOUT.raw").open("xb") as stdout, (out / "STDERR.raw").open("xb") as stderr:
        remaining = 20 - (time.monotonic() - started)
        assert remaining > 0, "owner prevalidation exhausted its observed wall budget"
        process = subprocess.Popen(
            [sys.executable, p["source"]["path"], "--protocol", args.protocol,
             "--protocol-sha256", args.protocol_sha256],
            env=env, cwd=out, start_new_session=True, stdout=stdout, stderr=stderr,
        )
        try:
            process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            expired = True
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
finally:
    if process is not None and process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu = after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime
    result = {}
    parse_error = None
    result_path = child_out / "RESULT.json"
    if result_path.exists():
        try:
            result = json.loads(result_path.read_bytes())
        except Exception as error:
            parse_error = type(error).__name__ + ": " + str(error)
    cost_path = child_out / "COMPLETE_COST.json"
    cost_pin = None
    cost_parse_error = None
    if cost_path.is_file():
        try:
            cost_raw = cost_path.read_bytes()
            assert isinstance(json.loads(cost_raw), dict)
            cost_pin = {"path": str(cost_path), "bytes": len(cost_raw),
                        "sha256": hashlib.sha256(cost_raw).hexdigest()}
        except Exception as error:
            cost_parse_error = type(error).__name__ + ": " + str(error)
    failure = (child_out / "FAILURE.json").exists()
    phase_cpu = time.process_time() - phase_start
    own = resource.getrusage(resource.RUSAGE_SELF)
    owner_cpu = own.ru_utime + own.ru_stime
    wall = time.monotonic() - started
    identities = result.get("protocol_sha256") == args.protocol_sha256 and result.get("source") == p["source"]
    complete = (process is not None and process.returncode == 0 and not expired and not failure and
                parse_error is None and cost_pin is not None and cost_parse_error is None and identities and
                result.get("status") == "COMPLETE_RESTRICTED_UPPER_PROPAGATION_NO_FEASIBILITY_CLAIM" and
                child_cpu + owner_cpu <= 10 and wall <= 20)
    cost = {"status": "COMPLETE_WITHIN_BUDGET" if complete else "FAILED_OR_INCOMPLETE_NO_RETRY",
            "exit_code": process.returncode if process else None, "external_timeout": expired,
            "child_reaped": process is not None and process.poll() is not None,
            "failure_file_exists": failure, "result_status": result.get("status"), "parse_error": parse_error,
            "child_complete_cost": cost_pin, "complete_cost_parse_error": cost_parse_error,
            "result_protocol_and_source_match": identities, "source": p["source"],
            "protocol_sha256": args.protocol_sha256, "waited_child_CPU_seconds": child_cpu,
            "owner_CPU_seconds": owner_cpu, "owner_phase_CPU_seconds": phase_cpu,
            "owner_pre_phase_CPU_seconds": owner_cpu - phase_cpu,
            "combined_CPU_seconds": child_cpu + owner_cpu, "wall_seconds": wall,
            "child_maxrss_KiB": after.ru_maxrss, "no_automatic_restart": True,
            "cost_scope": "whole waited child plus total owner RUSAGE_SELF through final pre-receipt measurement; wall begins after owner imports and includes prevalidation; subsequent receipt assembly/write and owner exit excluded"}
    if result_path.exists():
        result_raw = result_path.read_bytes()
        cost["child_result"] = {"path": str(result_path), "bytes": len(result_raw),
                                "sha256": hashlib.sha256(result_raw).hexdigest()}
    with (out / "EXTERNAL_COST.json").open("x") as stream:
        json.dump(cost, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(cost, sort_keys=True), flush=True)
sys.exit(0 if complete else 1)
