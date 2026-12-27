"""Run the unchanged frozen B49 worker exactly once under the local venue amendment."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
KEY = "wsp601614-protected2271-adam-b49-20261220-v1"
PROTOCOL_SHA = "52b11cd3c961a3da2c2acf40e666dc81b236dd4098a063a78163883f49265ac4"
WORKER_SHA = "923d0484b2de14205d50b8d443edd3f609c42c0a18239e2df8433e931afea669"


def utc():
    return datetime.now(timezone.utc).isoformat()


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exclusive_json(path, data):
    with path.open("x") as handle:
        json.dump(data, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def main():
    parent_cpu0, wall0 = time.process_time(), time.monotonic()
    amendment_path = ROOT / "LOCAL_VENUE_AMENDMENT.json"
    amendment = json.loads(amendment_path.read_text())
    assert amendment["scientific_key"] == KEY
    assert amendment["root_admission_recorded"] is True
    assert amendment["maximum_scientific_executions_all_venues"] == 1
    assert amendment["automatic_retry"] is False
    assert amendment["worker_sha256"] == WORKER_SHA
    assert amendment["protocol_sha256"] == PROTOCOL_SHA
    assert amendment["local_wrapper_sha256"] == pin(Path(__file__).resolve())["sha256"]
    for expected in amendment["review_evidence_pins"]:
        assert pin(ROOT / expected["path"]) == expected
    assert json.loads((ROOT / "LOCAL_ENVIRONMENT_PREFLIGHT.json").read_text())["passed"] is True
    assert json.loads((ROOT / "INDEPENDENT_NUMERIC_REVIEW.json").read_text())["passed"] is True
    inputs = ROOT / "private_preparation/inputs16"
    protocol_path = inputs / "PROTOCOL_FROZEN.json"
    protocol = json.loads(protocol_path.read_text())
    assert pin(protocol_path)["sha256"] == PROTOCOL_SHA
    worker = inputs / protocol["worker"]["name"]
    assert pin(worker)["sha256"] == WORKER_SHA
    expected_items = list(protocol["files"].values()) + [protocol[k] for k in ("worker", "source_bundle", "method")]
    expected_names = {x["name"] for x in expected_items} | {"PROTOCOL_FROZEN.json"}
    assert {x.name for x in inputs.iterdir()} == expected_names and len(expected_names) == 16
    for item in expected_items:
        item_path = inputs / item["name"]
        actual = pin(item_path)
        assert actual["bytes"] == item["bytes"] and actual["sha256"] == item["sha256"]
        assert item_path.is_file() and not item_path.is_symlink() and item_path.stat().st_nlink == 1
    inputs_before = [pin(p) for p in sorted(inputs.iterdir())]
    python = Path(amendment["python_executable"])
    assert python.resolve() == Path(sys.executable).resolve()
    cpu = amendment["affinity_cpu"]
    assert cpu in os.sched_getaffinity(0)
    out = ROOT / "execution_local"
    assert not out.exists()
    claim = {"schema": "hepta.b49-single-execution-claim.v1", "scientific_key": KEY,
             "claimed_at_utc": utc(), "venue": "local_bounded_CPU", "maximum_executions": 1,
             "automatic_retry": False, "amendment": pin(amendment_path),
             "worker": pin(worker), "protocol": pin(protocol_path),
             "prior_execution_search_scope": amendment["prior_execution_search_scope"],
             "child_not_yet_launched": True}
    exclusive_json(ROOT / "SCIENTIFIC_EXECUTION_CLAIM.json", claim)
    out.mkdir()
    scientific = out / "scientific"
    scientific.mkdir()
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        env[name] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def child_limits():
        os.sched_setaffinity(0, {cpu})
        os.setpriority(os.PRIO_PROCESS, 0, 15)
        for key, value in ((resource.RLIMIT_CPU, (45, 46)), (resource.RLIMIT_AS, (1073741824, 1073741824)),
                           (resource.RLIMIT_FSIZE, (4194304, 4194304)), (resource.RLIMIT_NOFILE, (64, 64)),
                           (resource.RLIMIT_CORE, (0, 0))):
            resource.setrlimit(key, value)

    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    started, scientific_wall0 = utc(), time.monotonic()
    timeout = False
    launch_error = None
    returncode = None
    try:
        with (out / "stdout.jsonl").open("xb") as stdout, (out / "stderr.txt").open("xb") as stderr:
            process = subprocess.Popen([str(python), str(worker), str(protocol_path), PROTOCOL_SHA],
                                       cwd=scientific, env=env, stdout=stdout, stderr=stderr,
                                       preexec_fn=child_limits)
            exclusive_json(out / "PROCESS_LAUNCHED.json", {"pid": process.pid, "started_at_utc": started,
                           "scientific_key": KEY, "timeout_seconds": 60, "automatic_retry": False})
            try:
                returncode = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                timeout = True
                process.kill()
                returncode = process.wait()
    except Exception as error:
        launch_error = {"type": type(error).__name__, "message": str(error)}
    ended = utc()
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    result_path = scientific / "RESULT.json"
    result = json.loads(result_path.read_text()) if result_path.is_file() else None
    inputs_after = [pin(p) for p in sorted(inputs.iterdir())]
    outputs = [pin(p) for p in sorted(out.rglob("*")) if p.is_file()]
    receipt = {"schema": "hepta.b49-local-execution-receipt.v1", "scientific_key": KEY,
               "venue": "local_bounded_CPU", "cloud_execution_claimed": False,
               "started_at_utc": started, "ended_at_utc": ended,
               "returncode": returncode, "timed_out": timeout, "launch_error": launch_error,
               "scientific_child_wall_seconds": time.monotonic() - scientific_wall0,
               "scientific_child_user_CPU_seconds": child1.ru_utime - child0.ru_utime,
               "scientific_child_system_CPU_seconds": child1.ru_stime - child0.ru_stime,
               "scientific_child_maxrss_KiB": child1.ru_maxrss,
               "wrapper_CPU_seconds": time.process_time() - parent_cpu0,
               "wrapper_inclusive_wall_seconds": time.monotonic() - wall0,
               "wrapper_cost_excludes_preexecution_review_and_environment_checks": True,
               "inputs_unchanged": inputs_before == inputs_after,
               "inputs_before": inputs_before, "inputs_after": inputs_after, "output_pins": outputs,
               "amendment": pin(amendment_path), "claim": pin(ROOT / "SCIENTIFIC_EXECUTION_CLAIM.json"),
               "scientific_completed": result.get("scientific_completed") if result else False,
               "training_completed": result.get("training_completed") if result else False,
               "scientific_status": result.get("status") if result else None,
               "counts": result.get("counts") if result else None,
               "automatic_retry": False, "executions_consumed": 1,
               "failed_candidate_promoted": False, "live_checkpoint_touched": False,
               "Fresh6_read": False, "all_evaluation_rows_historically_exposed": True}
    exclusive_json(ROOT / "LOCAL_RUN_RECEIPT.json", receipt)
    print(json.dumps({k: receipt[k] for k in ("returncode", "timed_out", "scientific_completed", "training_completed",
                                            "scientific_status", "inputs_unchanged", "counts")}, sort_keys=True))
    return 0 if returncode == 0 and receipt["inputs_unchanged"] else 2


if __name__ == "__main__":
    sys.exit(main())
