"""One owned, bounded storage qualification; preserve failures without replay."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save(path, value):
    raw = encoded(value)
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("transport JSON cap")
    with path.open("xb") as stream:
        stream.write(raw)
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular original required: " + str(path))
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify(rows):
    got = []
    for row in rows:
        item = identity(Path(row["path"]))
        if any(item[k] != row[k] for k in ("bytes", "sha256")):
            raise ValueError("frozen identity: " + row["path"])
        got.append(item)
    return got


def resources():
    memberships = Path("/proc/self/cgroup").read_text().splitlines()
    current = [line[3:] for line in memberships if line.startswith("0::")]
    if len(current) != 1:
        raise ValueError("one actual cgroup v2 membership")
    group = Path("/sys/fs/cgroup") / current[0].lstrip("/")
    memory = (group / "memory.max").read_text().strip()
    cpu = (group / "cpu.max").read_text().split()
    procs = [int(x) for x in (group / "cgroup.procs").read_text().split()]
    value = {"pid": os.getpid(), "cgroup_path": current[0],
             "memory_max": memory, "cpu_max": cpu,
             "self_in_current_cgroup": os.getpid() in procs,
             "affinity": sorted(os.sched_getaffinity(0)),
             "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
             "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    if (memory != "2147483648" or not value["self_in_current_cgroup"]
            or len(cpu) != 2 or cpu[0] == "max" or int(cpu[0]) != int(cpu[1])
            or len(value["affinity"]) != 1
            or value["rlimit_as"] != [17179869184] * 2
            or value["rlimit_fsize"] != [4194304] * 2):
        raise ValueError("actual own 2GiB / exact 1 CPU / AS16GiB / FSIZE4MiB")
    return value


def interrupted(signum, frame):
    raise InterruptedError("driver signal " + str(signum))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-freeze", required=True)
    parser.add_argument("--run-sha256", required=True)
    args = parser.parse_args()
    raw = Path(args.run_freeze).read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.run_sha256:
        raise ValueError("exact RUN freeze")
    run = json.loads(raw)
    root = Path(run["actual_directory"])
    root.mkdir(mode=0o700, exist_ok=False)
    (root / "logs").mkdir(mode=0o700)
    report = {"schema": "hepta.copy-retained-storage-actual-transport.v1",
              "passed": False, "scientific_passed": False,
              "scientific_started": False, "artifact_collection_complete": False,
              "complete_tree_quiescent": False, "secondary_errors": [],
              "run_freeze_sha256": args.run_sha256,
              "scientific_entry_invocations_requested": 1}
    began = time.perf_counter()
    primary = trace = supervisor = None
    cleanup = None
    before = None
    code = None
    subreaper_ready = False
    try:
        save(root / "RUN_FREEZE_USED.json", run)
        allowed = sorted(os.sched_getaffinity(0))
        if not allowed:
            raise ValueError("empty affinity")
        os.sched_setaffinity(0, {allowed[0]})
        resource.setrlimit(resource.RLIMIT_AS, (17179869184,) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (4194304,) * 2)
        save(root / "RESOURCE_BEFORE.json", resources())
        before = verify(run["source_inputs"] + run["transport_inputs"])
        save(root / "SOURCE_BEFORE.json", {"files": before})
        spec = importlib.util.spec_from_file_location(
            "owned_storage_supervisor", run["supervisor"])
        supervisor = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(supervisor)
        supervisor.become_subreaper()
        subreaper_ready = True
        for name in (signal.SIGTERM, signal.SIGINT):
            signal.signal(name, interrupted)
        command = {"schema": "hepta.completion-supervisor-command.v1",
                   "argv": [run["python"], "-I", "-B", run["child"],
                            "--run-freeze", args.run_freeze,
                            "--run-sha256", args.run_sha256],
                   "deadline_seconds": 120,
                   "stdout": str(root / "logs/science.stdout.log"),
                   "stderr": str(root / "logs/science.stderr.log")}
        save(root / "SUPERVISION_COMMAND.json", command)
        helper_argv = ["/usr/bin/python3", "-I", "-S", "-B", run["supervisor"],
                       "--config", str(root / "SUPERVISION_COMMAND.json"),
                       "--receipt", str(root / "SUPERVISION_RECEIPT.json")]
        report["scientific_started"] = None
        report["supervisor_launch_attempted"] = True
        # Direct files preserve every available byte even if wait times out.
        with (root / "logs/supervisor.stdout.log").open("xb") as out, \
                (root / "logs/supervisor.stderr.log").open("xb") as err:
            completed = subprocess.run(helper_argv, cwd=root, stdout=out, stderr=err,
                                       check=False, timeout=135)
        code = completed.returncode
    except BaseException as error:
        primary, trace = error, error.__traceback__
        report["primary_error"] = {"type": type(error).__name__,
                                  "message": str(error)[:4096],
                                  "traceback": traceback.format_exc()[-16384:]}
    finally:
        if subreaper_ready:
            for name in (signal.SIGTERM, signal.SIGINT):
                signal.signal(name, signal.SIG_IGN)
            reaped = []
            cleanup = supervisor.terminate_all(reaped, seconds=5)
            report["parent_all_reaped"] = reaped
            report["parent_cleanup"] = cleanup
            report["complete_tree_quiescent"] = cleanup["complete"]
    report["supervisor_returncode"] = code
    report["source_unchanged"] = False
    report["resource_after_passed"] = False
    if report["complete_tree_quiescent"]:
        save(root / "PARENT_CLEANUP.json", {
            "scope": "driver subreaper established before its sole helper launch",
            "cleanup": cleanup, "all_reaped": report.get("parent_all_reaped", [])})
        try:
            after = verify(run["source_inputs"] + run["transport_inputs"])
            save(root / "SOURCE_AFTER.json", {"files": after})
            report["source_unchanged"] = before == after
        except BaseException as error:
            report["secondary_errors"].append(
                {"phase": "source-after", "type": type(error).__name__,
                 "message": str(error)[:4096]})
        try:
            save(root / "RESOURCE_AFTER.json", resources())
            report["resource_after_passed"] = True
        except BaseException as error:
            report["secondary_errors"].append(
                {"phase": "resource-after", "type": type(error).__name__})
        try:
            sp = root / "SUPERVISION_RECEIPT.json"
            if sp.exists():
                if sp.stat().st_size > 65536:
                    raise ValueError("supervision receipt cap")
                stage = json.loads(sp.read_text())
                report["supervision"] = stage
                if type(stage.get("scientific_leader_pid")) is int:
                    report["scientific_started"] = True
            else:
                stage = {}
            qp = root / "results/QUALIFICATION.json"
            if qp.exists():
                if qp.stat().st_size > 2 * 1024 * 1024:
                    raise ValueError("qualification JSON cap")
                q = json.loads(qp.read_text())
                report["qualification"] = identity(qp)
                report["qualification_report_passed"] = q.get("passed")
                report["records"] = len(q.get("records", []))
                report["rejections"] = sum(
                    row.get("kind") == "rejection" for row in q.get("records", []))
                report["declared_method_origins_qualified"] = q.get(
                    "actual_declared_method_origins_qualified")
                report["qualification_wall_seconds"] = q.get("wall_seconds")
                report["scientific_passed"] = (
                    q.get("passed") is True and report["records"] == 210
                    and report["rejections"] == 44 and code == 0
                    and stage.get("passed") is True
                    and stage.get("complete_tree_quiescent") is True)
        except BaseException as error:
            report["secondary_errors"].append(
                {"phase": "read-original-receipts", "type": type(error).__name__,
                 "message": str(error)[:4096]})
        try:
            rows = []
            public_top = set(run["public_top_level_names"])
            public_results = {"results/QUALIFICATION.json", "results/PARTIAL.json"}
            for path in sorted(root.rglob("*")):
                if path.is_symlink():
                    raise ValueError("unexpected retained symlink")
                if not path.is_file():
                    continue
                rel = path.relative_to(root).as_posix()
                pin = identity(path)
                if path.suffix == ".json" and pin["bytes"] > 2 * 1024 * 1024:
                    raise ValueError("retained JSON cap")
                if pin["bytes"] > 4 * 1024 * 1024:
                    raise ValueError("retained per-file FSIZE cap")
                public = rel in public_top or rel in public_results
                rows.append({**pin, "relative_path": rel, "public": public})
            report["retained_originals"] = rows
            report["retained_private_file_count"] = sum(not r["public"] for r in rows)
            report["retained_public_file_count_excluding_receipt"] = sum(r["public"] for r in rows)
            report["artifact_collection_complete"] = True
        except BaseException as error:
            report["secondary_errors"].append(
                {"phase": "original-retention", "type": type(error).__name__,
                 "message": str(error)[:4096]})
    report["driver_run_seconds_including_retention"] = time.perf_counter() - began
    base_bytes = sum(r["bytes"] for r in report.get("retained_originals", []))
    report["run_receipt_own_bytes"] = 0
    report["retained_directory_including_receipt_bytes"] = base_bytes
    report["reserved_outer_stream_bytes"] = 128 * 1024
    report["retained_plus_reserved_outer_stream_bytes"] = base_bytes + 128 * 1024
    report["retained_capacity_passed"] = False
    for _ in range(12):
        report["retained_capacity_passed"] = (
            report["retained_plus_reserved_outer_stream_bytes"] <= 32 * 1024 * 1024)
        report["passed"] = bool(
            report["scientific_passed"] and report["complete_tree_quiescent"]
            and report["source_unchanged"] and report["resource_after_passed"]
            and report["artifact_collection_complete"] and report["retained_capacity_passed"]
            and not report["secondary_errors"] and primary is None)
        raw_report = encoded(report)
        own = len(raw_report)
        if own == report["run_receipt_own_bytes"]:
            break
        report["run_receipt_own_bytes"] = own
        report["retained_directory_including_receipt_bytes"] = base_bytes + own
        report["retained_plus_reserved_outer_stream_bytes"] = base_bytes + own + 128 * 1024
    else:
        raise RuntimeError("receipt inclusive size did not stabilize")
    assert len(raw_report) <= 2 * 1024 * 1024
    with (root / "RUN_RECEIPT.json").open("xb") as stream:
        stream.write(raw_report)
    summary = {"schema": "hepta.copy-retained-storage-transport-exit.v1",
               "passed": report["passed"], "scientific_passed": report["scientific_passed"],
               "complete_tree_quiescent": report["complete_tree_quiescent"],
               "records": report.get("records"), "rejections": report.get("rejections"),
               "retained_directory_bytes": report["retained_directory_including_receipt_bytes"],
               "run_receipt": identity(root / "RUN_RECEIPT.json")}
    line = json.dumps(summary) + "\n"
    assert len(line.encode()) < 65536
    sys.stdout.write(line)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
