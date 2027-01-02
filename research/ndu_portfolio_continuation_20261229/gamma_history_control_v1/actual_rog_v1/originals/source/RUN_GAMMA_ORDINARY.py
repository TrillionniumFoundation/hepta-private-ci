"""Run the original six Gamma methods; preserve every declared scientific output."""
import time
START = time.monotonic()
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import stat
import zipfile

EXPIRED = False
def deadline(*args):
    global EXPIRED
    EXPIRED = True
    raise TimeoutError("ORDINARY_TEST_OUTER_780_SECONDS")

def check():
    if EXPIRED or time.monotonic() - START > 780:
        raise TimeoutError("ORDINARY_TEST_FINAL_DEADLINE")

def raw(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")

def read(path, limit):
    fd, primary, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or not 0 <= info.st_size <= limit:
            raise ValueError("READ_FILE_TYPE_OR_CAP")
        while len(data) <= limit:
            block = os.read(fd, min(65536, limit + 1 - len(data)))
            if not block:
                break
            data.extend(block)
        if len(data) > limit or len(data) != info.st_size:
            raise ValueError("READ_CAP_OR_SIZE_CHANGED")
    except BaseException as error:
        primary = (error, error.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
    if primary:
        raise primary[0].with_traceback(primary[1])
    return bytes(data)

def identity(path, limit=2 << 20):
    data = read(path, limit)
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}

def put(path, data):
    if len(data) > 2 << 20:
        raise ValueError("RETAINED_FILE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    first = None
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("SHORT_WRITE")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error:
        first = (error, error.__traceback__)
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if first is None:
                first = (error, error.__traceback__)
    if first is not None:
        raise first[0].with_traceback(first[1])

def snapshot(root, pins):
    observed = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("SOURCE_SYMLINK")
        if path.is_file():
            observed.append(path.relative_to(root).as_posix())
    if sorted(observed) != sorted(row["path"] for row in pins):
        raise ValueError("EXACT_SOURCE_SET")
    result = []
    for pin in pins:
        p = root / pin["path"]
        if p.is_symlink() or p.resolve() != p:
            raise ValueError("SOURCE_CANONICAL")
        row = identity(p)
        if (row["bytes"], row["sha256"]) != (pin["bytes"], pin["sha256"]):
            raise ValueError("SOURCE_PIN")
        result.append({"path": pin["path"], "bytes": row["bytes"],
                       "sha256": row["sha256"]})
    return result

def close_object(obj, failure, phase):
    if obj is not None:
        try:
            obj.close()
        except BaseException as error:
            failure.remember(phase, error)

def complete_archive(source, actual, host, FirstError):
    entries = []
    for root, prefix in ((source, "source"), (actual, "actual")):
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise ValueError("ARCHIVE_SYMLINK")
            if path.is_file():
                row = identity(path, 32 << 20 if prefix == "actual" and
                               path.is_relative_to(actual / "science") else 2 << 20)
                row["path"] = prefix + "/" + path.relative_to(root).as_posix()
                entries.append(row)
    if len(entries) > 135 or sum(row["bytes"] for row in entries) > 160 << 20:
        raise ValueError("ARCHIVE_INCLUSIVE_CAP")
    manifest = raw({"originals": entries, "all_sources_retained": True,
                    "new_application_calls_by_archive": 0})
    if sum(row["bytes"] for row in entries) + len(manifest) > 160 << 20:
        raise ValueError("ARCHIVE_FINAL_EXPANDED_CAP")
    put(host / "ARCHIVE_MANIFEST.json", manifest)
    archive = host / "ORDINARY_TEST_ORIGINALS.zip"
    z, failure = None, FirstError()
    try:
        z = zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED)
        for row in entries:
            prefix, rel = row["path"].split("/", 1)
            data = read((source if prefix == "source" else actual) / rel,
                        32 << 20 if prefix == "actual" and rel.startswith("science/") else 2 << 20)
            if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("ARCHIVE_SOURCE_CHANGED")
            z.writestr(row["path"], data)
        z.writestr("ARCHIVE_MANIFEST.json", manifest)
    except BaseException as error:
        failure.remember("archive_write", error)
    finally:
        close_object(z, failure, "archive_writer_close")
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    zip_bytes = read(archive, 160 << 20)
    expected = {row["path"]: row for row in entries}
    expected["ARCHIVE_MANIFEST.json"] = {
        "bytes": len(manifest), "sha256": hashlib.sha256(manifest).hexdigest()}
    z = None
    try:
        z = zipfile.ZipFile(archive, "r")
        infos = z.infolist()
        if len(infos) != len(expected) or {x.filename for x in infos} != set(expected):
            raise ValueError("ARCHIVE_EXACT_MEMBERS")
        for info in infos:
            target = expected[info.filename]
            if info.file_size != target["bytes"]:
                raise ValueError("ARCHIVE_DECLARED_SIZE")
            stream, data = None, bytearray()
            try:
                stream = z.open(info)
                while len(data) <= target["bytes"]:
                    block = stream.read(min(65536, target["bytes"] + 1 - len(data)))
                    if not block:
                        break
                    data.extend(block)
                if (len(data) != target["bytes"]
                        or hashlib.sha256(data).hexdigest() != target["sha256"]):
                    raise ValueError("ARCHIVE_ORIGINAL_IDENTITY")
            except BaseException as error:
                failure.remember("archive_member_read", error)
            finally:
                close_object(stream, failure, "archive_member_close")
            if failure.primary is not None:
                raise failure.primary.with_traceback(failure.tb)
    except BaseException as error:
        failure.remember("archive_verify", error)
    finally:
        close_object(z, failure, "archive_reader_close")
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return {"archive_path": str(archive), "archive_bytes": len(zip_bytes),
            "archive_sha256": hashlib.sha256(zip_bytes).hexdigest(),
            "members": len(expected), "original_bytes": sum(r["bytes"] for r in entries),
            "all_members_crc_and_sha256_verified": True,
            "full_zip_retained_on_original_host": True,
            "external_transfer_requires_same_version_and_complete_sha256": True}

def resource_text(path):
    fd, first, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("RESOURCE_FILE_TYPE")
        while len(data) <= 65536:
            block = os.read(fd, min(4096, 65537 - len(data)))
            if not block:
                break
            data.extend(block)
        if len(data) > 65536:
            raise ValueError("RESOURCE_FILE_CAP")
    except BaseException as error:
        first = (error, error.__traceback__)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                if first is None:
                    first = (error, error.__traceback__)
    if first is not None:
        raise first[0].with_traceback(first[1])
    return bytes(data).decode("ascii").strip()

def own_cgroup():
    rows = [x.split(":", 2)[2] for x in resource_text("/proc/self/cgroup").splitlines()
            if x.startswith("0::")]
    if len(rows) != 1 or ".." in Path(rows[0]).parts:
        raise ValueError("OWN_CGROUP")
    root = Path("/sys/fs/cgroup") / rows[0].lstrip("/")
    result = {name: resource_text(root / name)
              for name in ("cpu.max", "memory.max", "memory.current", "memory.events")}
    quota, period = result["cpu.max"].split()
    if quota == "max" or int(quota) != int(period) or result["memory.max"] != "2147483648":
        raise ValueError("AUTHORITATIVE_CGROUP_LIMITS")
    if sorted(os.sched_getaffinity(0)) != [0]:
        raise ValueError("CPU0")
    return {"path": rows[0], "files": result}

def main():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 780 - (time.monotonic() - START)))
    run_path = Path(sys.argv[1])
    run_bytes = read(run_path, 262144)
    if hashlib.sha256(run_bytes).hexdigest() != sys.argv[2]:
        raise ValueError("RUN_PIN")
    run = json.loads(run_bytes)
    source = Path(run["source_root"])
    actual = Path(run["actual_root"])
    host = Path(run["host_root"])
    if actual.exists() or host.exists():
        raise ValueError("SINGLE_USE_ROOT")
    if actual.parent.resolve() != actual.parent or host.parent.resolve() != host.parent:
        raise ValueError("OWNED_PARENT")
    if os.statvfs(source).f_bavail * os.statvfs(source).f_frsize < 1 << 30:
        raise ValueError("FREE_1_GIB")
    current_python = identity(Path(sys.executable).resolve(), 16 << 20)
    if current_python != run["python_identity"] or sys.version != run["python_version"]:
        raise ValueError("PYTHON_CHANGED")
    if identity(source / "RUN_GAMMA_ORDINARY.py")["sha256"] != run["launcher_sha256"]:
        raise ValueError("LAUNCHER_PIN")
    before = snapshot(source, run["source_files"])
    env_spec = importlib.util.spec_from_file_location("gamma_environment", source / "runtime_environment.py")
    env = importlib.util.module_from_spec(env_spec)
    env_spec.loader.exec_module(env)
    environment_before = env.verify(run["environment"])
    actual.mkdir(mode=0o700)
    host.mkdir(mode=0o700)
    science = actual / "science"
    science.mkdir(mode=0o700)
    if str(science) != run["science_root"]:
        raise ValueError("SCIENCE_OUTPUT_ROOT")
    os.sched_setaffinity(0, {run["cpu"]})
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    if resource.getrlimit(resource.RLIMIT_CPU) != (resource.RLIM_INFINITY, resource.RLIM_INFINITY):
        raise ValueError("UNEXPECTED_CPU_TIME_LIMIT")
    resource.setrlimit(resource.RLIMIT_FSIZE, (160 << 20, 160 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cgroup_before = own_cgroup()
    spec = importlib.util.spec_from_file_location("retained_supervisor",
                                                  source / "completion_supervisor.py")
    sup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sup)
    monitor_spec = importlib.util.spec_from_file_location("gamma_output_monitor", source / "gamma_retention_monitor.py")
    monitors = importlib.util.module_from_spec(monitor_spec)
    monitor_spec.loader.exec_module(monitors)
    monitor = monitors.OutputMonitor(science, actual, run["science_output_limits"])
    failure = sup.FirstError()
    result, seen = None, []
    try:
        put(actual / "RUN_ORIGINAL.json", run_bytes)
        put(actual / "SOURCE_BEFORE.json", raw(before))
        put(actual / "ENVIRONMENT_BEFORE.json", raw({
            "python": current_python, "version": sys.version,
            "affinity": sorted(os.sched_getaffinity(0)),
            "AS": resource.getrlimit(resource.RLIMIT_AS),
            "CPU": resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE": resource.getrlimit(resource.RLIMIT_FSIZE),
            "aggregate_cgroup_enforcement_claimed": True,
            "aggregate_cgroup_memory_bytes": 2147483648, "own_cgroup": cgroup_before,
            "dependency_files": environment_before,
            "separate_CPU_time_timer": False,
            "science_output_sampled_stop_not_quota": True}))
        cfg = {"schema": "hepta.completion-supervisor-command.v1",
               "argv": run["argv"], "deadline_seconds": 720,
               "stdout": str(actual / "unittest.stdout.log"),
               "stderr": str(actual / "unittest.stderr.log")}
        put(actual / "SUPERVISOR_COMMAND.json", raw(cfg))
        check()
        result = sup.supervise(cfg, monitor)
        put(actual / "SUPERVISION.json", raw(result))
        put(actual / "OUTPUT_CENSUS.json", raw(monitor.record()))
        if not result["complete_tree_quiescent"]:
            raise ValueError("TREE_NOT_QUIESCENT")
        after = snapshot(source, run["source_files"])
        put(actual / "SOURCE_AFTER.json", raw(after))
        put(actual / "ENVIRONMENT_AFTER.json", raw(env.verify(run["environment"])))
        if after != before:
            raise ValueError("SOURCE_CHANGED")
        out = read(actual / "unittest.stdout.log", 512 << 10)
        err = read(actual / "unittest.stderr.log", 512 << 10)
        lines = err.decode("utf-8").splitlines()
        seen = [line.split(" ", 1)[0] for line in lines
                if line.startswith("test_") and line.endswith(" ... ok")]
        if (not result["passed"] or seen != sorted(run["test_methods"])
                or not any(line.startswith("Ran 6 tests in ") for line in lines)
                or not lines or lines[-1] != "OK"):
            raise ValueError("ORIGINAL_UNITTEST_RESULT")
        check()
    except BaseException as error:
        failure.remember("ordinary_unittest", error)
    try:
        put(actual / "TERMINAL.json", raw({
            "ordinary_tests_passed": failure.primary is None, "archive_pending": True,
            "supervision": result, "failure": failure.record(),
            "observed_passed_test_methods": seen,
            "expected_test_methods": run["test_methods"],
            "source_planned_call_counts": run["source_planned_call_counts"],
            "call_trace_instrumentation_added": False,
            "automatic_retries": 0,
            "test_process_created": True if result and result.get("scientific_leader_pid") else None,
            "host_physical_cost": None, "aggregate_memory_bound": None}))
    except BaseException as error:
        failure.remember("terminal_retention", error)
    archive = None
    if result and result.get("complete_tree_quiescent"):
        try:
            archive = complete_archive(source, actual, host, sup.FirstError)
            check()
        except BaseException as error:
            failure.remember("archive", error)
    else:
        failure.remember("no_archive_without_ECHILD", RuntimeError("NO_ECHILD"))
    carrier = {"schema": "hepta.ordinary-unittest.complete-carrier.v1",
        "request_id": run["request_id"], "passed": failure.primary is None,
        "authoritative_outer_exit_zero_required": True,
        "archive": archive, "supervision": result, "failure": failure.record(),
        "elapsed_seconds": time.monotonic() - START}
    try:
        sys.stdout.write(raw(carrier).decode("ascii"))
        sys.stdout.flush()
        check()
    except BaseException as error:
        failure.remember("carrier_flush_or_final_deadline", error)
    if failure.primary is not None:
        raise failure.primary.with_traceback(failure.tb)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
