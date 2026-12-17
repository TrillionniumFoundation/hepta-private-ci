"""One declared Mac engineering process, retained artifacts, no automatic retry."""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import traceback

TASK = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-bounded-partition-primitives-20261217-v1")
PINS = {
    "strict_intervals.py": {
        "bytes": 12547,
        "sha256": "c946e41089631e26c7ed7943d651fcfd336ac129ace8822ca930b4b6da709f0d",
        "git_blob": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc"
    },
    "partition_rows.py": {
        "bytes": 10980,
        "sha256": "165c1509b25bb4fe740cb3920f6c5fa82e609f5e2f2cafe55cb6e28a32a67897",
        "git_blob": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8"
    },
    "STRICT_INTERVALS_PROOF_ZH.md": {
        "bytes": 5226,
        "sha256": "76280233257551474e5826edfee5407cb0a7566d912795d57337652aa87f95c7",
        "git_blob": "22c9b232a7ae303bd400ba345ad2a69d873f90b5"
    },
    "verify_strict_intervals.py": {
        "bytes": 18051,
        "sha256": "88d946af049a030597f8faa984d9d991ff8b29d26618f09b5181715e1a2c77de",
        "git_blob": "6077922082e0dec9707ae0bc76c50302fd7cc620"
    }
}
WALL = 60.0
CLEANUP = 2.0
RSS_LIMIT = 256 * 1024**2
TOTAL_LIMIT = 16 * 1024**2
FINAL_LIMIT = 512 * 1024
PAYLOAD_LIMIT = TOTAL_LIMIT - 3 * FINAL_LIMIT
LOG_LIMIT = 1024**2


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path, limit=1024**2):
    p = path.absolute()
    need(p == p.resolve(strict=True) and not p.is_symlink(), "canonical input")
    s = p.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= limit, "ordinary bounded input")
    raw = p.read_bytes()
    need(len(raw) == s.st_size, "input size changed")
    return raw


def write(path, raw):
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def json_bytes(value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= FINAL_LIMIT, "final JSON reserve exceeded")
    return raw


def publish(path, value, failure_replace=False):
    raw = json_bytes(value)
    if not failure_replace:
        write(path, raw)
    else:
        need(value.get("passed") is False, "only failed receipt may replace")
        temp = path.with_name("receipt.failure.tmp")
        write(temp, raw)
        os.replace(str(temp), str(path))
    fd = os.open(str(path.parent), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def observe(child):
    pid, status, usage = os.wait4(child.pid, os.WNOHANG)
    if not pid:
        return None
    child.returncode = os.waitstatus_to_exitcode(status)
    return usage


def child_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (45, 46))
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current > 15:
        raise RuntimeError("cannot silently replace the fixed nice profile")
    os.nice(15 - current)


def inventory(root, staging_bytes):
    files, total = {}, 0
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "output symlink")
        if path.is_dir():
            continue
        raw = read(path, TOTAL_LIMIT)
        relative = path.relative_to(root).as_posix()
        total += len(raw)
        need(total + staging_bytes <= PAYLOAD_LIMIT, "task payload excludes reserved final JSON capacity")
        files[relative] = identity(raw)
    return {"schema": "hepta.strict-intervals.engineering-artifacts.v1", "files": files,
            "payload_bytes": total, "staging_bytes_excluded_from_file_inventory": staging_bytes,
            "final_json_cap_each": FINAL_LIMIT,
            "total_limit_bytes": TOTAL_LIMIT, "archive_download_not_performed": True}


