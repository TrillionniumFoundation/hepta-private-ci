"""One frozen three-member qualification in a dedicated ROG OS process."""
import argparse
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retention_io import (copy_exact, decoded, encoded, identity, require, resources,
                          relative, write, collect, inclusive_capacity)

AS_BYTES = 17179869184
FILE_BYTES = 33554432
CAPS = {"files": 4096, "total_bytes": 536870912, "per_file_bytes": FILE_BYTES}


def snapshot_bundle(run, bundle):
    observed = {}
    for row in run["bundle_files"]:
        name = row["relative_path"]
        relative(name)
        if name in observed:
            raise ValueError("duplicate bundle file")
        observed[name] = require(bundle / name, {k: row[k] for k in ("bytes", "sha256")})
    return observed


def command(run, actual):
    repo = actual / "science_repo"
    entry = repo / run["scientific_entry_relative_path"]
    return [run["python_executable"], "-B", str(entry), "--mode", "full", "--repo", str(repo),
            "--source-freeze", str(actual / "transport/SOURCE_FREEZE_V1.json"),
            "--freeze-sha256", run["scientific_source_freeze"]["sha256"],
            "--inputs", str(actual / "private_inputs"),
            "--inputs-sha256", run["actual_input_manifest"]["sha256"],
            "--output", str(actual / "results")]


def prepare(run, bundle, actual):
    before = snapshot_bundle(run, bundle)
    for row in run["bundle_files"]:
        name = row["relative_path"]
        mode = 0o500 if name == "private_inputs/native/stochastic_finite_ndu_probe" else 0o600
        copy_exact(bundle / name, actual / name, before[name], mode)
    # Only frozen public metadata is parsed. Media, weights and native ELF remain bytes.
    m = decoded((actual / "private_inputs/ACTUAL_INPUTS.json").read_bytes())
    if m["science_execution_authorized"] is not True:
        raise ValueError("original selector input manifest history differs")
    return before


