"""Create-only supervisor for one newly frozen finite-catalog qualification.

No target module import. One Popen attempt; timeout/unknown/failure never
causes retry. Child CPU is a waited-child RUSAGE_CHILDREN delta, not an
explicit wait4 API. The complete raw prefix is retained on ordinary failure.
"""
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
import zipfile


def need(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode() + b"\n"


def read_pin(pin):
    path = Path(pin["path"])
    need(path.is_absolute() and not path.is_symlink(), "pinned regular absolute path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        before = os.fstat(source.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size == pin["bytes"], "single-link fixed input")
        raw = source.read(pin["bytes"] + 1)
        after = os.fstat(source.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields), "unchanged read")
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
         "complete pinned input")
    return raw


def save_new(path, obj):
    raw = canonical(obj)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    need(Path(path).read_bytes() == raw, "complete create-only receipt readback")
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_pin(path, maximum):
    need(path.is_file() and not path.is_symlink(), "retained regular file")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             before.st_size <= maximum, "bounded retained file")
        h, size = hashlib.sha256(), 0
        while True:
            block = source.read(1048576)
            if not block:
                break
            size += len(block)
            h.update(block)
        after = os.fstat(source.fileno())
    need(size == before.st_size and all(getattr(before, k) == getattr(after, k)
         for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "unchanged complete retained file")
    return {"bytes": size, "sha256": h.hexdigest()}


def usage_dict(usage):
    return {key: getattr(usage, key) for key in (
        "ru_utime", "ru_stime", "ru_maxrss", "ru_minflt", "ru_majflt", "ru_nswap",
        "ru_inblock", "ru_oublock", "ru_nvcsw", "ru_nivcsw")}


def set_limits(limits, child):
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu"]))
    resource.setrlimit(resource.RLIMIT_AS, tuple(limits["as"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, tuple(limits["fsize"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, tuple(limits["nofile"]))
    if child:
        resource.setrlimit(resource.RLIMIT_NPROC, tuple(limits["nproc"]))
    os.sched_setaffinity(0, set(limits["affinity"]))
    os.setpriority(os.PRIO_PROCESS, 0, limits["nice"])


def main():
    need(len(sys.argv) == 3, "frozen envelope path and whole SHA")
    os.umask(0o077)
    envelope_path, envelope_sha = sys.argv[1:]
    raw_envelope = Path(envelope_path).read_bytes()
    need(hashlib.sha256(raw_envelope).hexdigest() == envelope_sha, "frozen envelope SHA")
    envelope = json.loads(raw_envelope)
    need(envelope["schema"] == "hepta.saved-policy-catalog.local-envelope.v1",
         "fixed independent local envelope")
    parent_start = time.monotonic()
    set_limits(envelope["parent_limits"], False)
    def parent_alarm(signum, frame):
        raise TimeoutError("frozen parent wall ceiling")
    signal.signal(signal.SIGALRM, parent_alarm)
    signal.setitimer(signal.ITIMER_REAL, envelope["parent_wall_seconds"])
    protocol_raw = read_pin(envelope["protocol"])
    protocol = json.loads(protocol_raw)
    need(protocol["scientific_key"] == envelope["scientific_key"], "same scientific key")
    need(protocol["execution"] == envelope["execution"], "same exact execution paths")
    need(protocol["expected_child_profile"] == envelope["expected_child_profile"],
         "same child profile")
    need(protocol["interpreter"] == envelope["interpreter"], "same interpreter identity")
    need(protocol["expected_child_profile"]["cpu"] == envelope["child_limits"]["cpu"] and
         protocol["expected_child_profile"]["as"] == envelope["child_limits"]["as"] and
         protocol["expected_child_profile"]["fsize"] == envelope["child_limits"]["fsize"] and
         protocol["expected_child_profile"]["nofile"] == envelope["child_limits"]["nofile"] and
         protocol["expected_child_profile"]["nproc"] == envelope["child_limits"]["nproc"] and
         protocol["expected_child_profile"]["affinity"] == envelope["child_limits"]["affinity"] and
         protocol["expected_child_profile"]["nice"] == envelope["child_limits"]["nice"],
         "profile agrees with actual preexec limits")
    # Check inherited hard limits before any new claim or Popen attempt.
    for resource_name in ("cpu", "as", "fsize", "nofile"):
        parent_pair = envelope["parent_limits"][resource_name]
        child_pair = envelope["child_limits"][resource_name]
        need(len(parent_pair) == len(child_pair) == 2 and
             all(type(v) is int and v > 0 for v in parent_pair + child_pair) and
             child_pair[0] <= child_pair[1] <= parent_pair[1],
             "child hard limit must not exceed inherited parent hard: " + resource_name)
    need(set(envelope["child_limits"]["affinity"]) <= set(envelope["parent_limits"]["affinity"]) and
         envelope["child_limits"]["nice"] >= envelope["parent_limits"]["nice"],
         "no affinity or priority expansion")
    for pin in envelope["prior_failure_pins"]:
        read_pin(pin)
    need(str(Path(sys.executable).resolve()) == envelope["interpreter"]["path"],
         "actual frozen interpreter path")
    read_pin(envelope["interpreter"])
    read_pin(envelope["parent_source"])
    read_pin(envelope["entry_source"])
    need(str(Path(__file__)) == envelope["parent_source"]["path"], "actual parent source path")
    frozen_pins = [envelope["protocol"], envelope["parent_source"], envelope["entry_source"]]
    frozen_pins.extend(protocol["sources"])
    frozen_pins.extend(protocol["inputs"].values())
    frozen_pins.extend(envelope["prior_failure_pins"])
    before_pins = []
    for pin in frozen_pins:
        read_pin(pin)
        before_pins.append({"path": pin["path"], "bytes": pin["bytes"], "sha256": pin["sha256"]})
    execution = envelope["execution"]
    root = Path(execution["root"])
    claim = Path(execution["claim"])
    need(not root.exists() and not root.is_symlink() and not claim.exists() and
         not claim.is_symlink(), "unique execution and durable claim are absent")
    need(root.is_absolute() and claim.is_absolute(), "absolute create-only execution paths")
    claim_pin = save_new(claim, {"schema": "hepta.unique-scientific-claim.v1",
        "scientific_key": envelope["scientific_key"], "envelope_sha256": envelope_sha,
        "protocol_sha256": envelope["protocol"]["sha256"],
        "parent_pid": os.getpid(), "new_independent_execution": True,
        "old_science_or_unknown_task_replayed": False,
        "automatic_retry_authorized": False})
    root.mkdir(mode=0o700)
    control = root / "control"
    control.mkdir(mode=0o700)
    save_new(control / "CLAIM_COPY.json", json.loads(claim.read_bytes()))
    save_new(control / "PREEXEC_BYTE_BINDING.json", {"files": before_pins,
        "interpreter": envelope["interpreter"], "envelope_sha256": envelope_sha})
    argv = [envelope["interpreter"]["path"], "-I", "-S", "-B", "-u",
            envelope["entry_source"]["path"], envelope["protocol"]["path"],
            envelope["protocol"]["sha256"], execution["entry_record"]]
    need(argv == envelope["child_argv"], "exact frozen child argv")
    receipt = {"schema": "hepta.saved-policy-catalog.process-receipt.v1",
        "scientific_key": envelope["scientific_key"], "protocol_sha256": envelope["protocol"]["sha256"],
        "envelope_sha256": envelope_sha, "child_argv": argv,
        "claim_pin": claim_pin, "Popen_attempts": 0, "child_pid": None,
        "child_returncode": None, "child_timeout": False, "launch_error": None,
        "unknown_launch_outcome": False, "source_and_input_ending_readback": False,
        "entry_ending_guards_passed": False, "overall_passed": False}
    save_new(control / "LAUNCH_INTENT.json", {"scientific_key": envelope["scientific_key"],
        "child_argv": argv, "child_limits": envelope["child_limits"],
        "child_wall_seconds": envelope["child_wall_seconds"], "Popen_attempt": 1})
    child_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    launch_wall = time.monotonic()
    process = None
    stdout_path, stderr_path = control / "STDOUT.log", control / "STDERR.log"
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            receipt["Popen_attempts"] = 1
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd="/", env={"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC"},
                close_fds=True, start_new_session=True,
                preexec_fn=lambda: set_limits(envelope["child_limits"], True))
            receipt["child_pid"] = process.pid
            save_new(control / "CHILD_STARTED.json", {"pid": process.pid,
                "Popen_attempt": 1, "scientific_execution_confirmed_by_this_record": False})
            try:
                receipt["child_returncode"] = process.wait(timeout=envelope["child_wall_seconds"])
            except subprocess.TimeoutExpired:
                receipt["child_timeout"] = True
                os.killpg(process.pid, signal.SIGKILL)
                receipt["child_returncode"] = process.wait(timeout=5)
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    except BaseException as error:
        receipt["launch_error"] = type(error).__name__ + ": " + str(error)
        if process is None and receipt["Popen_attempts"]:
            receipt["unknown_launch_outcome"] = True
        if process is not None:
            try:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                receipt["child_returncode"] = process.wait(timeout=5)
            except BaseException as cleanup_error:
                receipt["cleanup_error"] = type(cleanup_error).__name__ + ": " + str(cleanup_error)
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["Popen_wait_wall_seconds"] = time.monotonic() - launch_wall
        receipt["child_usage_before"] = usage_dict(child_before)
        receipt["child_usage_after"] = usage_dict(after)
        receipt["waited_child_rusage_user_seconds"] = after.ru_utime - child_before.ru_utime
        receipt["waited_child_rusage_system_seconds"] = after.ru_stime - child_before.ru_stime
        receipt["child_cpu_measurement"] = "RUSAGE_CHILDREN before/after delta; Popen constructor may internally wait on preexec failure; external Popen.wait only after constructor returns; no explicit wait4 call"
    try:
        for pin in frozen_pins:
            read_pin(pin)
        read_pin(envelope["interpreter"])
        need(Path(envelope_path).read_bytes() == raw_envelope, "ending envelope bytes")
        need(file_pin(claim, 65536)["sha256"] == claim_pin["sha256"], "unchanged durable claim")
        receipt["source_and_input_ending_readback"] = True
    except BaseException as error:
        receipt["ending_readback_error"] = type(error).__name__ + ": " + str(error)
    entry_path = Path(execution["entry_record"])
    result_path = Path(execution["scientific_output"]) / "RESULT.json"
    try:
        if entry_path.is_file():
            need(entry_path.stat().st_size <= 1048576, "bounded entry receipt")
            entry = json.loads(entry_path.read_bytes())
            receipt["entry_ending_guards_passed"] = entry["ending_guards_passed"] is True
            receipt["entry_exit_code"] = entry["exit_code"]
            receipt["entry_worker_started"] = entry["worker_started"]
        if result_path.is_file():
            need(result_path.stat().st_size <= protocol["output_limits"]["per_file_bytes"],
                 "bounded original worker result")
            result = json.loads(result_path.read_bytes())
            receipt["worker_status"] = result["status"]
            receipt["worker_passed"] = result["worker_passed"] is True
    except BaseException as error:
        receipt["result_read_error"] = type(error).__name__ + ": " + str(error)
    receipt["overall_passed"] = bool(receipt["child_returncode"] == 0 and
        not receipt["child_timeout"] and receipt["launch_error"] is None and
        receipt["source_and_input_ending_readback"] and receipt["entry_ending_guards_passed"] and
        receipt.get("entry_exit_code") == 0 and receipt.get("worker_passed") is True)
    receipt["parent_rusage_self"] = usage_dict(resource.getrusage(resource.RUSAGE_SELF))
    receipt["parent_elapsed_wall_seconds"] = time.monotonic() - parent_start
    save_new(control / "PROCESS_RECEIPT.json", receipt)
    retained = []
    retained_bytes = 0
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "no output symlinks")
        if path.is_file():
            pin = file_pin(path, envelope["retention_limits"]["per_file_bytes"])
            retained_bytes += pin["bytes"]
            need(retained_bytes <= envelope["retention_limits"]["raw_total_bytes"],
                 "bounded retained raw prefix")
            retained.append({"path": str(path.relative_to(root)), **pin})
    save_new(root / "RETAINED_FILES.json", {"files": retained, "total_bytes": retained_bytes,
        "hard_kill_prefix_not_whole_qualification": receipt["child_returncode"] != 0,
        "retention_manifest_self_excluded": True})
    archive = root / "OUTPUTS.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as target:
        for pin in retained:
            target.write(root / pin["path"], "actual/" + pin["path"])
        target.write(root / "RETAINED_FILES.json", "actual/RETAINED_FILES.json")
        target.writestr("frozen/ENVELOPE_FROZEN.json", raw_envelope)
        target.writestr("frozen/PROTOCOL_FROZEN.json", protocol_raw)
        target.writestr("frozen/run_once.py", read_pin(envelope["parent_source"]))
        target.writestr("frozen/scientific_entry.py", read_pin(envelope["entry_source"]))
        for pin in protocol["sources"]:
            target.writestr("frozen/source/" + pin["module"] + ".py", read_pin(pin))
        for name, pin in protocol["inputs"].items():
            target.writestr("frozen/inputs/" + name, read_pin(pin))
        for pin in envelope["prior_failure_pins"]:
            target.writestr("frozen/prior/" + pin["name"], read_pin(pin))
    archive_pin = file_pin(archive, envelope["retention_limits"]["archive_bytes"])
    save_new(root / "ARCHIVE_RECEIPT.json", {"archive": {"path": "OUTPUTS.zip", **archive_pin},
        "complete_original_inputs_and_sources_included": True,
        "interpreter_bytes_included": False, "interpreter_pin": envelope["interpreter"],
        "parent_rusage_self_after_retention": usage_dict(resource.getrusage(resource.RUSAGE_SELF)),
        "parent_wall_after_retention": time.monotonic() - parent_start})
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"scientific_key": envelope["scientific_key"],
                      "execution_root": str(root), "overall_passed": receipt["overall_passed"],
                      "child_returncode": receipt["child_returncode"],
                      "child_timeout": receipt["child_timeout"],
                      "worker_status": receipt.get("worker_status"),
                      "archive": archive_pin}, sort_keys=True), flush=True)
    return 0 if receipt["overall_passed"] else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(json.dumps({"parent_error": type(error).__name__ + ": " + str(error),
                          "automatic_retry_authorized": False}, sort_keys=True), flush=True)
        raise SystemExit(2)