def validate(result):
    need(result["passed"] is True and result["source_before"] == result["source_after"],
         "child success and unchanged sources")
    need(result["actual_scientific_trials"] == 0 and result["rng_calls"] == 0
         and result["actual_training_artifacts_read"] is False
         and result["statistical_acceptance"] is False, "engineering-only result scope")
    rows = result["groups"]
    need([r["name"] for r in rows] == ["exact_arithmetic", "transcendental_enclosures",
         "normal_cdf_enclosures", "positive_row_extrema", "domain_rejections"]
         and all(r["passed"] is True for r in rows), "fixed five groups")
    need(rows[0]["operation_cases"] == 16 and rows[0]["scalar_cases"] == 8
         and rows[0]["context_cases"] == 1 and rows[1]["cases"] == 11
         and rows[2]["cases"] == 34 and rows[2]["positive_reference_calls"] == 14
         and rows[2]["ratio_levels"] == 427520 and rows[2]["bbp_terms"] == 160
         and rows[3]["lp_cases"] == 4 and rows[3]["physical_rows"] == 1
         and rows[3]["row_cdf_calls"] == 83 and rows[4]["cases"] == 16,
         "fixed declared coverage")
    return {"groups": 5, "basic_operations": 16, "scalars": 8, "contexts": 1,
            "transcendentals": 11, "cdf_checks": 34, "positive_reference_calls": 14,
            "ratio_levels": 427520, "bbp_terms": 160, "lp_cases": 4,
            "physical_rows": 1, "row_cdf_calls": 83, "rejections": 16}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--runner-sha256", required=True)
    args = parser.parse_args()
    source, out = Path(args.source_dir).absolute(), Path(args.output).absolute()
    need(source == TASK / "staged" and out == TASK / "run_01"
         and source == source.resolve(strict=True) and TASK == TASK.resolve(strict=True),
         "fixed new task source/output namespace")
    out.mkdir(mode=0o700)
    record = {"schema": "hepta.strict-intervals.mac-bounded-run.v1", "passed": False,
              "child_launches": 0, "child_reaped": False, "group_absent": False,
              "wall_limit_seconds": WALL, "cleanup_limit_seconds": CLEANUP,
              "rss_limit_bytes": RSS_LIMIT, "rss_enforcement": "observed peak threshold, not a hard AS/cgroup limit",
              "affinity_enforcement": "none on ordinary Mac; child is a serial standard-library program",
              "scientific_executions": 0, "automatic_retry": False}
    child = None
    usage = None
    logs = []
    before = {}
    own = None
    staging_bytes = 0
    deadline = START + WALL
    try:
        need(sys.version_info[:3] == (3, 9, 6) and sys.platform == "darwin"
             and sys.flags.isolated == 1 and sys.flags.optimize == 0
             and sys.dont_write_bytecode is True, "frozen Mac interpreter profile")
        own = read(Path(__file__))
        need(identity(own)["sha256"] == args.runner_sha256, "supervisor source identity")
        staged_paths = list(source.iterdir()) + [TASK / "input_bundle.json", TASK / "source_stage_receipt.json"]
        need({p.name for p in source.iterdir()} == set(PINS) | {"bounded_runner.py", "PROTOCOL_ZH.md"},
             "fixed staged source file closure")
        staging_bytes = sum(len(read(p)) for p in staged_paths)
        need(staging_bytes <= 1024**2, "aggregate retained staging cap")
        record["retained_staging_bytes"] = staging_bytes
        snapshot = out / "source_snapshot"
        snapshot.mkdir(mode=0o700)
        for name, pin in PINS.items():
            raw = read(source / name)
            need(identity(raw) == pin, "pinned source: " + name)
            before[name] = identity(raw)
            write(snapshot / name, raw)
        need(sum(v["bytes"] for v in before.values()) + len(own) <= 1024**2, "source byte budget")
        write(snapshot / "bounded_runner.py", own)
        record["source_before"] = before
        record["runner_source"] = identity(own)
        for name in ("stdout.txt", "stderr.txt"):
            fd = os.open(str(out / name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            logs.append(os.fdopen(fd, "wb", buffering=0))
        need(time.monotonic() < deadline, "deadline before child")
        command = ["/usr/bin/python3", "-I", "-B", str(snapshot / "verify_strict_intervals.py"),
                   "--source-dir", str(snapshot), "--output", str(out / "diagnostics"),
                   "--verifier-sha256", PINS["verify_strict_intervals.py"]["sha256"],
                   "--deadline", str(deadline)]
        env = os.environ.copy()
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                     "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
              start_new_session=True, close_fds=True, preexec_fn=child_limits, env=env)
        record["child_launches"], record["child_pid"] = 1, child.pid
        while True:
            usage = observe(child)
            if usage is not None:
                record["child_reaped"] = True
                break
            need(time.monotonic() < deadline, "whole-phase wall deadline")
            need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "child log cap")
            time.sleep(0.02)
        need(time.monotonic() <= deadline, "late completion observed")
        need(child.returncode == 0, "verifier nonzero exit")
        need(all(os.fstat(f.fileno()).st_size <= LOG_LIMIT for f in logs), "final child log cap")
        need(not alive(child.pid), "owned group survived leader")
        record["group_absent"] = True
        need(usage.ru_maxrss <= RSS_LIMIT, "observed child RSS threshold")
        result = json.loads(read(out / "diagnostics" / "verification.json", 2 * 1024**2))
        record["coverage"] = validate(result)
        expected_child = {name: pin for name, pin in PINS.items() if name != "verify_strict_intervals.py"}
        expected_child["verifier"] = PINS["verify_strict_intervals.py"]
        need(result["source_before"] == expected_child, "child source binding")
        started = json.loads(read(out / "diagnostics" / "started.json", 2 * 1024**2))
        need(started["cpu"] == [45, 46] and started["core"] == [0, 0]
             and started["nice"] == 15 and started["isolated"] == 1 and started["optimize"] == 0,
             "observed child resources")
        record["child_observed"] = started
        record["passed"] = True
    except BaseException as error:
        record["error_type"], record["error"] = type(error).__name__, str(error)
        record["traceback"] = traceback.format_exc()
    finally:
        if child is not None:
            cleanup_start = time.monotonic()
            cleanup_deadline = cleanup_start + CLEANUP
            try:
                if alive(child.pid):
                    record["passed"] = False
                    record["cleanup_signal"] = "SIGKILL"
                    os.killpg(child.pid, signal.SIGKILL)
                while time.monotonic() <= cleanup_deadline:
                    if usage is None:
                        usage = observe(child)
                        record["child_reaped"] = usage is not None
                    if record["child_reaped"] and not alive(child.pid):
                        record["group_absent"] = True
                        break
                    time.sleep(min(0.02, max(0.0, cleanup_deadline - time.monotonic())))
                need(record["child_reaped"] and record["group_absent"]
                     and time.monotonic() <= cleanup_deadline, "original group cleanup not verified")
            except BaseException as error:
                record["passed"] = False
                record["cleanup_error"] = type(error).__name__ + ": " + str(error)
            record["cleanup_elapsed_seconds"] = time.monotonic() - cleanup_start
            record["returncode"] = child.returncode
        for f in logs:
            try:
                os.fsync(f.fileno())
                f.close()
            except BaseException as error:
                record["passed"] = False
                record["log_error"] = type(error).__name__ + ": " + str(error)
        if usage is not None:
            record["child_usage"] = {"user_seconds": usage.ru_utime, "system_seconds": usage.ru_stime,
                "cpu_seconds": usage.ru_utime + usage.ru_stime, "peak_rss_bytes": usage.ru_maxrss,
                "rss_units": "Darwin ru_maxrss bytes"}
            if usage.ru_maxrss > RSS_LIMIT:
                record["passed"] = False
        try:
            after = {name: identity(read(source / name)) for name in PINS}
            snapshots = {name: identity(read(out / "source_snapshot" / name)) for name in PINS}
            need(before == after == snapshots, "original/snapshot source changed")
            need(own is not None and read(Path(__file__)) == own
                 and read(out / "source_snapshot" / "bounded_runner.py") == own, "supervisor changed")
            record["source_after"] = after
        except BaseException as error:
            record["passed"] = False
            record["source_error"] = type(error).__name__ + ": " + str(error)
        try:
            inv = inventory(out, staging_bytes)
            publish(out / "artifact_manifest.json", inv)
        except BaseException as error:
            record["passed"] = False
            record["inventory_error"] = type(error).__name__ + ": " + str(error)
        record["log_bytes"] = {name: (out / name).stat().st_size for name in ("stdout.txt", "stderr.txt")
                               if (out / name).is_file()}
        if any(size > LOG_LIMIT for size in record["log_bytes"].values()):
            record["passed"] = False
            record["log_limit_exceeded"] = True
        parent_usage = resource.getrusage(resource.RUSAGE_SELF)
        record["parent_peak_rss_bytes_before_receipt"] = parent_usage.ru_maxrss
        record["parent_cpu_seconds_before_receipt"] = parent_usage.ru_utime + parent_usage.ru_stime
        if parent_usage.ru_maxrss > RSS_LIMIT:
            record["passed"] = False
        record["elapsed_before_receipt_seconds"] = time.monotonic() - START
        if time.monotonic() > deadline:
            record["passed"] = False
            record["late_publication"] = True
        publish(out / "receipt.json", record)
        if time.monotonic() > deadline and record["passed"]:
            record["passed"] = False
            record["late_publication"] = True
            publish(out / "receipt.json", record, failure_replace=True)
    final_usage = resource.getrusage(resource.RUSAGE_SELF)
    if final_usage.ru_maxrss > RSS_LIMIT and record["passed"]:
        record["passed"], record["parent_rss_exceeded_after_receipt"] = False, True
        publish(out / "receipt.json", record, failure_replace=True)
    print(json.dumps({"passed": record["passed"], "elapsed_seconds": time.monotonic() - START,
                      "parent_peak_rss_bytes_at_summary": final_usage.ru_maxrss,
                      "parent_cpu_seconds_at_summary": final_usage.ru_utime + final_usage.ru_stime,
                      "receipt": str(out / "receipt.json")}), flush=True)
    after_stdout_usage = resource.getrusage(resource.RUSAGE_SELF)
    if record["passed"] and (time.monotonic() > deadline or after_stdout_usage.ru_maxrss > RSS_LIMIT):
        record["passed"], record["late_or_rss_after_stdout"] = False, True
        publish(out / "receipt.json", record, failure_replace=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
