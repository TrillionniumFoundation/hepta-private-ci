"""Require independent review, then claim and launch this new key once."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEY = "wsp601614-b49-adam-f32box-repair-20261221-v1"


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path.relative_to(ROOT)), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False); f.write("\n")
        f.flush(); os.fsync(f.fileno())


def main():
    cpu0, wall0 = time.process_time(), time.monotonic()
    protocol_path = HERE / "PROTOCOL_FROZEN.json"
    protocol_pin = pin(protocol_path)
    p = json.loads(protocol_path.read_text())
    review_path = HERE / "INDEPENDENT_REVIEW.json"
    review = json.loads(review_path.read_text())
    assert p["scientific_key"] == KEY and p["root_conditional_execution_authorization"] is True
    assert review["status"] == "PASS" and review["scientific_key"] == KEY
    assert review["protocol_sha256"] == protocol_pin["sha256"]
    for role, item in p["pins"].items():
        assert pin(ROOT / item["path"]) == item, role
    assert pin(Path(__file__).resolve()) == p["pins"]["launcher"]
    assert review["worker_sha256"] == p["pins"]["worker"]["sha256"]
    assert review["helper_sha256"] == p["pins"]["projection_helper"]["sha256"]
    assert review["launcher_sha256"] == p["pins"]["launcher"]["sha256"]
    assert json.loads((HERE / "SYNTHETIC_REVIEW.json").read_text())["passed"] is True
    assert p["automatic_retry"] is False and p["maximum_new_executions"] == 1
    original_inputs = ROOT / "private_preparation/inputs16"
    inputs_before = [pin(x) for x in sorted(original_inputs.iterdir())]
    assert len(inputs_before) == 16
    out = HERE / "execution"
    assert not out.exists()
    cpu = p["local_venue"]["affinity_cpu"]
    assert cpu in os.sched_getaffinity(0)
    save(HERE / "SCIENTIFIC_EXECUTION_CLAIM.json", {"scientific_key": KEY,
         "claimed_at_utc": datetime.now(timezone.utc).isoformat(), "protocol": protocol_pin,
         "independent_review": pin(review_path), "maximum_new_executions": 1,
         "second_candidate_method": True, "automatic_retry": False})
    out.mkdir(); scientific = out / "scientific"; scientific.mkdir()
    env = os.environ.copy()
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
        env[name] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def limits():
        os.sched_setaffinity(0, {cpu}); os.setpriority(os.PRIO_PROCESS, 0, 15)
        for k, v in ((resource.RLIMIT_CPU,(45,46)), (resource.RLIMIT_AS,(1073741824,1073741824)),
                     (resource.RLIMIT_FSIZE,(4194304,4194304)), (resource.RLIMIT_NOFILE,(64,64)),
                     (resource.RLIMIT_CORE,(0,0))):
            resource.setrlimit(k,v)

    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = datetime.now(timezone.utc).isoformat(); child_wall0 = time.monotonic()
    returncode, timed_out, launch_error = None, False, None
    try:
        with (out / "stdout.jsonl").open("xb") as stdout, (out / "stderr.txt").open("xb") as stderr:
            process = subprocess.Popen([sys.executable, str(ROOT/p["pins"]["worker"]["path"]),
                         str(protocol_path), protocol_pin["sha256"]], cwd=scientific,
                         env=env, stdout=stdout, stderr=stderr, preexec_fn=limits)
            save(out / "PROCESS_LAUNCHED.json", {"pid": process.pid, "started_at_utc": started,
                 "scientific_key": KEY, "timeout_seconds": 60, "automatic_retry": False})
            try:
                returncode = process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                timed_out = True; process.kill(); returncode = process.wait()
    except Exception as error:
        launch_error = {"type": type(error).__name__, "message": str(error)}
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    inputs_after = [pin(x) for x in sorted(original_inputs.iterdir())]
    pinned_inputs_unchanged = all(pin(ROOT / item["path"]) == item for item in p["pins"].values())
    result_path = scientific / "RESULT.json"
    result = json.loads(result_path.read_text()) if result_path.is_file() else {}
    receipt = {"schema": "hepta.b49-storage-repair-local-receipt.v1", "scientific_key": KEY,
        "started_at_utc": started, "ended_at_utc": datetime.now(timezone.utc).isoformat(),
        "returncode": returncode, "timed_out": timed_out, "launch_error": launch_error,
        "scientific_child_user_CPU_seconds": child1.ru_utime-child0.ru_utime,
        "scientific_child_system_CPU_seconds": child1.ru_stime-child0.ru_stime,
        "scientific_child_wall_seconds": time.monotonic()-child_wall0,
        "scientific_child_maxrss_KiB": child1.ru_maxrss,
        "wrapper_CPU_seconds": time.process_time()-cpu0,
        "wrapper_inclusive_wall_seconds": time.monotonic()-wall0,
        "original_16_inputs_unchanged": inputs_before==inputs_after,
        "pinned_inputs_unchanged": pinned_inputs_unchanged,
        "inputs_before": inputs_before, "inputs_after": inputs_after,
        "output_pins": [pin(x) for x in sorted(out.rglob("*")) if x.is_file()],
        "protocol": protocol_pin, "independent_review": pin(review_path),
        "scientific_completed": result.get("scientific_completed",False),
        "scientific_status": result.get("status"), "automatic_retry": False,
        "original_failed_candidate_retained": True, "original_key_actual_heads": 0,
        "cloud_execution_claimed": False, "live_checkpoint_touched": False, "Fresh6_read": False}
    save(HERE / "LOCAL_RUN_RECEIPT.json", receipt)
    print(json.dumps({k:receipt[k] for k in ("returncode","timed_out","scientific_completed","scientific_status",
                     "original_16_inputs_unchanged","pinned_inputs_unchanged")},sort_keys=True))
    return 0 if returncode==0 and inputs_before==inputs_after and pinned_inputs_unchanged else 2


if __name__ == "__main__":
    sys.exit(main())
