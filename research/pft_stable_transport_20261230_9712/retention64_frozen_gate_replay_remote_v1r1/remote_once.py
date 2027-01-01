"""Remote R1 transport for the unchanged, reviewed frozen-Gate replay."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

ROOT = Path("/dev/shm/pft971240-retention64-frozen-gate-remote-v1r1")
ARCHIVE = Path("/home/qian-qi/.local/state/hepta-compute/jobs/8b2b7cc1cc9f99e738ed2a7dcee856e11199616c367c04746ff625070bdca0e9/outputs/artifacts/pft971240_joint76_retention64_v1/RESULTS_ARCHIVE.zip")
ARCHIVE_PIN = {"bytes": 26850365, "sha256": "1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8"}
FREEZE_PIN = {"bytes": 1644, "sha256": "aa5092f17a4381181a834623fafbb6d3bc6bc2c899f2cf9e6f4c7af3d6774c4d"}
DRIVER_PIN = {"bytes": 29051, "sha256": "99802de01766663d4a128ff2dea9d2cbb83be435d9789a91f9dd788fbf28e3fd"}
SOURCE_NAMES = {"cell_gate_core.py", "cell_gate_replay.py", "replay_retention64.py",
                "PROTOCOL_V1_ZH.md", "DRAFT_STATIC_REVIEW_V1_ZH.md",
                "GATE_REPLAY_CAPSULE_V1.json", "CONSTRUCTOR_ACTUAL.json", "RULES_V1.json",
                "OPERATOR_RESULT.json", "SOURCE_FREEZE_V1.json"}
START = time.monotonic()
RECORD = {"schema": "pft.retention64.frozen-gate-remote-owning.v1r1",
          "completed": False, "status": "entered", "errors": [], "io": {},
          "local_v1_dispatches": 0, "remote_driver_invocations": 0,
          "remote_driver_returned": False, "model_calls": 0,
          "native_gated_forward": False, "rule_or_candidate_changed": False,
          "core_source_changed": False, "automatic_retry": False,
          "original_source_tree": "f60be1ba97e2c21e998d11ee3e8702b00bb29dcc",
          "archive": {**ARCHIVE_PIN, "path": str(ARCHIVE)},
          "remote_root": str(ROOT), "whole_process_cost": None,
          "limits": {"cpu_soft_seconds": 15, "cpu_hard_seconds": 20,
                     "address_space_bytes": 536870912, "one_cpu": True,
                     "nice_at_least": 15, "owning_wall_seconds": 40,
                     "supervisor_timeout_seconds": 40, "stdin_bytes": 1048576,
                     "stderr_receipt_bytes": 65536, "original_stdout_bytes": 262144}}


def need(ok, code):
    if not ok:
        raise ValueError(code)


def bump(key, amount=1):
    RECORD["io"][key] = RECORD["io"].get(key, 0) + amount


def pin(raw):
    bump("hash_calls")
    bump("hash_bytes", len(raw))
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(xs):
        result = {}
        for key, value in xs:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def invalid(_value):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)


def read_small(path, cap):
    bump("file_reads_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "FILE_READ_SHAPE")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            raw = stream.read(cap + 1)
            bump("file_reads_returned")
            bump("file_bytes_returned", len(raw))
            after = os.fstat(stream.fileno())
        need(len(raw) <= cap and (before.st_dev, before.st_ino, before.st_size,
             before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "FILE_READ_CHANGED_OR_CAP")
        bump("file_reads_validated")
        return raw
    finally:
        if fd is not None:
            os.close(fd)


def executable_identity(path):
    bump("executable_hash_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= 33554432,
             "EXECUTABLE_FILE_CAP")
        digest = hashlib.sha256()
        total = 0
        with os.fdopen(fd, "rb") as stream:
            fd = None
            while total <= before.st_size:
                raw = stream.read(min(1048576, before.st_size + 1 - total))
                bump("executable_bytes_returned", len(raw))
                total += len(raw)
                digest.update(raw)
                if not raw:
                    break
            after = os.fstat(stream.fileno())
        need(total == before.st_size and (before.st_dev, before.st_ino, before.st_size,
             before.st_mtime_ns, before.st_ctime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             "EXECUTABLE_CHANGED")
        bump("executable_hash_completed")
        return {"bytes": total, "sha256": digest.hexdigest()}
    finally:
        if fd is not None:
            os.close(fd)


def write_new(path, raw):
    need(len(raw) <= 262144, "SOURCE_FILE_CAP")
    bump("source_writes_attempted")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        position = 0
        while position < len(raw):
            written = os.write(fd, raw[position:])
            need(written > 0, "SOURCE_WRITE_SHORT")
            position += written
            bump("source_bytes_written", written)
        os.fsync(fd)
    finally:
        os.close(fd)
    bump("source_writes_completed")


def configure():
    need(sys.platform == "linux" and sys.implementation.name == "cpython"
         and sys.version_info.major == 3 and 10 <= sys.version_info.minor <= 14
         and sys.flags.isolated == 1 and sys.dont_write_bytecode
         and sys.maxsize == 9223372036854775807 and sys.byteorder == "little"
         and os.uname().machine == "x86_64", "REMOTE_INTERPRETER_CONTRACT")
    need(sys.executable == "/usr/bin/python3", "REMOTE_EXECUTABLE")
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    available = os.sched_getaffinity(0)
    need(bool(available), "CPU_AFFINITY")
    os.sched_setaffinity(0, {min(available)})
    current = os.getpriority(os.PRIO_PROCESS, 0)
    if current < 15:
        os.nice(15-current)
    def deadline(_signum, _frame):
        raise TimeoutError("REMOTE_40S")
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(40)
    return Path(sys.executable).resolve(strict=True)


def perform():
    executable = configure()
    RECORD["runtime"] = {"sys_version": sys.version, "implementation": sys.implementation.name,
                         "version_info": list(sys.version_info[:3]), "executable": sys.executable,
                         "real_executable": str(executable), "byteorder": sys.byteorder,
                         "machine": os.uname().machine, "release": os.uname().release,
                         "cpu_affinity": sorted(os.sched_getaffinity(0)),
                         "nice": os.getpriority(os.PRIO_PROCESS, 0),
                         "scope": "remote R1 identity; not the local CPython3.12.16 execution"}
    RECORD["executable_before"] = executable_identity(executable)
    need(len(sys.argv) == 4 and len(sys.orig_argv) == 8
         and sys.orig_argv[1:4] == ["-I", "-B", "-c"], "OWNING_ARGUMENTS")
    expected_source, expected_payload, expected_bytes_text = sys.argv[1:]
    need(len(expected_source) == len(expected_payload) == 64
         and all(c in "0123456789abcdef" for c in expected_source+expected_payload),
         "OWNING_SHA_FORMAT")
    expected_bytes = int(expected_bytes_text)
    need(str(expected_bytes) == expected_bytes_text and 0 < expected_bytes <= 1048576,
         "STDIN_EXPECTED_BYTES")
    self_raw = sys.orig_argv[4].encode("utf-8")
    need(pin(self_raw)["sha256"] == expected_source, "OWNING_SOURCE_SHA")
    RECORD["owning_source"] = pin(self_raw)
    raw = sys.stdin.buffer.read(expected_bytes+1)
    bump("stdin_bytes_returned", len(raw))
    need(pin(raw) == {"bytes": expected_bytes, "sha256": expected_payload}, "STDIN_IDENTITY")
    RECORD["payload"] = pin(raw)
    payload = parse(raw)
    need(payload["schema"] == "pft.retention64.remote-source-payload.v1r1"
         and payload["source_tree"] == RECORD["original_source_tree"]
         and payload["freeze_identity"] == FREEZE_PIN
         and set(payload["files"]) == SOURCE_NAMES, "SOURCE_PAYLOAD_ROSTER")
    file_bytes = {}
    for name, value in payload["files"].items():
        need(type(value) is str, "SOURCE_TEXT")
        file_bytes[name] = value.encode("utf-8")
    need(pin(file_bytes["SOURCE_FREEZE_V1.json"]) == FREEZE_PIN, "ORIGINAL_FREEZE")
    freeze = parse(file_bytes["SOURCE_FREEZE_V1.json"])
    need(set(freeze["files"]) == SOURCE_NAMES - {"SOURCE_FREEZE_V1.json"}, "FROZEN_ROSTER")
    need(freeze["files"]["replay_retention64.py"] == DRIVER_PIN, "UNCHANGED_DRIVER")
    for name, expected in freeze["files"].items():
        need(pin(file_bytes[name]) == expected, "SOURCE_MEMBER_SHA")
    space = os.statvfs(ROOT.parent)
    need(space.f_bavail*space.f_frsize >= 20971520, "REMOTE_OUTPUT_FREE_SPACE")
    ROOT.mkdir(mode=0o700, exist_ok=False)
    RECORD["source_root_created"] = True
    for name in sorted(file_bytes):
        write_new(ROOT/name, file_bytes[name])
    RECORD["source_files"] = {name: pin(value) for name, value in file_bytes.items()}
    need(time.monotonic()-START < 40, "PRE_REPLAY_DEADLINE")
    driver = ROOT/"replay_retention64.py"
    sys.argv = [str(driver), "--archive", str(ARCHIVE), "--freeze-bytes", "1644",
                "--freeze-sha256", FREEZE_PIN["sha256"], "--out", str(ROOT/"actual_v1")]
    scope = {"__name__": "__main__", "__file__": str(driver), "__package__": None}
    RECORD["remote_driver_invocations"] += 1
    try:
        exec(compile(file_bytes["replay_retention64.py"], str(driver), "exec"), scope)
        code = 0
    except SystemExit as ending:
        need(type(ending.code) is int, "DRIVER_EXIT_CODE_TYPE")
        code = ending.code
    RECORD["remote_driver_returned"] = True
    RECORD["driver_exit_code"] = code
    receipt_path = ROOT/"actual_v1"/"RUN_RECEIPT_V1.json"
    receipt_raw = read_small(receipt_path, 262144)
    receipt = parse(receipt_raw)
    RECORD["driver_receipt"] = pin(receipt_raw)
    RECORD["driver_status"] = receipt.get("status")
    RECORD["driver_outputs"] = receipt.get("outputs")
    RECORD["candidate_routes"] = receipt.get("candidate_routes")
    RECORD["selected_retention_passes"] = receipt.get("selected_retention_passes")
    RECORD["all_selected_retention"] = receipt.get("all_selected_retention")
    RECORD["prior_teacher_evidence"] = receipt.get("prior_teacher_evidence")
    RECORD["executable_after"] = executable_identity(executable)
    need(RECORD["executable_before"] == RECORD["executable_after"], "EXECUTABLE_AFTER_CHANGED")
    need(code == 0 and receipt["completed"] is True and receipt["errors"] == []
         and receipt["model_calls"] == 0 and receipt["native_gated_forward"] is False
         and time.monotonic()-START < 40, "REMOTE_COMPLETION_GATE")
    RECORD["completed"] = True
    RECORD["status"] = receipt["status"]


try:
    perform()
except BaseException as error:
    RECORD["completed"] = False
    RECORD["status"] = "failed"
    RECORD["errors"].append({"type": type(error).__name__, "message": str(error)[:2048]})
finally:
    signal.alarm(0)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    RECORD["cost_before_owning_receipt"] = {
        "wall_seconds": time.monotonic()-START, "user_seconds": usage.ru_utime,
        "system_seconds": usage.ru_stime, "max_rss_KiB": usage.ru_maxrss,
        "scope": "same process including staging and replay; excludes this stderr and final exit"}
    RECORD["supervisor_contract"] = "normal H process_start timeout40/MemoryMax512MiB/CPUQuota100/nice15; its terminal is separately required"
    raw = (json.dumps(RECORD, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")
    if len(raw) > 65536:
        raw = b'{"schema":"pft.retention64.remote-owning-receipt-failed.v1r1","completed":false,"error":"OWNING_RECEIPT_CAP"}\n'
        RECORD["completed"] = False
    position = 0
    while position < len(raw):
        written = os.write(2, raw[position:])
        if written <= 0:
            raise OSError("OWNING_STDERR_WRITE")
        position += written
raise SystemExit(0 if RECORD["completed"] else 1)
