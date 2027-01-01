"""One admitted Rust 1.96.0 build and the twelve new raw-sidecar controls only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time
import zipfile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
import owned_children as OWN

REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
BASE_COMMIT = "92d7285263766dce888f7d18ec46f4e5f1960fa1"
NAMESPACE = "pft971240-f32-raw-sidecar-actions-v2"
TOOLCHAIN = "1.96.0-x86_64-unknown-linux-gnu"
FILTER = "durable_control::f32_raw::tests::"
MiB = 1 << 20
DISK_CAP = 8 << 30
ARCHIVE_CAP = 128 << 20
REPORT_CAP = 1 << 20
OUT = ART = PUBLIC = BASE = None
DEADLINE = None
BINDING = None
OVERLAY_DONE = False
START = time.monotonic()
PARENT_CPU = time.process_time()
REPORT = {
    "schema": "pft.f32-raw.sidecar.actions.receipt.v2",
    "namespace": NAMESPACE, "completed": False, "controls_passed": False,
    "phases": [], "errors": [], "io": {}, "source_unchanged": False,
    "inventory_complete": False, "terminal_unknown": False,
    "control_attempts": 0, "model_calls": 0, "native_calls": 0,
    "H_calls": 0, "old_controls_executed": 0, "automatic_retry": False,
    "original_workspace_preserved": None, "original_lock_preserved": None,
    "workspace_postcheck": {"status": "not_reached"},
    "lock_postcheck": {"status": "not_reached"},
    "checkout_cpu_rss_bytes_transferred": None,
    "actual_network_bytes_including_retries_or_resumes": None,
    "setup_build_controls_costs_separate": True,
    "power_loss_proof": False, "real_model_owner_adoption": False,
}

def need(ok, code):
    if not ok:
        raise ValueError(code)

def tick(deadline=None):
    limit = DEADLINE if deadline is None else min(DEADLINE, deadline)
    need(time.monotonic() <= limit, "WALL_DEADLINE")

def bump(name, amount=1):
    REPORT["io"][name] = REPORT["io"].get(name, 0) + amount

def failure(error):
    row = {"type": type(error).__name__}
    if isinstance(error, ValueError) and str(error).isascii():
        row["code"] = str(error)[:128]
    if isinstance(error, OSError):
        row["errno"] = error.errno
    return row

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def read(path, cap, pin=None, keep=True):
    tick()
    bump("read_open_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump("read_open_returned")
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "READ_TYPE_SIZE")
        digest, parts, total = hashlib.sha256(), [], 0
        while True:
            tick()
            bump("read_attempted")
            block = os.read(fd, min(65536, cap - total + 1))
            bump("read_returned")
            bump("read_bytes_returned", len(block))
            if not block:
                break
            total += len(block)
            need(total <= cap, "READ_CAP")
            digest.update(block)
            if keep:
                parts.append(block)
        after = os.fstat(fd)
        fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size,
                            s.st_mtime_ns, s.st_ctime_ns)
        need(fields(before) == fields(after) and total == before.st_size, "READ_CHANGED")
        seen = {"bytes": total, "sha256": digest.hexdigest()}
        if pin is not None:
            need(seen == {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "READ_PIN")
        bump("read_validated")
        return b"".join(parts) if keep else None, seen
    finally:
        os.close(fd)
        bump("read_close_returned")

def write_new(path, data, cap):
    tick()
    need(len(data) <= cap, "WRITE_CAP")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    bump("write_open_attempted")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    bump("write_open_returned")
    try:
        offset = 0
        while offset < len(data):
            tick()
            bump("write_attempted")
            n = os.write(fd, memoryview(data)[offset:])
            bump("write_returned")
            bump("write_bytes_returned", n)
            need(n > 0, "SHORT_WRITE")
            offset += n
        os.fsync(fd)
        bump("file_fsync_returned")
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
        bump("directory_fsync_returned")
    finally:
        os.close(directory)

def json_new(path, value, cap=REPORT_CAP):
    write_new(path, encode(value), cap)

def disk_usage():
    total, count, todo = 0, 0, [OUT]
    while todo:
        folder = todo.pop()
        with os.scandir(folder) as entries:
            for item in entries:
                count += 1
                if count % 1024 == 0:
                    tick()
                need(count <= 400000, "DISK_ENTRY_CAP")
                s = item.stat(follow_symlinks=False)
                if stat.S_ISDIR(s.st_mode):
                    todo.append(Path(item.path))
                elif stat.S_ISREG(s.st_mode):
                    total += s.st_size
                elif stat.S_ISLNK(s.st_mode):
                    need(Path(item.path).resolve(strict=False).is_relative_to(OUT),
                         "TASK_LINK_SCOPE")
                else:
                    need(False, "TASK_FILE_TYPE")
                need(total <= DISK_CAP, "TASK_DISK_CAP")
    return {"logical_bytes": total, "entries": count,
            "hard_aggregate_disk_quota": False, "polling_observation": True}

def child_limits(cpu, memory, file_cap):
    def apply():
        os.umask(0o077)
        available = sorted(os.sched_getaffinity(0))
        need(bool(available), "CPU_AFFINITY")
        os.sched_setaffinity(0, {available[0]})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
        resource.setrlimit(resource.RLIMIT_CPU, cpu)
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_cap, file_cap))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    return apply

def phase(name, argv, env, cwd, wall, cpu, memory, file_cap, log_cap):
    tick()
    need(len(REPORT["phases"]) < 12 and not OWN.children(), "PHASE_OR_CHILD_COUNT")
    need(name not in [p["name"] for p in REPORT["phases"]], "NO_PHASE_RETRY")
    row = {"name": name, "argv": argv, "cwd": str(cwd),
           "start_attempted": False, "handle_returned": False,
           "primary_terminal_received": False, "terminal_unknown": False,
           "wait4": [], "errors": [], "wall_limit_seconds": wall,
           "limits": {"cpu_soft_hard_seconds_per_process": list(cpu),
                      "address_space_bytes": memory, "per_file_bytes": file_cap,
                      "one_cpu_affinity": True, "nice_minimum": 15},
           "stdout_cap": log_cap, "stderr_cap": log_cap,
           "automatic_retry": False}
    REPORT["phases"].append(row)
    outpath = ART / "logs" / (name + ".stdout")
    errpath = ART / "logs" / (name + ".stderr")
    begun = time.monotonic()
    limit = min(DEADLINE, begun + wall)
    process = outstream = errstream = None
    try:
        outstream = outpath.open("xb")
        errstream = errpath.open("xb")
        row["start_attempted"] = True
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=outstream, stderr=errstream, close_fds=True, start_new_session=True,
            preexec_fn=child_limits(cpu, memory, file_cap))
        row["handle_returned"] = True
        row["pid"] = process.pid
        last_disk = 0.0
        for _ in range(15000):
            tick(limit)
            terminal = OWN.retain_wait(row, os.wait4(process.pid, os.WNOHANG), "normal_poll")
            tick(limit)
            need(outpath.stat().st_size <= log_cap and errpath.stat().st_size <= log_cap,
                 "PHASE_LOG_CAP")
            now = time.monotonic()
            if now - last_disk >= 5.0:
                row["disk_last"] = disk_usage()
                last_disk = time.monotonic()
            tick(limit)
            if terminal:
                process.returncode = row["primary_exit_code"]
                need(not OWN.children(), "ADOPTED_CHILD_AFTER_PRIMARY")
                break
            time.sleep(min(0.05, max(0.0, limit - time.monotonic())))
        else:
            need(False, "WAIT_POLL_CAP")
        need(row.get("primary_exit_code") == 0, "CHILD_EXIT")
    except BaseException as error:
        row["errors"].append(failure(error))
    finally:
        try:
            OWN.cleanup(row, process, 5.0)
        except BaseException as error:
            row.update(terminal_unknown=True, complete_owned_cost_available=False,
                       whole_owned_cpu_seconds=None)
            row.setdefault("cleanup_errors", []).append(failure(error))
        for stream in (outstream, errstream):
            if stream is not None:
                try:
                    stream.flush()
                    os.fsync(stream.fileno())
                    stream.close()
                except BaseException as error:
                    row["errors"].append({"stage": "log_close", **failure(error)})
        row["wall_seconds_through_cleanup"] = time.monotonic() - begun
        for key, path in (("stdout", outpath), ("stderr", errpath)):
            if path.exists() and not path.is_symlink():
                try:
                    _, row[key] = read(path, log_cap, keep=False)
                except BaseException as error:
                    row["errors"].append({"stage": key + "_identity", **failure(error)})
        row["completed"] = (not row["errors"] and not row.get("cleanup_errors")
            and row.get("primary_exit_code") == 0
            and row.get("complete_owned_cost_available") is True
            and not row["terminal_unknown"])
        REPORT["terminal_unknown"] |= row["terminal_unknown"]
        json_new(ART / ("PHASE_" + name + ".json"), row)
    need(row["completed"], "PHASE_FAILED_" + name)
    return row

def metadata_phase(name, argv, env, cwd):
    phase(name, argv, env, cwd, 20, (10, 15), 512 * MiB, 16 * MiB, MiB)
    return read(ART / "logs" / (name + ".stdout"), MiB)[0]

def pin_package(freeze_sha):
    raw, identity = read(SOURCE / "SOURCE_FREEZE_ACTIONS_V2.json", MiB)
    need(identity["sha256"] == freeze_sha, "ACTIONS_FREEZE_SHA")
    freeze = json.loads(raw)
    need(freeze["schema"] == "pft.f32-raw.sidecar.actions.freeze.v2", "FREEZE_SCHEMA")
    checked = []
    for item in freeze["files"]:
        p = Path(item["path"])
        need(not p.is_absolute() and ".." not in p.parts, "FREEZE_PATH")
        data, seen = read(SOURCE / p, 2 * MiB, item)
        checked.append({"path": str(p), **seen})
        write_new(ART / "prepared" / p, data, 2 * MiB)
    write_new(ART / "prepared" / "SOURCE_FREEZE_ACTIONS_V2.json", raw, MiB)
    REPORT["prepared_sources_before"] = checked

def verify_sources(stage):
    rows = []
    for entry in BINDING["unchanged_files"] + BINDING["candidate_files"]:
        _, seen = read(BASE / entry["path"], 2 * MiB, keep=False)
        expected = {"bytes": entry["bytes"], "sha256": entry["sha256"]}
        equal = seen == expected
        if stage == "final" and entry["path"] == "codex-rs/Cargo.lock":
            REPORT["original_lock_preserved"] = equal
            REPORT["lock_postcheck"] = {"status": "matched" if equal else "mismatched",
                                       "stage": stage, "expected": expected, "observed": seen}
        need(equal, "READ_PIN")
        rows.append({"path": entry["path"], **seen})
    json_new(ART / ("SOURCE_" + stage + ".json"), rows)
    return rows

def overlay():
    global OVERLAY_DONE
    for item in BINDING["unchanged_files"] + BINDING["modified_originals"]:
        data, seen = read(BASE / item["path"], 2 * MiB, item)
        write_new(ART / "baseline_originals" / item["path"], data, 2 * MiB)
    for item in BINDING["candidate_files"]:
        dst = BASE / item["path"]
        data, _ = read(SOURCE / "candidate" / item["path"], 2 * MiB, item)
        if item["kind"] == "modified_existing":
            part = dst.with_name(dst.name + ".pft-sidecar-overlay-new")
            write_new(part, data, 2 * MiB)
            os.replace(part, dst)
            directory = os.open(dst.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        else:
            write_new(dst, data, 2 * MiB)
    OVERLAY_DONE = True
    REPORT["sources_after_overlay"] = verify_sources("after_overlay")

def check_status(data, modified, final=False):
    rows = data.decode("utf-8").split("\0")
    rows = [s for s in rows if s]
    if not modified:
        need(rows == [], "BASELINE_WORKTREE_NOT_CLEAN")
        return
    expected = set((" M " if x["kind"] == "modified_existing" else "?? ") + x["path"]
                   for x in BINDING["candidate_files"])
    equal = set(rows) == expected and len(rows) == len(expected)
    if final:
        REPORT["original_workspace_preserved"] = equal
        REPORT["workspace_postcheck"] = {
            "status": "matched" if equal else "mismatched",
            "stage": "source_after_controls", "observed_changed_paths": rows,
            "expected_changed_paths": sorted(expected)}
    need(equal, "UNEXPECTED_SOURCE_DELTA")

def build_executable():
    raw, _ = read(ART / "logs" / "build.stdout", 8 * MiB)
    values, found = [], []
    for line in raw.splitlines():
        if not line:
            continue
        need(len(values) < 30000, "CARGO_JSON_RECORD_CAP")
        item = json.loads(line)
        values.append(item)
        if (item.get("reason") == "compiler-artifact"
                and item.get("target", {}).get("name") == "codex_hepta_infer_core"
                and item.get("profile", {}).get("test") is True
                and item.get("executable") is not None):
            found.append(item)
    need(len(found) == 1, "EXACT_TEST_EXECUTABLE")
    path = Path(found[0]["executable"]).resolve(strict=True)
    need(path.is_relative_to(OUT / "target") and path.is_file()
         and not path.is_symlink(), "EXECUTABLE_SCOPE")
    payload, identity = read(path, 64 * MiB)
    write_new(ART / "compiled" / "codex_hepta_infer_core_tests.bin", payload, 64 * MiB)
    REPORT["compiler_executable"] = {"path": str(path), **identity,
                                     "cargo_artifact": found[0]}
    return path, identity

def validate_controls():
    stdout, _ = read(ART / "logs" / "controls.stdout", MiB)
    text = stdout.decode("utf-8")
    need("running 13 tests" in text and
         "test result: ok. 12 passed; 0 failed; 1 ignored;" in text, "LIBTEST_COUNTS")
    printed = []
    for line in text.splitlines():
        marker = "F32_RAW_CONTROL "
        if marker in line:
            printed.append(json.loads(line.split(marker, 1)[1]))
    need(len(printed) == 12, "CONTROL_STDOUT_RECORDS")
    records = []
    for case in BINDING["cases"]:
        raw, identity = read(ART / "cases" / case["directory"] / "CASE_RESULT.json", 32768)
        item = json.loads(raw)
        need(item["schema"] == "hepta.f32_raw.filesystem_control.v1"
             and item["name"] == case["result_name"] and item["status"] == "passed"
             and item["model_calls"] == 0 and item["native_calls"] == 0
             and item["authority_claim"] is False, "CASE_RESULT")
        need(sum(p == item for p in printed) == 1, "CASE_STDOUT_BINDING")
        if case["directory"].startswith("after_"):
            f = item["facts"]
            need(f["signal"] == 9 and f["signals_sent"] == 1
                 and f["producer_callbacks"] == 0 and f["automatic_replay"] is False
                 and f["child_cpu_us"] is None and f["child_peak_rss_bytes"] is None,
                 "CRASH_CHILD_TERMINAL")
        records.append({"directory": case["directory"], "identity": identity, "result": item})
    REPORT["control_results"] = records
    REPORT["control_counts"] = {"passed": 12, "failed": 0, "ignored_child_entry": 1,
                                "owned_sigkill_children": 4, "model_calls": 0, "native_calls": 0}
    REPORT["controls_passed"] = True

class CappedWriter:
    def __init__(self, stream):
        self.stream = stream
    def write(self, data):
        need(self.stream.tell() + len(data) <= ARCHIVE_CAP, "ARCHIVE_CAP")
        n = self.stream.write(data)
        bump("archive_bytes_returned", n)
        return n
    def tell(self):
        return self.stream.tell()
    def seek(self, *args):
        return self.stream.seek(*args)
    def flush(self):
        return self.stream.flush()

def archive():
    need(not OWN.children(), "ARCHIVE_REQUIRES_EMPTY_OWNED_TREE")
    rows, files, pending = [], [], [ART]
    total, count, case_bytes = 0, 0, 0
    while pending:
        folder = pending.pop()
        for path in sorted(folder.iterdir(), key=lambda p: p.name):
            tick()
            count += 1
            need(count <= 2048, "ARTIFACT_ENTRY_CAP")
            s = path.lstat()
            rel = path.relative_to(ART).as_posix()
            if stat.S_ISDIR(s.st_mode):
                pending.append(path)
            elif stat.S_ISREG(s.st_mode):
                _, identity = read(path, 64 * MiB, keep=False)
                total += identity["bytes"]
                if rel.startswith("cases/"):
                    case_bytes += identity["bytes"]
                need(case_bytes <= 16 * MiB and total <= 120 * MiB, "RETAINED_FILES_CAP")
                rows.append({"path": rel, "kind": "regular", "mode": stat.S_IMODE(s.st_mode),
                             "nlink": s.st_nlink, "device": s.st_dev, "inode": s.st_ino,
                             **identity})
                files.append((path, rel, identity))
            elif stat.S_ISLNK(s.st_mode):
                # Preserve exact link text in the manifest; never follow it or
                # create an active absolute symlink inside the portable archive.
                target = os.readlink(path)
                need(len(os.fsencode(target)) <= 4096 and
                     path.resolve(strict=True).is_relative_to(ART / "cases"), "CASE_LINK_SCOPE")
                rows.append({"path": rel, "kind": "symlink", "target": target,
                             "target_bytes_hex": os.fsencode(target).hex(),
                             "mode": stat.S_IMODE(s.st_mode)})
            else:
                need(False, "ARTIFACT_FILE_TYPE")
    inventory = {"schema": "pft.f32-raw.sidecar.actual.filesystem.v1",
                 "inventory_complete": True, "regular_bytes": total,
                 "case_logical_bytes": case_bytes, "entries": rows,
                 "snapshot_only_when_terminal_unknown": REPORT["terminal_unknown"],
                 "symlink_text_preserved_without_follow": True,
                 "hardlinked_paths_each_retain_full_bytes": True}
    encoded = encode(inventory)
    need(len(encoded) <= 2 * MiB, "INVENTORY_CAP")
    write_new(PUBLIC / "FILESYSTEM_ENTRIES.json", encoded, 2 * MiB)
    part = PUBLIC / "RESULTS_ARCHIVE.zip.part"
    with part.open("xb") as handle:
        cap = CappedWriter(handle)
        with zipfile.ZipFile(cap, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            z.writestr("FILESYSTEM_ENTRIES.json", encoded)
            for path, name, identity in files:
                tick()
                raw, seen = read(path, 64 * MiB, identity)
                z.writestr(name, raw)
        handle.flush()
        os.fsync(handle.fileno())
    final = PUBLIC / "RESULTS_ARCHIVE.zip"
    os.replace(part, final)
    fd = os.open(PUBLIC, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    _, REPORT["archive"] = read(final, ARCHIVE_CAP, keep=False)
    REPORT["archive"]["filename"] = final.name
    REPORT["archive"]["members"] = len(files) + 1
    REPORT["inventory_complete"] = True

def alarm_handler(_signum, _frame):
    raise TimeoutError("OWNER_WALL")

def execute(args):
    global OUT, ART, PUBLIC, BASE, DEADLINE, BINDING
    need(sys.version_info >= (3, 11) and sys.flags.isolated == 1
         and sys.flags.dont_write_bytecode == 1 and sys.flags.no_site == 1,
         "SUPERVISOR_FLAGS")
    need(platform.system() == "Linux" and platform.machine() == "x86_64",
         "LINUX_X86_64")
    need(os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
         and os.environ.get("GITHUB_REF") == REF
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "ACTIONS_CONTEXT")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    need(re.fullmatch(r"[0-9]{1,24}", run_id) is not None, "RUN_ID")
    root = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    BASE = workspace / "production"
    need(SOURCE.is_relative_to(workspace / "prepared"), "PREPARED_SOURCE_SCOPE")
    OUT = root / (NAMESPACE + "-" + run_id)
    OUT.mkdir(mode=0o700)
    ART, PUBLIC = OUT / "retained", OUT / "public"
    for path in (ART, PUBLIC, ART / "logs", ART / "cases", OUT / "target",
                 OUT / "cargo_home", OUT / "rustup_home", OUT / "tmp"):
        path.mkdir(mode=0o700)
    DEADLINE = time.monotonic() + 1730
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(1730)
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.nice(15 - os.getpriority(os.PRIO_PROCESS, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_AS, (8 << 30, 8 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (1800, 1830))
    resource.setrlimit(resource.RLIMIT_FSIZE, (512 * MiB, 512 * MiB))
    REPORT["context"] = {"repository": REPOSITORY, "ref": REF,
                         "commit": os.environ.get("GITHUB_SHA"), "run_id": run_id,
                         "run_attempt": 1, "provider": "github_actions"}
    admission_raw, admission_identity = read(SOURCE / "ADMISSION.json", 65536)
    need(admission_identity["sha256"] == args.admission_sha, "ADMISSION_SHA")
    admission = json.loads(admission_raw)
    need(admission["schema"] == "pft.f32-raw.sidecar.actions.admission.v2"
         and admission["authorized"] is True and admission["namespace"] == NAMESPACE
         and admission["base_commit"] == BASE_COMMIT
         and admission["candidate_tree"] == "45840cac9555eecefd63b701d122961713cc67f5",
         "ADMISSION")
    event_raw, _ = read(Path(os.environ["GITHUB_EVENT_PATH"]), 2 * MiB)
    event = json.loads(event_raw)
    need(event["before"] == admission["expected_before"]
         and re.fullmatch(r"[0-9a-f]{40}", admission["expected_before"]) is not None
         and event["after"] == os.environ["GITHUB_SHA"] and event["ref"] == REF
         and event.get("forced") is False and event.get("deleted") is False, "FRESH_PUSH")
    REPORT["admission"] = {"identity": admission_identity, "value": admission}
    REPORT["runtime"] = {"python": sys.version, "executable": sys.executable,
                         "affinity": sorted(os.sched_getaffinity(0)),
                         "nice": os.getpriority(os.PRIO_PROCESS, 0)}
    json_new(ART / "INTENT.json", REPORT)
    pin_package(args.freeze_sha)
    BINDING = json.loads(read(SOURCE / "BASELINE_BINDINGS_V2.json", MiB)[0])
    need(BINDING["commit"] == BASE_COMMIT and len(BINDING["candidate_files"]) == 5
         and len(BINDING["cases"]) == 12, "BASELINE_BINDING")
    need(os.statvfs(OUT).f_bavail * os.statvfs(OUT).f_frsize >= 10 << 30, "FREE_DISK")
    REPORT["ownership"] = OWN.enable()
    rustup_name = shutil.which("rustup")
    git_name = shutil.which("git")
    need(rustup_name is not None and git_name is not None, "PREINSTALLED_SETUP_TOOLS")
    rustup, git = Path(rustup_name).resolve(strict=True), Path(git_name).resolve(strict=True)
    _, REPORT["rustup_executable"] = read(rustup, 64 * MiB, keep=False)
    _, REPORT["git_executable"] = read(git, 64 * MiB, keep=False)
    env = {key: os.environ[key] for key in ("HOME", "USER", "LOGNAME", "LANG") if key in os.environ}
    env.update({"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8",
        "TMPDIR": str(OUT / "tmp"), "CARGO_HOME": str(OUT / "cargo_home"),
        "RUSTUP_HOME": str(OUT / "rustup_home"), "RUSTUP_DIST_SERVER": "https://static.rust-lang.org",
        "RUSTUP_UPDATE_ROOT": "https://static.rust-lang.org/rustup",
        "RUSTUP_MAX_RETRIES": "0", "CARGO_NET_RETRY": "0", "CARGO_HTTP_TIMEOUT": "30",
        "CARGO_HTTP_LOW_SPEED_LIMIT": "10", "CARGO_TERM_COLOR": "never",
        "CARGO_TARGET_DIR": str(OUT / "target"), "CARGO_BUILD_JOBS": "1",
        "CARGO_INCREMENTAL": "0", "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})
    git_base = [str(git), "--no-replace-objects", "-C", str(BASE)]
    got = metadata_phase("baseline_head", git_base + ["rev-parse", "HEAD"], env, SOURCE)
    need(got.decode("ascii").strip() == BASE_COMMIT, "BASELINE_HEAD")
    got = metadata_phase("baseline_clean", git_base + ["status", "--porcelain=v1", "-z",
        "--untracked-files=all"], env, SOURCE)
    check_status(got, False)
    overlay()
    phase("toolchain", [str(rustup), "toolchain", "install", TOOLCHAIN,
        "--profile", "minimal", "--component", "clippy", "--component", "rustfmt",
        "--component", "rust-src",
        "--no-self-update"], env, SOURCE, 300, (120, 150), 2 << 30, 512 * MiB, 2 * MiB)
    tc = OUT / "rustup_home" / "toolchains" / TOOLCHAIN
    cargo, rustc = tc / "bin" / "cargo", tc / "bin" / "rustc"
    manifest, mi = read(tc / "lib/rustlib/multirust-channel-manifest.toml", 2 * MiB)
    write_new(ART / "RUSTUP_CHANNEL_MANIFEST.toml", manifest, 2 * MiB)
    REPORT["toolchain_manifest"] = mi
    for key, path in (("cargo", cargo), ("rustc", rustc), ("rustdoc", tc / "bin/rustdoc")):
        _, REPORT[key + "_executable_before"] = read(path, 128 * MiB, keep=False)
    env.update({"PATH": str(tc / "bin") + ":/usr/bin:/bin", "RUSTC": str(rustc),
                "RUSTDOC": str(tc / "bin/rustdoc"), "RUSTUP_AUTO_INSTALL": "0"})
    version = metadata_phase("rustc_version", [str(rustc), "-vV"], env, SOURCE).decode("ascii")
    need("\nrelease: 1.96.0\n" in "\n" + version
         and "\nhost: x86_64-unknown-linux-gnu\n" in "\n" + version
         and "\ncommit-hash: ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96\n"
             in "\n" + version, "EXACT_RUSTC")
    cargo_version = metadata_phase("cargo_version", [str(cargo), "-V"], env, SOURCE).decode("ascii")
    need(cargo_version.startswith("cargo 1.96.0 "), "EXACT_CARGO")
    REPORT["exact_rustc_version"] = version
    REPORT["exact_cargo_version"] = cargo_version
    phase("fetch", [str(cargo), "fetch", "--locked", "--target", "x86_64-unknown-linux-gnu"],
          env, BASE / "codex-rs", 600, (120, 150), 2 << 30, 512 * MiB, 2 * MiB)
    offline = dict(env, CARGO_NET_OFFLINE="true")
    phase("build", [str(cargo), "test", "--locked", "--offline", "--no-default-features",
          "-p", "codex-hepta-infer-core", "--lib", "--no-run", "--message-format=json",
          "--jobs", "1"], offline, BASE / "codex-rs", 600, (450, 480), 6 << 30,
          512 * MiB, 8 * MiB)
    verify_sources("after_build")
    check_status(metadata_phase("source_after_build", git_base + ["status", "--porcelain=v1",
        "-z", "--untracked-files=all"], env, SOURCE), True)
    executable, executable_identity = build_executable()
    control_env = dict(offline, PFT_F32_RAW_TEST_ROOT=str(ART / "cases"))
    REPORT["control_attempts"] = 1
    phase("controls", [str(executable), FILTER, "--test-threads=1", "--nocapture"],
          control_env, BASE / "codex-rs/hepta-infer-core", 40, (30, 35),
          512 * MiB, MiB, MiB)
    read(executable, 64 * MiB, executable_identity, keep=False)
    validate_controls()
    check_status(metadata_phase("source_after_controls", git_base + ["status", "--porcelain=v1",
        "-z", "--untracked-files=all"], env, SOURCE), True, final=True)

def main():
    global DEADLINE
    parser = argparse.ArgumentParser()
    parser.add_argument("--admission-sha", required=True)
    parser.add_argument("--freeze-sha", required=True)
    args = parser.parse_args()
    raw = None
    try:
        execute(args)
    except BaseException as error:
        REPORT["errors"].append(failure(error))
    finally:
        if OUT is not None and PUBLIC is not None:
            signal.alarm(60)
            DEADLINE = time.monotonic() + 60
            try:
                if OVERLAY_DONE:
                    REPORT["sources_after"] = verify_sources("final")
                    REPORT["source_unchanged"] = (
                        REPORT["sources_after"] == REPORT.get("sources_after_overlay"))
                if REPORT.get("prepared_sources_before") is not None:
                    after = []
                    for item in REPORT["prepared_sources_before"]:
                        _, seen = read(SOURCE / item["path"], 2 * MiB, item, keep=False)
                        after.append({"path": item["path"], **seen})
                    REPORT["prepared_sources_after_equal"] = after == REPORT["prepared_sources_before"]
                need(not OWN.children(), "FINAL_OWNED_CHILDREN")
                archive()
            except BaseException as error:
                REPORT["errors"].append({"stage": "finalize", **failure(error)})
            REPORT["completed"] = (
                REPORT["controls_passed"] and REPORT["source_unchanged"]
                and REPORT.get("prepared_sources_after_equal") is True
                and REPORT["original_workspace_preserved"] is True
                and REPORT["original_lock_preserved"] is True
                and REPORT["inventory_complete"] and not REPORT["terminal_unknown"]
                and not REPORT["errors"])
            REPORT["status"] = "completed_passed" if REPORT["completed"] else "failed_or_incomplete"
            REPORT["parent_cpu_seconds_through_receipt_encoding"] = time.process_time() - PARENT_CPU
            REPORT["parent_wall_seconds_through_receipt_encoding"] = time.monotonic() - START
            REPORT["parent_max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            REPORT["accounting_scope"] = (
                "Raw wait4 per phase is retained. Setup/fetch/build/controls are disjoint "
                "sequential phases; do not add inner crash-child null costs to parent wait4. "
                "RLIMIT_CPU is per process; wall+one CPU and original wait4 remain separate. "
                "Checkout/action upload CPU/RSS/network bytes are unknown, not zero. "
                "The receipt is encoded once before its own write/fsync/stdout. "
                "On successful file retention, stdout emits those exact frozen bytes; "
                "later I/O counters are outside this snapshot. A receipt-write failure "
                "leaves the partial original and emits a separately labelled failed snapshot.")
            try:
                raw = encode(REPORT)
                need(len(raw) <= REPORT_CAP, "FINAL_RECEIPT_CAP")
                write_new(PUBLIC / "RUN_RECEIPT.json", raw, REPORT_CAP)
            except BaseException as error:
                raw = None
                REPORT["completed"] = False
                REPORT["status"] = "failed_or_incomplete"
                REPORT["errors"].append({"stage": "receipt_write", **failure(error)})
        if raw is None:
            raw = encode(REPORT)
        if len(raw) > REPORT_CAP:
            raise ValueError("FINAL_RECEIPT_CAP")
        try:
            sys.stdout.write("PFT_F32_RAW_RUN_RECEIPT_BEGIN\n")
            sys.stdout.flush()
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
            sys.stdout.write("PFT_F32_RAW_RUN_RECEIPT_END\n")
            sys.stdout.flush()
        finally:
            signal.alarm(0)
    return 0 if REPORT["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
