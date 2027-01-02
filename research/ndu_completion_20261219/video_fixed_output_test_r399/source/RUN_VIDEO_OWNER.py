"""Bounded standalone owner. Invoked only by a newly authorized normal runtime."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time

def retained_text(text, limit, *, tail=False):
    raw = text.encode("utf-8", errors="surrogatepass")
    shown = text[-limit:] if tail else text[:limit]
    return {"text": shown, "utf8_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "retained_utf8_bytes": len(shown.encode("utf-8", errors="surrogatepass")),
            "complete": shown == text, "encoding": "utf-8/surrogatepass",
            "slice": "suffix" if tail else "prefix"}


def read_regular(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    value = None
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("bounded regular frozen file")
        raw = bytearray()
        while len(raw) <= cap:
            part = os.read(fd, min(65536, cap + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > cap or any(getattr(before, k) != getattr(after, k) for k in fields):
            raise ValueError("frozen file changed during read")
        value = bytes(raw)
    except BaseException as error:
        primary = error
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                primary = error
            else:
                primary.source_close_error = error
                message = retained_text(str(error), 2048)
                primary.source_close_error_record = {"type": type(error).__name__,
                    "message": message.pop("text"), "message_retention": message,
                    "errno": getattr(error, "errno", None)}
    if primary is not None:
        raise primary
    return value


def source_identity(root, freeze):
    rows = []
    for item in freeze["files"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("fixed relative source path")
        raw = read_regular(root / relative, 1024 * 1024)
        row = {"path": item["path"], "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if row != item:
            raise ValueError("frozen full source differs: " + item["path"])
        rows.append(row)
    if len(rows) != len({row["path"] for row in rows}):
        raise ValueError("unique source closure")
    return rows





def describe(error, phase):
    message = retained_text(str(error), 2048)
    return {"phase": phase, "type": type(error).__name__,
            "message": message.pop("text"), "message_retention": message,
            "errno": getattr(error, "errno", None),
            "source_close_error": getattr(error, "source_close_error_record", None)}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 256 * 1024:
        raise ValueError("owner metadata cap")
    fd = None
    first = None
    secondary = []
    position = 0
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        while position < len(raw):
            count = os.write(fd, raw[position:position + 65536])
            if count <= 0:
                raise OSError("nonpositive owner write")
            position += count
        os.fsync(fd)
    except BaseException as error:
        first = error
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = error
                else:
                    secondary.append(describe(error, "owner_file_close"))
    if first is not None:
        first.owner_io = {"file": str(path), "requested": len(raw), "written": position,
                          "secondary": secondary}
        raise first
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inventory(directory):
    rows = []
    total = 0
    for path in sorted(directory.rglob("*")):
        meta = path.lstat()
        if stat.S_ISDIR(meta.st_mode):
            continue
        if not stat.S_ISREG(meta.st_mode) or meta.st_size > 4 * 1024 * 1024 or len(rows) >= 47:
            raise ValueError("bounded regular result census")
        raw = read_regular(path, 4 * 1024 * 1024)
        total += len(raw)
        if total > 48 * 1024 * 1024 - 256 * 1024:
            raise ValueError("whole owner artifact cap")
        rows.append({"path": path.relative_to(directory).as_posix(), "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest()})
    return {"files": rows, "bytes": total, "count": len(rows),
            "final_owner_result_reserved_bytes": 256 * 1024, "final_owner_result_reserved_slots": 1}


def main():
    began = time.monotonic()
    config_raw = read_regular(Path(sys.argv[1]), 65536)
    config = json.loads(config_raw)
    if config["schema"] != "hepta.video-fixed-ndu-test-owner.v1" or config["status"] != "PHYSICALLY_BOUND":
        raise ValueError("fresh physically bound normal configuration required")
    if (config["resource"] != {"owner_wall_seconds": 540, "science_wall_seconds": 450,
            "per_process_as_bytes": 16 * 1024**3, "cpu_affinity_count": 1,
            "torch_threads": 2, "torch_interop_threads": 1, "cpu_seconds": 480,
            "per_file_bytes": 4 * 1024**2, "science_total_bytes": 32 * 1024**2,
            "whole_output_bytes": 48 * 1024**2}):
        raise ValueError("fixed scientific and output budgets")
    source = Path(config["source_root"])
    output = Path(config["output_root"])
    subset = Path(config["subset"])
    if not all(path.is_absolute() for path in (source, output, subset)):
        raise ValueError("explicit absolute task paths")
    if source.resolve() != Path(__file__).resolve().parent:
        raise ValueError("owner must execute from this exact frozen source root")
    if output.exists() or not output.parent.is_dir():
        raise ValueError("new owned output root below existing task parent")
    if shutil.disk_usage(output.parent).free < 256 * 1024**2:
        raise ValueError("256-MiB actual output filesystem readiness")
    freeze_raw = read_regular(source / "SOURCE_FREEZE.json", 65536)
    if hashlib.sha256(freeze_raw).hexdigest() != config["source_freeze_sha256"]:
        raise ValueError("exact source freeze")
    freeze = json.loads(freeze_raw)
    before = source_identity(source, freeze)
    sys.path.insert(0, str(source))
    from VIDEO_SUPERVISOR import supervise
    from fixed_test_contract import read_bound_inputs, input_commitment
    bound_raws, bound_before, _, _ = read_bound_inputs(config, read_regular)
    input_before = read_regular(subset, 528164)
    if len(input_before) != 528164 or hashlib.sha256(input_before).hexdigest() != "411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb":
        raise ValueError("original full video subset")
    if config["interpreter"] != sys.executable:
        raise ValueError("bound interpreter must run owner and worker")
    output.mkdir(mode=0o700)
    report = {"schema": "hepta.video-fixed-ndu-test-owner-result.v1", "passed": False,
              "first_error": None, "secondary_errors": [], "source_before": before,
              "config_sha256": hashlib.sha256(config_raw).hexdigest(), "supervision": None,
              "scientific_launch_intents": 0, "scientific_processes_launched": None,
              "normal_runtime_identity": config["normal_runtime_identity"],
              "bound_inputs_before": bound_before, "bound_input_commitment": input_commitment(bound_before)}
    primary = None
    try:
        save(output / "OWNER_CONFIG.json", config)
        child = {"source_root": str(source), "source_freeze_sha256": config["source_freeze_sha256"],
                 "expected_environment": config["expected_environment"], "subset": str(subset),
                 "science_output": str(output / "science"), "bound_inputs": config["bound_inputs"]}
        save(output / "WORKER_CONFIG.json", child)
        affinity_before = sorted(os.sched_getaffinity(0))
        if not affinity_before:
            raise ValueError("nonempty allowed CPU set")
        os.sched_setaffinity(0, {affinity_before[0]})
        resource.setrlimit(resource.RLIMIT_AS, (16 * 1024**3,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (480, 480))
        resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        report["physical_limits"] = {"affinity_before": affinity_before,
            "affinity_after": sorted(os.sched_getaffinity(0)),
            "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
            "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "aggregate_memory_not_inferred_from_AS": True}
        report["scientific_launch_intents"] = 1
        supervisor = {"schema": "hepta.completion-supervisor-command.v1", "deadline_seconds": 450,
                      "argv": [sys.executable, "-I", "-B", str(source / "VIDEO_WORKER.py"),
                               str(output / "WORKER_CONFIG.json")],
                      "stdout": str(output / "SCIENCE.stdout"), "stderr": str(output / "SCIENCE.stderr")}
        report["supervision"] = supervise(supervisor)
        report["scientific_processes_launched"] = int(report["supervision"]["scientific_leader_pid"] is not None)
        save(output / "SUPERVISION.json", report["supervision"])
        if not report["supervision"]["passed"]:
            raise RuntimeError("scientific tree did not complete successfully; original supervision retained")
        result_raw = read_regular(output / "science/RESULT.json", 2 * 1024**2)
        result = json.loads(result_raw)
        report["scientific_result"] = {"bytes": len(result_raw), "sha256": hashlib.sha256(result_raw).hexdigest(),
            "status": result.get("status"), "weight": result.get("weight"),
            "new_output_policy_generation": result.get("new_output_policy_generation"),
            "exact_delivered_gain": (result.get("exact_delivered_gain") or {}).get("pooled"),
            "scientific_result_can_be_negative": True}
        if result.get("status") != "COMPLETE" or not result.get("completed") or result.get("first_error") is not None:
            raise ValueError("complete scientific result, including possible negative quality")
        if time.monotonic() - began > 540:
            raise TimeoutError("owner total deadline")
        report["passed"] = True
    except BaseException as error:
        primary = error
        report["first_error"] = describe(error, "owner")
        report["first_error_io"] = getattr(error, "owner_io", None)
    finally:
        quiet = (report["scientific_launch_intents"] == 0 or
                 bool(report["supervision"] and report["supervision"]["complete_tree_quiescent"]))
        report["artifact_read_after_quiescence_or_known_no_launch"] = quiet
        if quiet:
            try:
                report["source_after"] = source_identity(source, freeze)
                after_input = read_regular(subset, 528164)
                report["input_after"] = {"bytes": len(after_input), "sha256": hashlib.sha256(after_input).hexdigest()}
                after_bound, after_ids, _, _ = read_bound_inputs(config, read_regular)
                report["bound_inputs_after"] = after_ids
                if (report["source_after"] != before or after_input != input_before
                        or after_bound != bound_raws or after_ids != bound_before):
                    raise ValueError("source, original input, checkpoint or frozen decision changed")
            except BaseException as error:
                if primary is None:
                    primary = error
                    report["first_error"] = describe(error, "source_input_after")
                else:
                    report["secondary_errors"].append(describe(error, "source_input_after"))
            try:
                report["artifact_prefix"] = inventory(output)
            except BaseException as error:
                if primary is None:
                    primary = error
                    report["first_error"] = describe(error, "artifact_prefix")
                else:
                    report["secondary_errors"].append(describe(error, "artifact_prefix"))
        else:
            report["artifact_prefix"] = None
            report["artifact_read_refused"] = "original scientific tree has not proved ECHILD"
        report["passed"] = report["passed"] and primary is None
        report["seconds"] = time.monotonic() - began
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["child_usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                                  "maxrss_linux_kib": usage.ru_maxrss,
                                  "fee_or_aggregate_peak_claim": False}
        try:
            final = save(output / "OWNER_RESULT.json", report)
        except BaseException as error:
            retention_error = describe(error, "owner_result_retention")
            print(json.dumps({"passed": False, "phase": "owner_result_retention",
                              "first_error": report["first_error"] or retention_error,
                              "retention_error": retention_error,
                              "retention_io": getattr(error, "owner_io", None),
                              "prior_first_error": report["first_error"],
                              "prior_first_error_io": report.get("first_error_io"),
                              "prior_secondary_errors": report["secondary_errors"]},
                             sort_keys=True, allow_nan=False), flush=True)
            return 1
    print(json.dumps({"passed": report["passed"], "owner_result": final,
                      "scientific_result": report.get("scientific_result")}, sort_keys=True), flush=True)
    return 0 if report["passed"] else 1


def deadline(signum, frame):
    raise TimeoutError("owner 540-second deadline requested cleanup")


if __name__ == "__main__":
    if signal.getitimer(signal.ITIMER_REAL) != (0., 0.):
        raise RuntimeError("dedicated owner must not inherit an active interval timer")
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 540.)
    try:
        raise SystemExit(main())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.)
