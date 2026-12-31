"""Run the frozen nine-arm protocol and seal candidates before confirmation."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback


PROTOCOL_SHA256 = "3dbf84851d8437f6a6cdcfbd39bbd55c2ad0824154e4f240c761b7fed777a4f8"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def elapsed(start):
    return {"wall_seconds": time.perf_counter() - start[0], "worker_cpu_seconds": time.process_time() - start[1]}


def clocks():
    return time.perf_counter(), time.process_time()


def owned_child(argv, log_path, timeout):
    start = time.perf_counter()
    with Path(log_path).open("wb") as log:
        process = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT,
                                   env=os.environ.copy(), start_new_session=True)
        timed_out = False
        while True:
            pid, status, usage = os.wait4(process.pid, os.WNOHANG)
            if pid:
                break
            if time.perf_counter() - start > timeout:
                os.killpg(process.pid, signal.SIGKILL)
                pid, status, usage = os.wait4(process.pid, 0)
                timed_out = True
                break
            time.sleep(.005)
    process.returncode = os.waitstatus_to_exitcode(status)
    return {"argv": argv, "exit_code": process.returncode, "timed_out": timed_out,
            "complete_child_wall_seconds": time.perf_counter() - start,
            "owned_child_user_cpu_seconds": usage.ru_utime,
            "owned_child_system_cpu_seconds": usage.ru_stime,
            "owned_child_peak_rss_kib": usage.ru_maxrss,
            "measurement_scope": "Linux wait4-owned complete child CPU/RSS; wall includes Popen and <=5ms completion polling granularity."}


def worker(args, protocol):
    begin = clocks()
    import importlib.metadata
    import numpy as np
    import scipy
    from align_methods import fit_arm, load_fit, metrics
    imported = elapsed(begin)
    start = clocks()
    x, labels, prior, cached, saved, blobs = load_fit(
        args.reference, args.archive, args.cached, protocol)
    inputs = elapsed(start)
    start = clocks()
    weights, method = fit_arm(args.worker, x, labels, prior, cached, protocol)
    update = elapsed(start)
    assert weights.shape == (9, 10) and np.isfinite(weights).all()
    start = clocks()
    results = {}
    for role, select in [("fit_all", slice(None)), ("old_training_prefix", slice(0, 128)),
                         ("new_training_suffix", slice(128, None))]:
        results[role] = metrics(x[select], labels[select], weights, prior)[0]
    candidate = blobs["initializer"][:608] + weights.astype("<f8").tobytes()
    assert candidate[:608] == blobs["initializer"][:608] and len(candidate) == 1328
    (args.out / "CANDIDATE.f64le").write_bytes(candidate)
    np.savez(args.out / "WEIGHTS.npz", weights=weights, original_prior=prior)
    verification = elapsed(start)
    result = {
        "arm": args.worker, "created_utc": now(), "status": "completed",
        "eligible": bool(method["eligible"]), "method": method, "metrics": results,
        "timing": {"imports": imported, "load_and_identity_validation": inputs,
                   "target_update_solver_and_solver_verification": update,
                   "train_metrics_and_artifact_write": verification, "worker_until_receipt": elapsed(begin)},
        "environment": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                        "autograd": importlib.metadata.version("autograd")},
        "protocol_sha256": sha(args.protocol), "script_sha256": sha(__file__),
        "methods_sha256": sha(Path(__file__).with_name("align_methods.py")),
        "candidate_sha256": sha(args.out / "CANDIDATE.f64le"),
        "weights_npz_sha256": sha(args.out / "WEIGHTS.npz"),
        "frozen_body_prefix_sha256": hashlib.sha256(candidate[:608]).hexdigest(),
        "fit_row_ids": saved["ids"], "development_read": False, "official_test_read": False,
        "body_forwards": 0, "body_backwards": 0,
    }
    save(args.out / "RESULT.json", result)
    print(json.dumps({"arm": args.worker, "eligible": result["eligible"], "fit": results["fit_all"]}))


def driver(args, protocol):
    if args.out.exists():
        raise FileExistsError("Use a fresh run directory; original outcomes cannot be overwritten")
    args.out.mkdir(parents=True)
    (args.out / "PROTOCOL.json").write_bytes(args.protocol.read_bytes())
    sources = {name: sha(Path(__file__).with_name(name)) for name in ["run_alignment.py", "align_methods.py"]}
    save(args.out / "RUN_START.json", {"started_utc": now(), "protocol_sha256": sha(args.protocol),
                                      "source_sha256": sources, "official_test_accessed": False})
    records = []
    for item in protocol["arms_in_execution_order"]:
        name = item["name"]
        destination = args.out / name
        destination.mkdir()
        argv = [sys.executable, str(Path(__file__).resolve()), "--worker", name,
                "--reference", str(args.reference), "--archive", str(args.archive),
                "--cached", str(args.cached), "--protocol", str(args.protocol), "--out", str(destination)]
        receipt = owned_child(argv, destination / "process.log", protocol["budget"]["per_arm_process_wall_seconds"])
        save(destination / "PROCESS_RECEIPT.json", receipt)
        result_path = destination / "RESULT.json"
        result = json.loads(result_path.read_text()) if result_path.exists() else {
            "arm": name, "eligible": False, "status": "timeout_or_failure_without_complete_result"}
        result["process"] = receipt
        result["eligible"] = bool(result.get("eligible") and receipt["exit_code"] == 0 and not receipt["timed_out"])
        records.append(result)
        print(json.dumps({"arm": name, "exit_code": receipt["exit_code"], "eligible": result["eligible"]}), flush=True)
    assert sources == {name: sha(Path(__file__).with_name(name)) for name in sources}
    assert sha(args.archive) == protocol["original_archive_sha256"]
    assert sha(args.cached) == protocol["cached_batch_npz_sha256"]
    save(args.out / "TRAINING_RESULTS.json", records)
    seal = {"schema": "hepta.research.readout-candidate-seal.v1", "sealed_utc": now(),
            "protocol_sha256": sha(args.protocol), "source_sha256": sources,
            "official_test_accessed": False, "development_decoded_for_new_candidates": False,
            "primary_candidate": protocol["selection"]["primary_candidate"],
            "arms": [{key: record.get(key) for key in ["arm", "eligible", "status", "candidate_sha256", "weights_npz_sha256"]}
                     for record in records],
            "original_archive_sha256": sha(args.archive), "cached_reference_sha256": sha(args.cached),
            "selection_rule": protocol["selection"]}
    save(args.out / "CANDIDATE_SEAL.json", seal)
    print(json.dumps({"candidate_seal_sha256": sha(args.out / "CANDIDATE_SEAL.json"),
                      "sealed_utc": seal["sealed_utc"], "arms": seal["arms"]}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--cached", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--worker")
    args = parser.parse_args()
    assert sha(args.protocol) == PROTOCOL_SHA256
    protocol = json.loads(args.protocol.read_text())
    for name in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
        os.environ[name] = "1"
    try:
        if args.worker:
            worker(args, protocol)
        else:
            driver(args, protocol)
    except Exception as error:
        if args.worker and args.out.exists():
            save(args.out / "RESULT.json", {"arm": args.worker, "eligible": False, "status": "exception",
                                           "error_type": type(error).__name__, "error": str(error),
                                           "traceback": traceback.format_exc(), "created_utc": now()})
        raise


if __name__ == "__main__":
    main()
