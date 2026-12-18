"""Parent-supervised recovery of one fixed public wheel; no dependency installation."""
import time
START = time.monotonic()
DEADLINE = START + 1800.0
COMMAND_DEADLINE = START + 1740.0

import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
import types

MIB = 1024 ** 2
COMMON_SHA = "b8584781a91e088e9f882a6a57f2368afb590d3dfcae205d79699b8fcd80bc5c"
WORKER_SHA = "83e376c573c08d19960ce7b6ca761427a61b3e42c797e39bd8c81b3d9345ea90"
FAILURE_SHA = "3079f23761b67bae0fc37cd74d19b62b6a8cab824686e93c3133135a1b6299b8"
NAME = "torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
PREFIX_BYTES = 140232704
PREFIX_SHA = "2721ddf3ca010325779111eaa78c625f05b44a654246a8448a75947d559ba7cd"
FINAL_BYTES = 196253677
FINAL_SHA = "5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f"
OLD_JOB = "1a286569b8f-774e-3715"
OLD_DIGEST = "5cb1bdd4bb7ee18ae1af62e620667d5bb67f833e8a84f175dd864059d3ff4107"
OBSERVATIONS = {
    "v1_timeout_status.json": (732, "0f8efda74a12287561457b44c452b39dc7d3d3946c73202246aed1837a332a3d"),
    "v1_partial_file_info.json": (547, "b1ae46f523bb11ad7929fa8d3bb07452509fe06e0198a7e06da8d5e117de5a16"),
    "v1_original_launch.json": (1100, "960151e9c62f0b4bf8f013c0e99fd908fabd40c947b8d77e8a817986858b6264"),
}
LOADER = """import hashlib, sys
from pathlib import Path
p = Path(sys.argv[1])
raw = p.read_bytes()
if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
    raise ValueError("Frozen worker bytes")
sys.argv = [str(p)] + sys.argv[3:]
exec(compile(raw, str(p), "exec"), {"__name__": "__main__", "__file__": str(p), "__admitted_raw__": raw})
"""


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            info.st_nlink, stat.S_IMODE(info.st_mode), info.st_uid)


def stable_file(path, size):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_size != size or info.st_nlink != 1
            or info.st_uid != os.getuid() or path.resolve() != path):
        raise ValueError("Stable ordinary owned file required")
    return signature(info)


def final_hash(path, size, expected):
    before, total, digest = stable_file(path, size), 0, hashlib.sha256()
    with path.open("rb") as handle:
        if signature(os.fstat(handle.fileno())) != before:
            raise ValueError("File changed before parent hash")
        while True:
            if time.monotonic() >= DEADLINE:
                raise TimeoutError("Parent final hash deadline")
            block = handle.read(64 * 1024)
            if not block:
                break
            total += len(block)
            if total > size:
                raise ValueError("Parent hash bound")
            digest.update(block)
        if signature(os.fstat(handle.fileno())) != before:
            raise ValueError("File changed during parent hash")
    if stable_file(path, size) != before or total != size or digest.hexdigest() != expected:
        raise ValueError("Parent independent file hash")
    return {"path": str(path), "bytes": total, "sha256": digest.hexdigest()}


def publish(R, folder, report, monitored):
    cap = 512 * 1024
    report.update(elapsed_before_receipt_seconds=time.monotonic() - START,
                  process_cpu_seconds=time.process_time(),
                  parent_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                  children_peak_rss_bytes=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024)
    report["final_output_bytes_before_receipt"] = R.tree_bytes([folder])
    report["final_preparation_bytes_before_receipt"] = R.tree_bytes(monitored)
    within = (report["final_output_bytes_before_receipt"] + 2 * cap <= 256 * MIB
              and report["final_preparation_bytes_before_receipt"] + 2 * cap <= R.DISK_CAP)
    report["complete"] = bool(report.get("complete")) and within and time.monotonic() <= DEADLINE
    report["final_publication_budget_admitted"] = within
    target = folder / "receipt.json"
    raw = R.json_bytes(report)
    R.new_bytes(target, raw, cap=cap)
    print(json.dumps({"complete": report["complete"], "receipt": str(target),
                      "receipt_identity_before_final_deadline_check": R.identity(raw)}), flush=True)
    over = R.tree_bytes([folder]) > 256 * MIB or R.tree_bytes(monitored) > R.DISK_CAP
    late = time.monotonic() > DEADLINE
    if late or over:
        report.update(complete=False, late_publication=late, final_publication_budget_exceeded=over)
        failed = folder / ".failed_receipt.json"
        R.new_bytes(failed, R.json_bytes(report), cap=cap)
        os.replace(failed, target)
    return 0 if report["complete"] else 4


