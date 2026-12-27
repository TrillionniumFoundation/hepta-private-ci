"""One five-case chunk-ABI qualification; no scientific/live SDK work."""
import os
import sys
os.write(2, b"CHUNK_STAGE_ABI_CHILD_ENTER\n")
import signal
signal.setitimer(signal.ITIMER_REAL, 15.0)
import hashlib
import json
from pathlib import Path
import resource
import stat
import time

PREP = Path(__file__).resolve().parent
EXECUTION = Path("/tmp/wsp601614-private-chunk-stage-abi-functional-20261220-v1")
START_CPU, START_WALL = time.process_time(), time.monotonic()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save(name, value):
    path = EXECUTION / name
    with path.open("xb") as stream:
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(EXECUTION)


def event(value):
    with (EXECUTION / "CASE_ACTIVITY.jsonl").open("ab") as stream:
        stream.write(canonical(value | {"monotonic_ns": time.monotonic_ns()}) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(EXECUTION)


def inside(path, root):
    absolute = os.path.realpath(os.path.abspath(os.fspath(path)))
    return absolute == str(root) or absolute.startswith(str(root) + os.sep)


def verify_pins(ready):
    for row in ready["files"]:
        data = (PREP / row["name"]).read_bytes()
        assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
    assert len(ready["external_source_roots"]) == 3
    for group in ready["external_source_roots"]:
        root = Path(group["root"])
        assert root.is_absolute() and root.resolve() == root
        assert {p.name for p in root.glob("*.py")} == {r["name"] for r in group["files"]}
        for row in group["files"]:
            assert Path(row["name"]).name == row["name"]
            data = (root / row["name"]).read_bytes()
            assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]


