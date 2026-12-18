"""Single owned, source-audited child; no original data writes or retries."""
import time
ENTRY = time.monotonic()
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def cpu(usage):
    return usage.ru_utime + usage.ru_stime


def expiry(*unused):
    raise TimeoutError("WHOLE_SETUP_AND_CHILD_DEADLINE")


def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (192 * 1024 ** 2, 192 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("PYTHON_OPTIMIZE_FORBIDDEN")
    work = Path(__file__).resolve().parent
    out = work / "actual_v1"
    owned = False
    child = None
    waited = None
    clean_error = None
    result = {"schema": "hepta.reward-readonly-owner.v1", "status": "FAILED", "error": None,
              "scientific_child_launches": 0, "original_DB_WAL_guard_or_ledger_writes": 0,
              "unknown_descendant_family_proven_absent": False,
              "cost_scope": "complete waited source-audited single child plus full owner CPU; no preexisting-child absolute-zero gate"}
    child_usage_before = cpu(resource.getrusage(resource.RUSAGE_CHILDREN))
    signal.signal(signal.SIGALRM, expiry)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 25 - (time.monotonic() - ENTRY)))
    try:
        need(len(sys.argv) == 1, "NO_DYNAMIC_INPUT_ARGUMENTS")
        protocol_raw = (work / "PROTOCOL_FROZEN.json").read_bytes()
        protocol = json.loads(protocol_raw)
        source = work / "read_rewards.py"
        source_raw = source.read_bytes()
        owner_raw = Path(__file__).read_bytes()
        need(protocol["review_status"] == "APPROVED_FIXED_METHOD", "NOT_APPROVED")
        need(protocol["source"]["sha256"] == sha(source_raw), "SOURCE_CHANGED")
        need(protocol["owner"]["sha256"] == sha(owner_raw), "OWNER_CHANGED")
        need(protocol["limits"] == {"combined_CPU_seconds": 10, "whole_wall_seconds": 30,
            "data_bytes": 5 * 1024 ** 2, "episodes": 16, "child_CPU_soft_hard": [8, 9],
            "owner_setup_and_wait_deadline_seconds": 25}, "FIXED_BUDGET_CHANGED")
        result.update(protocol_sha256=sha(protocol_raw), source_sha256=sha(source_raw),
                      owner_sha256=sha(owner_raw), source_bytes=len(source_raw))
        need(work.is_dir() and os.statvfs(work).f_bavail * os.statvfs(work).f_frsize >= 32 * 1024 ** 2,
             "OUTPUT_CAPACITY_32MIB")
        out.mkdir(mode=0o700)
        owned = True
        with (out / "reader.stdout").open("xb") as stdout, (out / "reader.stderr").open("xb") as stderr:
            child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(source)],
                cwd=work, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                env={"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "0", "LC_ALL": "C.UTF-8"},
                start_new_session=True, preexec_fn=limits)
            result["scientific_child_launches"] = 1
            pid, status, usage = os.wait4(child.pid, 0)
            waited = {"pid": pid, "raw_status": status, "exit_code": os.waitstatus_to_exitcode(status),
                      "CPU_seconds": cpu(usage), "maxrss_platform_units": usage.ru_maxrss}
            child.returncode = waited["exit_code"]
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        need(waited["exit_code"] == 0, "READER_EXIT")
        raw = (out / "reader.stdout").read_bytes()
        need(len(raw) <= 10 * 1024 ** 2, "OUTPUT_SIZE_LIMIT")
        observed = json.loads(raw)
        need(observed["source_sha256"] == sha(source_raw), "EXECUTED_SOURCE_CHANGED")
        need(observed["data_observation_complete"] is True and observed["error"] is None, "READ_INCOMPLETE")
        need(observed["total_data_bytes_read"] <= 5 * 1024 ** 2, "READ_LIMIT")
        need(observed["counts"]["execution_rewards"] <= 16, "EPISODE_LIMIT")
        total = 0
        for item in observed["read_files"]:
            payload = base64.b64decode(item["raw_base64"], validate=True)
            need(len(payload) == item["bytes"] and sha(payload) == item["sha256"], "RAW_EVIDENCE_BINDING")
            total += len(payload)
        need(total == observed["total_data_bytes_read"], "READ_TOTAL_BINDING")
        need(source.read_bytes() == source_raw and Path(__file__).read_bytes() == owner_raw and
             (work / "PROTOCOL_FROZEN.json").read_bytes() == protocol_raw, "INPUT_CHANGED_DURING_RUN")
        result.update(status="COMPLETE_READONLY_OBSERVATION", counts=observed["counts"],
                      internal_checks_pass=observed["internal_checks_pass"],
                      all_independent_versions_stable=observed["all_independent_versions_stable"],
                      atomic_cross_file_snapshot=False, upstream_provenance_reverified=False,
                      ACT40_identity_join_performed=False, model_or_economic_effect_certified=False,
                      read_data_bytes=total, reader_stdout={"bytes": len(raw), "sha256": sha(raw)})
    except BaseException as exc:
        result["status"] = "FAILED"
        result["error"] = type(exc).__name__ + ":" + str(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if child is not None and waited is None:
            try:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                stop = time.monotonic() + 3
                while True:
                    pid, status, usage = os.wait4(child.pid, os.WNOHANG)
                    if pid:
                        break
                    if time.monotonic() >= stop:
                        raise TimeoutError("OWNED_CHILD_NOT_REAPED_AFTER_KILL")
                    time.sleep(0.01)
                waited = {"pid": pid, "raw_status": status, "exit_code": os.waitstatus_to_exitcode(status),
                          "CPU_seconds": cpu(usage), "maxrss_platform_units": usage.ru_maxrss}
                child.returncode = waited["exit_code"]
            except BaseException as exc:
                clean_error = type(exc).__name__ + ":" + str(exc)
                result["status"] = "FAILED"
        result["waited_child"] = waited
        result["cleanup_error"] = clean_error
        result["cost"] = {"full_owner_CPU_seconds": cpu(resource.getrusage(resource.RUSAGE_SELF)),
                          "waited_child_CPU_seconds": waited["CPU_seconds"] if waited else 0,
                          "RUSAGE_CHILDREN_delta_CPU_seconds": cpu(resource.getrusage(resource.RUSAGE_CHILDREN)) - child_usage_before,
                          "entry_wall_seconds": time.monotonic() - ENTRY}
        result["cost"]["combined_CPU_seconds"] = result["cost"]["full_owner_CPU_seconds"] + result["cost"]["waited_child_CPU_seconds"]
        in_budget = all(math.isfinite(v) and v >= 0 for v in result["cost"].values()) and result["cost"]["combined_CPU_seconds"] <= 10 and result["cost"]["entry_wall_seconds"] <= 30
        if not in_budget or clean_error is not None or (child is not None and waited is None):
            result["status"] = "FAILED"
        result["within_fixed_budget"] = in_budget
        publication_error = None
        if owned:
            try:
                for name in ("reader.stdout", "reader.stderr"):
                    if (out / name).exists():
                        data = (out / name).read_bytes()
                        result[name] = {"bytes": len(data), "sha256": sha(data)}
                pin = write(out / "RESULT.json", result)
                fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
                try: os.fsync(fd)
                finally: os.close(fd)
            except BaseException as exc:
                publication_error = type(exc).__name__ + ":" + str(exc)
                pin = None
        else:
            pin = None
        final_cpu = cpu(resource.getrusage(resource.RUSAGE_SELF)) + (waited["CPU_seconds"] if waited else 0)
        final_wall = time.monotonic() - ENTRY
        passed = result["status"] == "COMPLETE_READONLY_OBSERVATION" and publication_error is None and pin is not None and final_cpu <= 10 and final_wall <= 30
        final = {"status": "COMPLETE_READONLY_OBSERVATION" if passed else "FAILED", "result_pin": pin,
                 "final_combined_CPU_seconds": final_cpu, "final_entry_wall_seconds": final_wall,
                 "publication_error": publication_error, "result": result if pin is None else None}
        print(json.dumps(final, sort_keys=True, allow_nan=False), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