def main():
    source_dir = Path(__file__).resolve().parent
    common_raw = (source_dir / "preparation_runtime.py").read_bytes()
    if len(common_raw) > 32768 or hashlib.sha256(common_raw).hexdigest() != COMMON_SHA:
        raise ValueError("Frozen preparation runtime")
    R = types.ModuleType("preparation_runtime")
    exec(compile(common_raw, "preparation_runtime.py", "exec"), R.__dict__)
    source_raw = R.read(__file__, cap=65536)
    os.umask(0o077)
    R.directory(R.ROOT)
    folder = R.ROOT / "torch_wheel_recovery_v2"
    folder.mkdir(mode=0o700)
    prefix = R.ROOT / "torch_wheel_recovery_v1" / (NAME + ".partial")
    monitored = [folder, R.ROOT / "torch_wheel_recovery_v1", R.ROOT / "dependencies_plan",
                 R.ROOT / "dependencies_install", R.ROOT / "venv"]
    report = {"schema": "muni-desktop-fixed-torch-wheel-supervised-v2", "complete": False,
              "source": R.identity(source_raw), "runtime": R.identity(common_raw),
              "commands": [], "errors": [], "network_workers_launched": 0,
              "whole_seconds": 1800, "network_command_deadline_seconds": 1740,
              "publication_reserve_seconds": 60, "cleanup_seconds": 2,
              "observed_output_cap_bytes": 256 * MIB, "observed_preparation_cap_bytes": R.DISK_CAP,
              "expected_complete_sha256": FINAL_SHA, "expected_complete_bytes": FINAL_BYTES,
              "max_logical_range_attempts": 30, "max_transport_resumptions": 3,
              "original_prefix_unchanged": False, "old_self_receipt_required": False,
              "old_self_receipt_status": "Not acquired; external original H observations are used",
              "venv_creations": 0, "pip_invocations": 0, "model_forwards": 0}
    admitted, snapshots, snapshot = {}, {}, None
    try:
        if not sys.flags.isolated or sys.flags.optimize or sys.platform != "linux":
            raise RuntimeError("Linux -I, optimize zero required")
        report["host"] = R.host(512 * MIB)
        soft, _ = resource.getrlimit(resource.RLIMIT_FSIZE)
        if soft != resource.RLIM_INFINITY and soft < FINAL_BYTES:
            raise RuntimeError("Inherited file-size limit cannot admit the intact fixed wheel")
        free = os.statvfs(R.ROOT)
        if free.f_bavail * free.f_frsize < 256 * MIB:
            raise RuntimeError("Insufficient free space for new independent recovery output")
        R.directory(prefix.parent)
        prefix_before = stable_file(prefix, PREFIX_BYTES)
        if prefix_before[-2:] != (0o600, 1000):
            raise ValueError("Original observed prefix mode and owner")
        worker_raw = R.read(source_dir / "torch_wheel_transport_v2.py", WORKER_SHA, cap=65536)
        report["worker_source"] = R.identity(worker_raw)
        admitted.update({source_dir / "preparation_runtime.py": common_raw,
                         source_dir / "torch_wheel_transport_v2.py": worker_raw,
                         Path(__file__).resolve(): source_raw})
        observations = {}
        for name, (size, sha) in OBSERVATIONS.items():
            raw = R.read(source_dir / name, sha, cap=65536)
            if len(raw) != size:
                raise ValueError("Exact external H observation size")
            admitted[source_dir / name] = raw
            observations[name] = json.loads(raw)
        status = observations["v1_timeout_status.json"]
        info = observations["v1_partial_file_info.json"]
        launch = observations["v1_original_launch.json"]
        if (status["job_id"] != OLD_JOB or status["state"] != "timed_out"
                or status["exit_code"] != 124 or status["timed_out"] is not True
                or status["terminal_publication_confirmed"] is not True
                or status["at_unix_ms"] != 1797551985152):
            raise ValueError("Original authoritative timed-out terminal observation")
        if (launch["job"]["id"] != OLD_JOB or launch["job"]["request_digest"] != OLD_DIGEST
                or launch["job"]["host"] != "desktop" or launch["job"]["launch_state"] != "launched"
                or launch["launch"]["ok"] is not True or launch["reused"] is not False):
            raise ValueError("Original launch identity")
        if (info["path"] != str(prefix) or info["size"] != PREFIX_BYTES or info["sha256"] != PREFIX_SHA
                or info["metadata"]["uid"] != 1000 or info["metadata"]["link_count"] != 1
                or info["metadata"]["mode"] != 0o600):
            raise ValueError("Externally observed stopped-prefix identity")
        failure_path = R.ROOT / "dependencies_plan/receipt.json"
        failure_raw = R.read(failure_path, FAILURE_SHA)
        failure = json.loads(failure_raw)
        if (len(failure_raw) != 3479 or failure["complete"] is not False
                or not all(row.get("group_absent") for row in failure["commands"])):
            raise ValueError("Original failed plan remains failed with stopped commands")
        admitted[failure_path] = failure_raw
        report["external_original_observations"] = {
            name: R.identity(admitted[source_dir / name]) for name in OBSERVATIONS}
        report["original_failed_plan"] = R.identity(failure_raw)
        report["original_prefix_observation"] = info
        report["original_job_id"], report["original_request_digest"] = OLD_JOB, OLD_DIGEST
        snapshot = folder / "source_snapshot"
        snapshot.mkdir(mode=0o700)
        for path, raw in admitted.items():
            name = "original_dependency_plan_failure.json" if path == failure_path else path.name
            R.new_bytes(snapshot / name, raw, cap=65536)
            snapshots[name] = raw
        for name in ("tmp", "cache"):
            (folder / name).mkdir(mode=0o700)
        duration = COMMAND_DEADLINE - time.monotonic()
        if not 0 < duration <= 1740:
            raise TimeoutError("No admitted worker duration remains")
        worker_path = snapshot / "torch_wheel_transport_v2.py"
        argv = [sys.executable, "-I", "-B", "-u", "-c", LOADER, str(worker_path), WORKER_SHA,
                "--remaining-seconds", repr(duration), "--parent-pid", str(os.getpid())]
        R.command(argv, "transfer", folder, R.public_environment(folder / "tmp", folder / "cache"),
                  COMMAND_DEADLINE, monitored, report["commands"])
        report["network_workers_launched"] = sum(row.get("started", False) for row in report["commands"])
        worker_result_raw = R.read(folder / "worker_receipt.json", cap=512 * 1024)
        result = json.loads(worker_result_raw)
        if (len(report["commands"]) != 1 or report["network_workers_launched"] != 1
                or result["schema"] != "muni-desktop-torch-wheel-worker-v2"
                or result["complete"] is not True or result["original_prefix_unchanged"] is not True
                or result["source"] != R.identity(worker_raw) or result["runtime"] != R.identity(common_raw)
                or result["parent_pid"] != os.getpid() or result["pid"] != report["commands"][0]["pid"]
                or result["pgrp"] != result["pid"]
                or any(result[name] != 0 for name in ("venv_creations", "pip_invocations", "model_forwards"))):
            raise ValueError("One successful pinned data-only worker and stopped process group")
        final = folder / NAME
        report["complete_wheel"] = final_hash(final, FINAL_BYTES, FINAL_SHA)
        report["original_prefix"] = final_hash(prefix, PREFIX_BYTES, PREFIX_SHA)
        if stable_file(prefix, PREFIX_BYTES) != prefix_before:
            raise ValueError("Original prefix changed while v2 operated")
        metadata_raw = R.read(folder / "torch.METADATA", cap=2 * MIB)
        if R.identity(metadata_raw) != result["wheel_metadata"]:
            raise ValueError("Actual worker wheel METADATA identity")
        report.update(worker_receipt=R.identity(worker_result_raw), wheel_metadata=R.identity(metadata_raw),
                      actual_requires_dist=result["actual_requires_dist"],
                      source_public_url=result["source_public_url"], transport_resumptions=result["transport_resumptions"],
                      logical_range_attempts=len(result["attempts"]), original_prefix_unchanged=True,
                      parent_independent_hashes_complete=True, complete=True)
    except BaseException:
        report["complete"] = False
        report["errors"].append(traceback.format_exc())
    report["network_workers_launched"] = sum(row.get("started", False) for row in report["commands"])
    report["owned_worker_cleanup_verified"] = (
        len(report["commands"]) == 1 and report["commands"][0].get("started") is True
        and report["commands"][0].get("returncode") is not None
        and report["commands"][0].get("group_absent") is True
        and report["commands"][0].get("cleanup_deadline_met") is True)
    try:
        for path, raw in admitted.items():
            if R.read(path, cap=65536) != raw:
                raise ValueError("Original input or source changed")
        if snapshot is not None:
            for name, raw in snapshots.items():
                if R.read(snapshot / name, cap=65536) != raw:
                    raise ValueError("Admitted source snapshot changed")
        report["source_and_observation_bytes_unchanged"] = len(admitted) == len(snapshots) == 7
    except BaseException:
        report["complete"] = False
        report["errors"].append(traceback.format_exc())
    partial = folder / (NAME + ".partial")
    if partial.exists():
        report.update(retained_partial_path=str(partial), retained_partial_bytes=partial.lstat().st_size,
                      retained_partial_independently_rehashed_by_parent=False)
    child_receipt = folder / "worker_receipt.json"
    if child_receipt.exists() and "worker_receipt" not in report:
        try:
            raw = R.read(child_receipt, cap=512 * 1024)
            report["failed_or_interrupted_worker_receipt"] = R.identity(raw)
            report["worker_reported_complete"] = json.loads(raw).get("complete")
        except BaseException:
            report["errors"].append(traceback.format_exc())
    return publish(R, folder, report, monitored)


if __name__ == "__main__":
    raise SystemExit(main())