def run_supervisor(run, actual, record):
    entry_argv = command(run, actual)
    limited_argv = [run["python_executable"], "-B", str(actual / "transport/SCIENTIFIC_ENTRY.py"), *entry_argv]
    config = {"schema": "hepta.completion-supervisor-command.v1",
              "argv": limited_argv, "deadline_seconds": 300,
              "stdout": str(actual / "science.stdout.log"),
              "stderr": str(actual / "science.stderr.log")}
    write(actual / "SUPERVISOR_COMMAND.json", config)
    argv = [run["python_executable"], "-B", str(actual / "transport/baseline_setup_supervisor_v1.py"),
            "--config", str(actual / "SUPERVISOR_COMMAND.json"),
            "--receipt", str(actual / "SUPERVISION_RECEIPT.json")]
    record["supervisor_argv"] = argv
    record["scientific_argv"] = entry_argv
    record["limited_child_argv"] = limited_argv
    record["supervisor_launch_attempted"] = True
    record["scientific_started"] = None
    record["complete_tree_quiescent"] = False
    process = None
    try:
        # Direct file sinks exist before launch; no timeout can discard captured streams.
        with (actual / "supervisor.stdout.log").open("xb") as out:
            with (actual / "supervisor.stderr.log").open("xb") as err:
                process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                    start_new_session=True, cwd=str(actual), env=dict(os.environ))
                record["supervisor_pid"] = process.pid
                try:
                    record["supervisor_exit_code"] = process.wait(timeout=325)
                except subprocess.TimeoutExpired:
                    record["supervisor_host_timeout"] = True
                    process.send_signal(signal.SIGTERM)
                    try:
                        record["supervisor_exit_code"] = process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        record["cleanup_confirmation_missing"] = True
                        raise
    except BaseException:
        # A surviving supervisor continues cleanup. No result/artifact reads follow.
        if process is not None and process.poll() is None:
            try:
                process.send_signal(signal.SIGTERM)
                process.wait(timeout=10)
            except BaseException:
                record["cleanup_confirmation_missing"] = True
        raise
    receipt_path = actual / "SUPERVISION_RECEIPT.json"
    receipt_pin = identity(receipt_path, 65536)
    supervision = decoded(receipt_path.read_bytes())
    record["supervision_receipt"] = receipt_pin
    record["scientific_started"] = (True if type(supervision.get("scientific_leader_pid")) is int else None)
    record["scientific_exit_code"] = supervision.get("scientific_exit_code")
    record["complete_tree_quiescent"] = supervision.get("complete_tree_quiescent") is True
    if not record["complete_tree_quiescent"]:
        raise RuntimeError("ECHILD not proved; artifact I/O prohibited")
    return supervision


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--run-sha256", required=True)
    args = parser.parse_args()
    began = time.perf_counter()
    os.umask(0o077)
    run_path = Path(args.run).resolve(strict=True)
    run_pin = identity(run_path, 1048576)
    if run_pin["sha256"] != args.run_sha256:
        raise ValueError("external final RUN identity")
    run = decoded(run_path.read_bytes())
    if (run["schema"] != "hepta.copy-three-actual-run.v1"
            or run["external_root_final_run_gate_required"] is not True
            or run["execution_route"] != "rog" or run["retention_caps"] != CAPS
            or run["scientific_tree_seconds"] != 300 or run["outer_seconds"] != 360):
        raise ValueError("exact authorized ROG contract required")
    bundle = Path(run["bundle_directory"]).resolve(strict=True)
    if Path(__file__).resolve() != (bundle / "transport/RUN_THREE.py").resolve(strict=True):
        raise ValueError("execute the exact frozen bundle driver")
    actual = Path(run["actual_directory"])
    if actual.exists():
        raise FileExistsError("one fresh actual directory; reconcile instead of retry")
    actual.mkdir(mode=0o700)
    record = {"schema": "hepta.copy-three-transport-receipt.v1", "run_freeze": run_pin,
              "route": "rog", "automatic_science_retry": False,
              "input_authorization_scope": "unchanged prior selector history; current permission is external root gate",
              "supervisor_launch_attempted": False, "scientific_started": False,
              "complete_tree_quiescent": True, "artifact_collection": False,
              "scientific_passed": False, "execution_complete": False,
              "retention_caps": CAPS, "phase_seconds": {}, "errors": []}
    before = None
    try:
        affinity = sorted(os.sched_getaffinity(0))
        if not affinity:
            raise ValueError("no available CPU")
        os.sched_setaffinity(0, {affinity[0]})
        resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
        for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            os.environ[key] = "1"
        os.environ.update(CUDA_VISIBLE_DEVICES="", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
        record["resources_before"] = resources()
        phase = time.perf_counter()
        before = prepare(run, bundle, actual)
        copy_exact(run_path, actual / "RUN_FREEZE.json", run_pin)
        write(actual / "PREPARATION_RECEIPT.json", {"bundle_before": before, "input_values_decoded": False,
            "source_imports": False, "scientific_started": False, "resources": record["resources_before"]})
        record["phase_seconds"]["preparation"] = time.perf_counter() - phase
        phase = time.perf_counter()
        supervision = run_supervisor(run, actual, record)
        record["phase_seconds"]["supervision_and_cleanup"] = time.perf_counter() - phase
        record["supervision_passed"] = supervision.get("passed") is True
        record["resources_after"] = resources()
        # Every read below happens after owned-tree ECHILD, including unchanged inputs.
        record["bundle_after"] = snapshot_bundle(run, bundle)
        record["bundle_unchanged"] = record["bundle_after"] == before
        for row in run["bundle_files"]:
            require(actual / row["relative_path"], {k: row[k] for k in ("bytes", "sha256")})
        record["sources_and_inputs_unchanged"] = True
        q_path = actual / "results/QUALIFICATION.json"
        if q_path.is_file():
            record["qualification"] = identity(q_path, 4 * 1024 * 1024)
            q = decoded(q_path.read_bytes())
            record["qualification_passed"] = q.get("passed") is True
            record["execution_complete"] = q.get("execution_complete") is True
            record["gates"] = q.get("gates")
        record["scientific_passed"] = (record["scientific_exit_code"] == 0 and record["supervisor_exit_code"] == 0
            and record["supervision_passed"] and record.get("qualification_passed") is True
            and record["sources_and_inputs_unchanged"] and record["bundle_unchanged"])
    except BaseException as error:
        record["errors"].append({"type": type(error).__name__, "message": str(error)[:2048],
                                 "traceback": traceback.format_exc(limit=16)[-16384:]})
        record["scientific_passed"] = False
    if not record["complete_tree_quiescent"]:
        record["driver_seconds_until_failure_record"] = time.perf_counter() - began
        write(actual / "TRANSPORT_FAILED_UNQUIESCENT.json", record)
        print(encoded({"passed": False, "scientific_started": record["scientific_started"],
                       "complete_tree_quiescent": False, "artifact_collection": False}).decode(), end="")
        return 1
    try:
        phase = time.perf_counter()
        manifest, manifest_pin = collect(actual, bundle, run["public_paths"], CAPS)
        record["artifact_collection"] = True
        record["retention_manifest"] = manifest_pin
        record["phase_seconds"]["retention_and_public_copy"] = time.perf_counter() - phase
        record["driver_seconds_until_receipt"] = time.perf_counter() - began
        record["full_outer_wall_is_in_separate_H_receipt"] = True
        receipt_pin = write(actual / "RUN_RECEIPT.json", record)
        capacity, capacity_pin = inclusive_capacity(actual, bundle, CAPS)
        passed = record["scientific_passed"] and capacity["passed"] and not record["errors"]
        print(encoded({"passed": passed, "scientific_passed": record["scientific_passed"],
            "scientific_exit_code": record.get("scientific_exit_code"),
            "complete_tree_quiescent": True, "artifact_collection": True,
            "run_receipt": receipt_pin, "inclusive_capacity": capacity_pin,
            "delivery_capacity_passed": capacity["passed"],
            "driver_seconds_including_capacity": time.perf_counter() - began}).decode(), end="")
        return 0 if passed else 1
    except BaseException as error:
        write(actual / "RETENTION_FAILURE.json", {"type": type(error).__name__, "message": str(error)[:2048],
            "traceback": traceback.format_exc(limit=16)[-16384:], "originals_deleted": False,
            "scientific_passed": record["scientific_passed"], "automatic_science_retry": False})
        raise


if __name__ == "__main__":
    raise SystemExit(main())
