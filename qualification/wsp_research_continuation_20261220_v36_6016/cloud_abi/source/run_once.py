"""Exactly one local child for five NEW explicit chunk-ABI route cases."""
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

PREP = Path(__file__).resolve().parent
EXECUTION = Path("/tmp/wsp601614-private-chunk-stage-abi-functional-20261220-v1")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def save(name, value):
    with (EXECUTION / name).open("xb") as stream:
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(EXECUTION, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def read_regular(path, maximum):
    assert not path.is_symlink()
    before = path.stat()
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum
    with path.open("rb") as stream:
        data = stream.read(maximum + 1)
    after = path.stat()
    assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert len(data) == before.st_size
    return data


def pins(ready):
    expected_python = {row['name'] for row in ready['files'] if row['name'].endswith('.py')}
    actual_python = {path.relative_to(PREP).as_posix() for path in PREP.rglob('*.py')}
    assert actual_python == expected_python
    for row in ready["files"]:
        relative = Path(row["name"])
        assert not relative.is_absolute() and ".." not in relative.parts
        data = read_regular(PREP / relative, 1 << 20)
        assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]

    # Three existing immutable source closures are read only; never run old cases.
    groups = ready["external_source_roots"]
    assert len(groups) == 3
    for group in groups:
        root = Path(group["root"])
        assert root.is_absolute() and root.resolve() == root
        assert {p.name for p in root.glob("*.py")} == {r["name"] for r in group["files"]}
        for row in group["files"]:
            assert Path(row["name"]).name == row["name"]
            data = read_regular(root / row["name"], 1 << 20)
            assert len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]


def child_limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    current_nice = os.nice(0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))


def main():
    os.umask(0o077)
    # The exact execution namespace is an at-most-once local claim. An existing
    # directory, unknown child or failure is not permission to run it again.
    EXECUTION.mkdir(mode=0o700, exist_ok=False)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    save("PARENT_STARTED.json", {"schema": "hepta-chunk-stage-abi-functional-parent-v1",
        "pid": os.getpid(), "monotonic_ns": time.monotonic_ns(),
        "source_preparation": str(PREP), "execute_attempts": 1})
    receipt = {"child_launch_attempts": 0, "child_pid": None, "child_returncode": None,
               "timeout": False, "launch_error": None, "parent_error": None,
               "child_exit_observed": False, "source_pins_before": False,
               "source_pins_after": False, "child_wall_limit_seconds": 15,
               "child_cpu_soft_hard_seconds": [5, 6], "child_as_bytes": 268435456,
               "old_15_7_6_11_12_8_route7_cases_repeated": 0, "scientific_code_executions": 0}
    child = None
    try:
        ready_raw = read_regular(PREP / "READY.json", 65536)
        ready = json.loads(ready_raw)
        pins(ready)
        receipt["source_pins_before"] = True
        protocol = json.loads(read_regular(PREP / "PROTOCOL_FROZEN.json", 65536))
        assert protocol["execution_directory"] == str(EXECUTION)
        assert protocol["limits"] == {"child_cpu_soft": 5, "child_cpu_hard": 6,
            "child_wall_seconds": 15, "child_address_space_bytes": 268435456,
            "child_core_bytes": 0, "child_file_bytes": 8388608}
        python = protocol["python"]
        assert sys.executable == python["path"]
        target = Path(python["path"]).resolve()
        raw = read_regular(target, 32 << 20)
        assert len(raw) == python["bytes"] and hashlib.sha256(raw).hexdigest() == python["sha256"]
        assert str(target) == python["resolved_path"]
        argv = [python["path"], "-I", "-S", "-B", "-u", str(PREP / "child_once.py")]
        assert argv == protocol["child_argv"]
        save("PARENT_SOURCE_PINS_VERIFIED.json", {"ready_sha256": hashlib.sha256(ready_raw).hexdigest(),
                                                 "files": ready["files"], "external_source_roots": ready["external_source_roots"],
                                                 "python": python})
        for name in ("cases", "retained_fixtures", "temporary"):
            (EXECUTION / name).mkdir(mode=0o700)
        env = dict(os.environ)
        for key in list(env):
            if key.startswith(("PYTHON", "DYLD_")) or key in {"LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"}:
                del env[key]
        env["TMPDIR"] = str(EXECUTION / "temporary")
        save("CHILD_LAUNCH_INTENT.json", {"argv": argv, "cwd": str(EXECUTION),
             "limits": protocol["limits"], "original_HOME_unchanged": True,
             "live_sdk_network_account_registry_forbidden": True})
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (EXECUTION / "stdout.txt").open("xb") as stdout, (EXECUTION / "stderr.txt").open("xb") as stderr:
            receipt["child_launch_attempts"] = 1
            launched = time.monotonic()
            try:
                child = subprocess.Popen(argv, cwd=EXECUTION, env=env, stdout=stdout,
                    stderr=stderr, stdin=subprocess.DEVNULL, start_new_session=True, preexec_fn=child_limits)
                receipt["child_pid"] = child.pid
                save("CHILD_STARTED.json", {"pid": child.pid, "monotonic_ns": time.monotonic_ns()})
                try:
                    child.wait(timeout=max(0.0, 15.0 - (time.monotonic() - launched)))
                except subprocess.TimeoutExpired:
                    receipt["timeout"] = True
                    try:
                        os.killpg(child.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        child.wait(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(child.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        child.wait(timeout=1)
                receipt["child_returncode"] = child.returncode
                receipt["child_exit_observed"] = child.returncode is not None
            except BaseException as exc:
                receipt["launch_error"] = type(exc).__name__
                if child is not None and child.poll() is None:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait(timeout=1)
                    except (ProcessLookupError, subprocess.TimeoutExpired):
                        pass
                    receipt["child_returncode"] = child.returncode
                    receipt["child_exit_observed"] = child.returncode is not None
            receipt["child_launch_to_observed_exit_wall_seconds"] = time.monotonic() - launched
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["child_cpu_seconds"] = ((usage_after.ru_utime + usage_after.ru_stime)
                                        - (usage_before.ru_utime + usage_before.ru_stime))
        pins(ready)
        receipt["source_pins_after"] = True
    except BaseException as exc:
        receipt["parent_error"] = type(exc).__name__
    finally:
        receipt["parent_cpu_seconds"] = time.process_time() - start_cpu
        receipt["parent_wall_seconds"] = time.monotonic() - start_wall
        receipt["artifacts"] = []
        for path in sorted(EXECUTION.rglob("*")):
            if path.is_file():
                raw = path.read_bytes()
                receipt["artifacts"].append({"name": path.relative_to(EXECUTION).as_posix(),
                    "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        save("EXECUTION_RECEIPT.json", receipt)
        print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if (receipt["child_returncode"] == 0 and not receipt["timeout"]
                 and receipt["parent_error"] is None and receipt["launch_error"] is None
                 and receipt["source_pins_before"] and receipt["source_pins_after"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