def main():
    profile = {
        "pid": os.getpid(), "python": sys.version, "executable": sys.executable,
        "cpu_limits": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "as_limits": list(resource.getrlimit(resource.RLIMIT_AS)),
        "core_limits": list(resource.getrlimit(resource.RLIMIT_CORE)),
        "fsize_limits": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
        "no_sdk_or_test_module_imported_yet": True,
    }
    save("CHILD_PROFILE.json", profile)
    assert profile["cpu_limits"] == [5, 6]
    assert profile["as_limits"] == [268435456, 268435456]
    assert profile["core_limits"] == [0, 0]
    assert profile["fsize_limits"] == [8388608, 8388608]
    assert len(profile["affinity"]) == 1 and profile["nice"] >= 15
    protocol = json.loads((PREP / "PROTOCOL_FROZEN.json").read_text())
    assert protocol["execution_directory"] == str(EXECUTION)
    ready = json.loads((PREP / "READY.json").read_text())
    verify_pins(ready)
    save("CHILD_SOURCE_PINS_VERIFIED.json", {"files": ready["files"],
        "external_source_roots": ready["external_source_roots"], "all_match": True})

    # The native dispatcher walks real directory descriptors from '/'. Keep
    # that exact path verifier. The fixture guard must resolve a relative open
    # against its actual dir_fd, never silently against the process cwd.
    # No HOME, pwd, account, SDK or native validation function is substituted.
    import contextvars
    from urllib.parse import urlsplit, unquote
    runtime_roots = tuple(Path(p).resolve() for p in (sys.base_prefix, sys.prefix,
        getattr(sys, "_stdlib_dir", str(Path(sys.executable).resolve().parent))) if p)
    external_roots = tuple(Path(g["root"]) for g in ready["external_source_roots"])
    read_roots = (PREP, EXECUTION, *external_roots, *runtime_roots)
    directory_ancestors = frozenset(str(parent) for root in read_roots for parent in root.parents)
    original_open, original_readlink = os.open, os.readlink
    open_context = contextvars.ContextVar("registered_route_fixture_open", default=None)

    def descriptor_path(fd):
        if type(fd) is not int or fd < 0:
            raise RuntimeError("FUNCTIONAL_DIRECTORY_DESCRIPTOR_INVALID")
        target = original_readlink("/proc/self/fd/" + str(fd))
        if not target.startswith("/") or target.endswith(" (deleted)"):
            raise RuntimeError("FUNCTIONAL_DIRECTORY_DESCRIPTOR_UNAVAILABLE")
        return target

    def effective_path(path, dir_fd=None):
        raw = os.fsdecode(os.fspath(path))
        if not os.path.isabs(raw) and dir_fd is not None:
            raw = os.path.join(descriptor_path(dir_fd), raw)
        return os.path.realpath(os.path.abspath(raw))

    def check_open(path, mode, flags):
        flags = flags if isinstance(flags, int) else 0
        writes = bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        writes = writes or (isinstance(mode, str) and any(c in mode for c in "wax+"))
        own_stat = path in {"/proc/self/stat", "/proc/" + str(os.getpid()) + "/stat"}
        if writes:
            allowed = inside(path, EXECUTION)
        else:
            allowed = own_stat or any(inside(path, root) for root in read_roots)
            # Only an O_DIRECTORY readonly handle to a required ancestor is
            # permitted. This does not allow listing ancestors or opening an
            # arbitrary file beneath them. Native ownership checks still run.
            allowed = allowed or (bool(flags & os.O_DIRECTORY) and path in directory_ancestors)
        if not allowed:
            raise RuntimeError("FUNCTIONAL_NONFIXTURE_FILE_ACCESS_REFUSED")

    def guarded_os_open(path, flags, mode=0o777, *, dir_fd=None):
        resolved = effective_path(path, dir_fd)
        check_open(resolved, None, flags)
        token = open_context.set((os.fsdecode(os.fspath(path)), resolved))
        try:
            # Preserve path, flags, mode and descriptor exactly. The audit hook
            # sees no dir_fd argument, so it uses this synchronous call context.
            return original_open(path, flags, mode, dir_fd=dir_fd)
        finally:
            open_context.reset(token)

    def sqlite_path(value):
        raw = os.fsdecode(os.fspath(value))
        if raw == ":memory:":
            return None
        if raw.startswith("file:"):
            parsed = urlsplit(raw)
            if parsed.scheme != "file" or parsed.netloc or parsed.fragment:
                raise RuntimeError("FUNCTIONAL_SQLITE_URI_REFUSED")
            raw = unquote(parsed.path, errors="strict")
            if not os.path.isabs(raw):
                raise RuntimeError("FUNCTIONAL_SQLITE_URI_REFUSED")
        return effective_path(raw)

    def guard(name, args):
        if (name.startswith("socket.") or name in {"subprocess.Popen", "os.system", "os.exec",
                "os.posix_spawn", "os.posix_spawnp", "pty.spawn"}):
            raise RuntimeError("FUNCTIONAL_NETWORK_OR_PROCESS_REFUSED")
        if name == "import" and isinstance(args[0], str):
            head = args[0].split(".")[0]
            if head in {"google", "google_colab", "google_colab_cli", "requests", "urllib3", "hepta_compute"}:
                raise RuntimeError("FUNCTIONAL_LIVE_SDK_IMPORT_REFUSED")
        if name == "sqlite3.connect":
            path = sqlite_path(args[0])
            if path is not None and not inside(path, EXECUTION):
                raise RuntimeError("FUNCTIONAL_NONFIXTURE_SQLITE_REFUSED")
        if name == "open" and not isinstance(args[0], int):
            path, mode, flags = args[:3]
            context = open_context.get()
            if context is not None and os.fsdecode(os.fspath(path)) == context[0]:
                resolved = context[1]
            else:
                resolved = effective_path(path)
            check_open(resolved, mode, flags)
        if name in {"os.listdir", "os.scandir"} and args:
            path = (descriptor_path(args[0]) if isinstance(args[0], int)
                    else args[0] if args[0] is not None else os.getcwd())
            if not any(inside(path, root) for root in read_roots):
                raise RuntimeError("FUNCTIONAL_NONFIXTURE_DIRECTORY_ACCESS_REFUSED")
    os.open = guarded_os_open
    sys.addaudithook(guard)
    os.write(2, b"CHUNK_STAGE_ABI_GUARDS_INSTALLED\n")
    import unittest
    import zipfile
    import tempfile
    tempfile.tempdir = str(EXECUTION / "temporary")
    sys.path.insert(0, str(PREP / "source"))
    sys.path.insert(0, str(PREP))
    import test_chunk_stage_abi as tested
    assert tuple(tested.CASES) == tuple(protocol["cases"])
    tested.CASE_ROOT = str(EXECUTION / "cases")
    os.write(2, b"CHUNK_STAGE_ABI_TEST_SOURCE_IMPORTED\n")

    def retain_fixture(case):
        source = Path(case.temporary.name)
        target = EXECUTION / "retained_fixtures" / (case._testMethodName + ".zip")
        inventory, total = [], 0
        with target.open("xb") as stream:
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                for path in sorted(source.rglob("*")):
                    info = path.lstat()
                    assert not stat.S_ISLNK(info.st_mode)
                    if stat.S_ISDIR(info.st_mode):
                        continue
                    assert stat.S_ISREG(info.st_mode) and info.st_size <= 2 << 20
                    data = path.read_bytes()
                    total += len(data)
                    assert total <= 4 << 20 and len(inventory) < 128
                    name = path.relative_to(source).as_posix()
                    inventory.append({"name": name, "bytes": len(data),
                                      "sha256": hashlib.sha256(data).hexdigest()})
                    archive.writestr(name, data)
                archive.writestr("SYNTHETIC_FIXTURE_MANIFEST.json", canonical({
                    "synthetic_fixture_only": True, "case": case._testMethodName,
                    "files": inventory, "total_bytes": total}))
            stream.flush()
            os.fsync(stream.fileno())
        sync_directory(target.parent)
        event({"case": case._testMethodName, "transition": "FIXTURE_RETAINED",
               "bytes": target.stat().st_size, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
               "file_count": len(inventory)})

    class RetainedCase(tested.ChunkStageABIPaths):
        # Five new methods and setUp bytes are not reimplemented. unittest
        # calls doCleanups even after a failing setUp, so retain its available
        # fixture prefix before the original registered temporary cleanup runs.
        def doCleanups(self):
            if hasattr(self, "temporary") and Path(self.temporary.name).exists():
                retain_fixture(self)
            return super().doCleanups()

    class DurableResult(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.statuses = {}
        def startTest(self, case):
            event({"case": case._testMethodName, "transition": "STARTED"})
            super().startTest(case)
        def addSuccess(self, case):
            self.statuses[case._testMethodName] = "passed"
            super().addSuccess(case)
        def addError(self, case, err):
            self.statuses[case._testMethodName] = "error"
            super().addError(case, err)
        def addFailure(self, case, err):
            self.statuses[case._testMethodName] = "failed"
            super().addFailure(case, err)
        def stopTest(self, case):
            event({"case": case._testMethodName, "transition": "TERMINAL",
                   "status": self.statuses.get(case._testMethodName, "unknown")})
            super().stopTest(case)

    suite = unittest.TestSuite(RetainedCase(name) for name in tested.CASES)
    result = unittest.TextTestRunner(verbosity=2, failfast=True, resultclass=DurableResult).run(suite)
    # Pins again after all target methods; this is still read-only source I/O.
    verify_pins(ready)
    output = {
        "schema": "hepta-chunk-stage-abi-new-functional-result-v1",
        "synthetic_fixture_only": True, "expected_cases": len(tested.CASES),
        "cases_started": result.testsRun, "case_statuses": result.statuses,
        "successful": result.wasSuccessful() and result.testsRun == len(tested.CASES),
        "failure_count": len(result.failures), "error_count": len(result.errors),
        "old_15_7_6_11_12_8_route7_tests_executed": 0, "real_sdk_initialized": False,
        "real_network_or_account_calls": 0, "scientific_code_executions": 0,
        "cpu_seconds_inside_child_body": time.process_time() - START_CPU,
        "wall_seconds_inside_child_body": time.monotonic() - START_WALL,
        "max_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "all_frozen_source_pins_unchanged_after": True,
    }
    save("RESULT.json", output)
    print(json.dumps(output, sort_keys=True), flush=True)
    signal.setitimer(signal.ITIMER_REAL, 0.0)
    return 0 if output["successful"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
