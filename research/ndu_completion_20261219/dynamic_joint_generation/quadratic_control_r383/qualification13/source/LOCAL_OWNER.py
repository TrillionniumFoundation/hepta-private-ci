"""SOURCE_ONLY quadratic-grid13 owner; exactly one bounded child."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
LIMIT = 6 * 1048576
WALL = 45.0
NAMES = frozenset(("quadratic_grid_selector.py", "direct_quadratic_reference.py",
                  "QUALIFY_QUADRATIC_GRID13.py", "FIXED_EXECUTION_SPEC.json",
                  "EXECUTION_CONTRACT_ZH.md", "SOURCE_FREEZE.json"))
STREAM_NAMES = ("STDOUT.original.jsonl", "STDERR.original.txt")


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def error_row(error):
    return {"class": type(error).__name__, "message": str(error)[:4096],
            "traceback": traceback.format_exc()[-8192:]}


def metadata(value):
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
              "st_size", "st_mtime_ns", "st_ctime_ns")
    return {key: str(getattr(value, key)) for key in fields}


def read_bounded(path, maximum, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    primary = None
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or not 0 <= before.st_size <= maximum):
            raise RuntimeError("bounded regular single-link file required")
        pieces, count = [], 0
        while count <= maximum:
            part = os.read(fd, min(65536, maximum+1-count))
            if not part:
                break
            pieces.append(part)
            count += len(part)
        after = os.fstat(fd)
        raw = b"".join(pieces)
        if metadata(before) != metadata(after) or metadata(after) != metadata(path.lstat()):
            raise RuntimeError("file metadata changed during read")
        if len(raw) != before.st_size or len(raw) > maximum:
            raise RuntimeError("complete bounded read failed")
        if expected is not None and pin(raw) != expected:
            raise RuntimeError("exact file pin mismatch: " + path.name)
        return raw, {"path": str(path), **pin(raw), "metadata": metadata(after)}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional close failure: " + repr(error))


def fsync_directory():
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional directory close failure: " + repr(error))


def new_json(name, value):
    raw = encoded(value)
    if len(raw) > 262144:
        raise RuntimeError("owner receipt byte cap")
    fd = os.open(ROOT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    primary = None
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            if not 0 < n <= len(raw)-offset:
                raise RuntimeError("receipt write made invalid progress")
            offset += n
        os.fsync(fd)
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional receipt close failure: " + repr(error))
    fsync_directory()


def exact_stream(stream, raw):
    offset = 0
    while offset < len(raw):
        count = stream.write(raw[offset:])
        if type(count) is not int or not 0 < count <= len(raw)-offset:
            raise RuntimeError("owner stream write made invalid progress")
        offset += count
    stream.flush()


def usage():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"user_seconds": value.ru_utime, "system_seconds": value.ru_stime,
            "max_rss_kib": value.ru_maxrss}


def main():
    os.umask(0o077)
    begun = time.monotonic()
    deadline = begun + WALL
    result = {
        "schema": "hepta.quadratic-grid13.fixed.local-execution.v1",
        "status": "FAILED_OR_UNKNOWN", "first_error": None,
        "cleanup_errors": [], "retention_errors": [], "source_integrity_errors": [],
        "source_before": {}, "source_after": {}, "streams": {},
        "child_launch_attempts": 0, "child_pid": None, "exit_code": None,
        "spawn_outcome": "NOT_ATTEMPTED", "timed_out": False,
        "terminal_observed": False, "source_identity_equal": False,
        "streams_closed_after_terminal": False, "worker_summary_accepted": False,
        "outer_supervision_seconds": WALL, "process_tree_quiescence_proved": False,
    }
    specs, child, streams = {}, None, {}
    output_admitted = False
    try:
        if (len(sys.argv) != 2 or len(sys.argv[1]) != 64
                or any(c not in "0123456789abcdef" for c in sys.argv[1])):
            raise RuntimeError("exact run freeze hash required")
        if len(str(ROOT).encode("utf-8")) > 512:
            raise RuntimeError("bounded isolated directory path")
        raw_freeze, _ = read_bounded(ROOT / "RUN_FREEZE.json", 131072)
        if hashlib.sha256(raw_freeze).hexdigest() != sys.argv[1]:
            raise RuntimeError("run freeze changed")
        freeze = json.loads(raw_freeze)
        if set(freeze["sources"]) != NAMES:
            raise RuntimeError("complete fixed source menu")
        specs = dict(freeze["sources"])
        specs["LOCAL_OWNER.py"] = freeze["owner_source"]
        specs["RUN_FREEZE.json"] = pin(raw_freeze)
        if set(p.name for p in ROOT.iterdir()) != set(specs):
            raise RuntimeError("fresh isolated directory; no old outputs or extra files")
        if not sys.version_info >= (3, 11) or sys.platform != "linux":
            raise RuntimeError("Linux Python>=3.11 owner required")
        for name, target in specs.items():
            _, result["source_before"][name] = read_bounded(ROOT/name, 131072, target)
        interpreter = Path(freeze["interpreter"]["path"])
        interpreter_pin = {key: freeze["interpreter"][key] for key in ("bytes", "sha256")}
        _, interpreter_before = read_bounded(interpreter, 20*1048576, interpreter_pin)
        result["interpreter_before"] = interpreter_before
        initial = sum(int(v["bytes"]) for v in result["source_before"].values())
        vfs = os.statvfs(ROOT)
        if initial + 4*1048576 + 524288 > LIMIT or vfs.f_bavail*vfs.f_frsize < LIMIT:
            raise RuntimeError("fixed six-MiB retention capacity unavailable")
        output_admitted = True
        command = [str(interpreter), "-I", "-S", "-B", "QUALIFY_QUADRATIC_GRID13.py",
                   freeze["sources"]["QUALIFY_QUADRATIC_GRID13.py"]["sha256"],
                   str(freeze["sources"]["QUALIFY_QUADRATIC_GRID13.py"]["bytes"])]
        result.update(owner_id=freeze["owner_id"], command=command,
                      initial_artifact_bytes=initial,
                      utc_start_observation_ns=str(time.time_ns()))
        new_json("START.json", {**result, "status": "ADMITTED_BEFORE_SINGLE_LAUNCH"})
        if time.monotonic() >= deadline-5:
            raise RuntimeError("no remaining bounded child window")
        for name in STREAM_NAMES:
            streams[name] = open(ROOT/name, "xb", buffering=0)
        fsync_directory()
        result["child_usage_before"] = usage()
        result["child_launch_attempts"] = 1
        result["spawn_outcome"] = "POPEN_ATTEMPTED_OUTCOME_NOT_YET_OBSERVED"
        child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=streams[STREAM_NAMES[0]], stderr=streams[STREAM_NAMES[1]],
                                 start_new_session=True, close_fds=True,
                                 env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                      "PYTHONIOENCODING": "utf-8"})
        result.update(child_pid=child.pid, spawn_outcome="CHILD_PID_OBSERVED")
        try:
            result["exit_code"] = child.wait(timeout=max(0.001, deadline-time.monotonic()-5))
            result["terminal_observed"] = True
        except subprocess.TimeoutExpired:
            result["timed_out"] = True
            raise RuntimeError("child exceeded fixed supervision window")
    except BaseException as error:
        result["first_error"] = error_row(error)
    finally:
        if child is not None and not result["terminal_observed"]:
            try:
                observed = child.poll()
                if observed is None:
                    os.killpg(child.pid, signal.SIGKILL)
                    observed = child.wait(timeout=max(0.001, min(5, deadline-time.monotonic())))
                result["exit_code"], result["terminal_observed"] = observed, True
            except BaseException as error:
                result["cleanup_errors"].append(error_row(error))
        for name, stream in streams.items():
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException as error:
                result["retention_errors"].append({"file": name, **error_row(error)})
            try:
                stream.close()
            except BaseException as error:
                result["retention_errors"].append({"file": name, **error_row(error)})
        result["streams_closed_after_terminal"] = (
            result["terminal_observed"] and len(streams) == 2
            and all(s.closed for s in streams.values()))
        result["child_usage_after"] = usage()
        for name, target in specs.items():
            try:
                _, result["source_after"][name] = read_bounded(ROOT/name, 131072, target)
            except BaseException as error:
                result["source_integrity_errors"].append({"file": name, **error_row(error)})
        result["source_identity_equal"] = bool(specs) and result["source_before"] == result["source_after"]
        if output_admitted and result["terminal_observed"]:
            data = {}
            for name in STREAM_NAMES:
                try:
                    data[name], result["streams"][name] = read_bounded(ROOT/name, 2*1048576)
                except BaseException as error:
                    result["retention_errors"].append({"file": name, **error_row(error)})
            try:
                lines = [json.loads(line) for line in data[STREAM_NAMES[0]].splitlines()]
                summary = lines[-1] if lines else {}
                result["last_stdout_record_schema"] = summary.get("schema")
                if summary.get("schema") != "hepta.quadratic-grid13.fixed.summary.v1":
                    raise RuntimeError("complete small worker summary missing")
                result["worker_summary"] = summary
                menu_raw, _ = read_bounded(ROOT/"FIXED_EXECUTION_SPEC.json", 131072,
                                           specs["FIXED_EXECUTION_SPEC.json"])
                menu = json.loads(menu_raw)
                if len(lines) != 15 or len(menu["cases"]) != 13:
                    raise RuntimeError("exact start/thirteen cases/summary stream required")
                start, cases, work = lines[0], lines[1:-1], summary.get("work", {})
                case_order = [c["id"] for c in menu["cases"]]
                reference = work.get("reference", {})
                partial_counts = dict(entered=sum(c.get("candidate_entered") is True for c in cases),
                                      returned=sum(c.get("candidate_returned") is True for c in cases))
                journals = [c.get("journal", {}) for c in cases]
                ref_journals = [c.get("reference_journal", {}) for c in cases]
                radicals = [r for j in ref_journals for r in j.get("radicals", [])]
                fixed_cases_ok = all(
                    c["schema"] == "hepta.quadratic-grid13.fixed.case.v1"
                    and c["id"] == frozen["id"] and c["kind"] == frozen["kind"]
                    and c["input"] == frozen and c["candidate_entered"] is True
                    and c["first_error"] is None
                    and c["status"] == ("PASS_NORMAL" if i < 8 else "PASS_EXPECTED_REFUSAL")
                    and c["candidate_returned"] is (i < 8)
                    and ((c["candidate_exception"] is None) if i < 8 else
                         c["candidate_exception"]["type"] == frozen["expected_exception_type"]
                         and c["candidate_exception"]["message"] == frozen["expected_exception_message"])
                    for i, (c, frozen) in enumerate(zip(cases, menu["cases"])))
                reference_counts_ok = (
                    reference.get("moment_calls") == reference.get("moment_completed")
                    and 0 < reference.get("moment_calls", 0) <= 226
                    and reference.get("isqrt_started") == reference.get("isqrt_completed") == len(radicals)
                    and 54 <= len(radicals) <= 170
                    and all(r["status"] == "COMPLETE" and r["precision"] == 160 for r in radicals)
                    and all(cases[i]["reference_work_after"] == cases[i+1]["reference_work_before"]
                            for i in range(12))
                    and cases[-1]["reference_work_after"] == reference
                    and reference["moment_calls"] ==
                        sum(len(j.get("coefficient_checks", []))+len(j.get("derivatives", []))
                            +2*len(j.get("comparisons", []))+len(j.get("global_check", {}).get("points", []))
                            for j in ref_journals))
                result["worker_summary_accepted"] = (
                    [v["stream_index"] for v in lines] == list(range(15))
                    and start["schema"] == "hepta.quadratic-grid13.fixed.start.v1"
                    and start["case_order"] == case_order and start["counts"] == menu["counts"]
                    and [c["id"] for c in cases] == case_order
                    and fixed_cases_ok and reference_counts_ok
                    and data[STREAM_NAMES[1]] == b""
                    and summary["status"] == "QUALIFIED_FIXED_13"
                    and summary["cases_started"] == summary["cases_completed"] == 13
                    and summary["normal_passed"] == 8 and summary["refusals_passed"] == 5
                    and summary["candidate_calls_entered"] == partial_counts["entered"] == 13
                    and summary["candidate_calls_returned"] == partial_counts["returned"] == 8
                    and summary["retained_case_ids"] == case_order
                    and summary["source_identity_equal"] is True
                    and summary["source_before"] == summary["source_after"]
                    and summary["module_loads_started"] == summary["module_loads_completed"] == 2
                    and summary["records_before_summary"] == 14
                    and work["candidate_work_records"] == 13
                    and work["candidate_partial_work_unknown"] is False
                    and work["candidate_rational_operations"] ==
                        sum(j["rational_work"]["operations"] for j in journals)
                    and work["candidate_derivative_queries"] ==
                        sum(len(j["derivative_queries"]) for j in journals) <= 107
                    and work["candidate_value_comparisons"] ==
                        sum(len(j["comparisons"]) for j in journals) <= 8
                    and all(j["sqrt_calls"] == j["H_calls"] == j["model_calls"] == 0 for j in journals)
                    and not summary["first_error"] and not summary["integrity_errors"]
                    and not summary["stream_errors"]
                    and all(summary[k] == 0 for k in
                            ("candidate_sqrt_calls", "candidate_H_calls", "model_calls",
                             "Torch_calls", "training_calls", "provider_calls", "parameter_writes"))
                    and summary["actual_machine_optimum_established"] is False
                    and summary["learned_actor_or_generalization"] is False
                    and summary["environment"]["python"] == freeze["interpreter"]["version_observation"])
                if not result["worker_summary_accepted"]:
                    raise RuntimeError("fixed quadratic-grid13 original stream/summary acceptance mismatch")

            except BaseException as error:
                result["retention_errors"].append({"stage": "saved_stdout_join", **error_row(error)})
            try:
                _, result["interpreter_after"] = read_bounded(interpreter, 20*1048576, interpreter_pin)
                if result["interpreter_after"] != result["interpreter_before"]:
                    raise RuntimeError("interpreter metadata changed")
            except BaseException as error:
                result["source_integrity_errors"].append({"file": "interpreter", **error_row(error)})
        result["wall_elapsed_seconds"] = time.monotonic()-begun
        result["status"] = "PASS" if (
            result["child_launch_attempts"] == 1 and result["terminal_observed"]
            and result["exit_code"] == 0 and not result["timed_out"]
            and result["source_identity_equal"] and result["worker_summary_accepted"]
            and not result["first_error"] and not result["cleanup_errors"]
            and not result["retention_errors"] and not result["source_integrity_errors"]
            and result["wall_elapsed_seconds"] <= WALL) else "FAILED_OR_UNKNOWN"
        try:
            if output_admitted:
                result["artifact_bytes_before_receipt"] = sum(
                    p.stat().st_size for p in ROOT.iterdir() if p.is_file())
                if result["artifact_bytes_before_receipt"] + len(encoded(result)) > LIMIT:
                    raise RuntimeError("total retention limit exceeded")
                new_json("EXECUTION.json", result)
        except BaseException as error:
            result["status"] = "FAILED_OR_UNKNOWN"
            result["final_receipt_error"] = error_row(error)
        try:
            raw = encoded(result)
            if len(raw) > 262144:
                raise RuntimeError("owner final stdout cap")
            exact_stream(sys.stdout.buffer, raw)
        except BaseException as error:
            fallback = encoded({"status": "FAILED_OR_UNKNOWN",
                "first_error": result["first_error"],
                "final_receipt_error": result.get("final_receipt_error"),
                "final_stdout_error": error_row(error),
                "child_launch_attempts": result["child_launch_attempts"],
                "child_pid": result["child_pid"], "exit_code": result["exit_code"],
                "terminal_observed": result["terminal_observed"]})
            try:
                if len(fallback) <= 65536:
                    exact_stream(sys.stderr.buffer, fallback)
            except BaseException:
                pass
            return 1
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
