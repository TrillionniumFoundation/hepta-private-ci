"""One fresh local/native saved-output worker; no remote dispatch or retry."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import threading
import time

MIB = 1024 * 1024
EXPECTED_LIMITS = dict(cpu=[900, 960], as_bytes=4 * 1024**3, wall_seconds=1200, parent_seconds=1215)


def error_record(error):
    return dict(type=type(error).__name__, message=str(error)[:2048])


def file_pin(path, cap, capture=False):
    first = os.lstat(path)
    if not stat.S_ISREG(first.st_mode) or first.st_size > cap:
        raise ValueError("bounded regular owner input")
    keys = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    snapshot = lambda value: tuple(getattr(value, name) for name in keys)
    descriptor, primary = os.open(path, os.O_RDONLY | os.O_NOFOLLOW), None
    digest, size, chunks = hashlib.sha256(), 0, []
    try:
        if snapshot(first) != snapshot(os.fstat(descriptor)):
            raise ValueError("owner input changed before open")
        while True:
            part = os.read(descriptor, min(65536, cap + 1 - size))
            if not part:
                break
            size += len(part)
            digest.update(part)
            if capture:
                chunks.append(part)
            if size > cap:
                raise ValueError("owner input cap")
        if (size != first.st_size or snapshot(first) != snapshot(os.fstat(descriptor))
                or snapshot(first) != snapshot(os.lstat(path))):
            raise ValueError("complete unchanged owner input")
        return dict(bytes=size, sha256=digest.hexdigest()), b"".join(chunks) if capture else None
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(descriptor)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("owner read close: " + str(error)[:512])


def write_json(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode() + b"\n"
    if len(raw) > 2 * MIB:
        raise ValueError("owner metadata cap")
    descriptor, parent, primary = None, None, None
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        offset = 0
        while offset < len(raw):
            number = os.write(descriptor, raw[offset:])
            if number <= 0:
                raise OSError("owner nonprogressing write")
            offset += number
        os.fsync(descriptor)
        parent = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        os.fsync(parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        for fd in (parent, descriptor):
            if fd is None:
                continue
            try:
                os.close(fd)
            except BaseException as error:
                if primary is None:
                    primary = error
                else:
                    primary.add_note("owner write close: " + str(error)[:512])
        if primary is not None:
            raise primary
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main(argv):
    if len(argv) != 4:
        raise ValueError("owner requires freeze path, bytes, SHA256")
    report = dict(schema="hepta.saved-output.owner.v1", status="STARTED", first_error=None,
                  secondary_errors=[], before={}, after={}, child_launch_attempts=0,
                  child_handle_returned=False, child_terminal_confirmed=False, cleanup_attempted=False,
                  subprocess_stdout_complete=False, subprocess_stderr_complete=False,
                  model_calls=0, provider_calls=0, old_science_replays=0)
    started, root, freeze, child, output, errors = time.monotonic_ns(), None, None, None, None, None
    checks, primary, retained = [], None, None
    try:
        if sys.platform != "linux" or len(threading.enumerate()) != 1:
            raise ValueError("Linux single-thread owner for parent-death preexec")
        expected = dict(bytes=int(argv[2]), sha256=argv[3])
        actual, raw = file_pin(argv[1], MIB, True)
        report["freeze_before"] = actual
        if actual != expected:
            raise ValueError("owner freeze pin")
        freeze = json.loads(raw)
        if (freeze.get("schema") != "hepta.saved-output.freeze.v1"
                or freeze.get("mode") != "SAVED_OUTPUT_EXTRACTION"
                or freeze.get("limits") != EXPECTED_LIMITS):
            raise ValueError("same fixed extraction mode and physical limits")
        resource.setrlimit(resource.RLIMIT_CPU, tuple(EXPECTED_LIMITS["cpu"]))
        resource.setrlimit(resource.RLIMIT_AS, (EXPECTED_LIMITS["as_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * MIB,) * 2)
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        source_root, intended = Path(freeze["source_root"]), Path(freeze["execution_root"])
        if (not source_root.is_absolute() or not intended.is_absolute()
                or Path(__file__).resolve() != source_root / "owner/RUN_ONCE.py"):
            raise ValueError("fixed absolute owner and execution location")
        space = os.statvfs(intended.parent)
        report["available_bytes_before"] = space.f_bavail * space.f_frsize
        if report["available_bytes_before"] < 256 * MIB:
            raise OSError("256 MiB free floor before new owner root")
        intended.mkdir(mode=0o700, exist_ok=False)
        root = intended
        report.update(execution_root=str(root), run_identity=freeze["run_identity"])
        python = freeze["interpreter"]
        if str(Path(python["invocation_path"]).resolve()) != python["path"]:
            raise ValueError("venv invocation resolves to pinned interpreter")
        checks.append(("interpreter", python["path"], python["pin"], 32 * MIB))
        for name, pin in freeze["sources"].items():
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError("relative declared source path")
            checks.append((name, source_root / name, pin, MIB))
        checks.append(("input_manifest", freeze["input"]["path"], freeze["input"]["pin"], MIB))
        checks.append(("binding_receipt", freeze["binding_receipt"]["path"], freeze["binding_receipt"]["pin"], 4 * MIB))
        for name, path, pin, cap in checks:
            observed, _ = file_pin(path, cap)
            report["before"][name] = observed
            if observed != pin:
                raise ValueError("owner before pin: " + name)
        command = [python["invocation_path"], "-I", "-B", str(source_root / "owner/SAVED_OUTPUT_WORKER.py"),
                   str(Path(argv[1]).absolute()), str(expected["bytes"]), expected["sha256"]]
        report["argv"] = command
        report["start_pin"] = write_json(root / "OWNER_START.json", dict(report))
        output = os.open(root / "WORKER.stdout.original", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        errors = os.open(root / "WORKER.stderr.original", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        parent_pid = os.getpid()
        libc = ctypes.CDLL(None, use_errno=True)

        def parent_death():
            if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
                os._exit(125)
            if os.getppid() != parent_pid:
                os._exit(126)

        environment = os.environ.copy()
        environment.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                           NUMEXPR_NUM_THREADS="1", SAVED_OUTPUT_EXPECTED_PARENT=str(parent_pid))
        report["child_launch_attempts"] = 1
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
            cwd=str(root), env=environment, start_new_session=True, close_fds=True, preexec_fn=parent_death)
        report.update(child_handle_returned=True, child_pid=child.pid)
        deadline = time.monotonic() + EXPECTED_LIMITS["parent_seconds"]
        while child.poll() is None:
            if time.monotonic() > deadline:
                raise TimeoutError("saved-output parent wall limit")
            if max(os.fstat(output).st_size, os.fstat(errors).st_size) > MIB:
                raise ValueError("worker stream acceptance cap")
            time.sleep(0.05)
        report.update(child_terminal_confirmed=True, child_exit=child.returncode)
        if child.returncode != 0:
            raise RuntimeError("saved-output worker returned nonzero")
    except BaseException as error:
        primary = error
        report["first_error"] = error_record(error)
    finally:
        if child is not None and child.poll() is None:
            report["cleanup_attempted"] = True
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except BaseException as error:
                report["secondary_errors"].append(dict(scope="kill_group", **error_record(error)))
            try:
                report["child_exit"] = child.wait(timeout=10)
                report["child_terminal_confirmed"] = True
            except BaseException as error:
                report["secondary_errors"].append(dict(scope="wait_child", **error_record(error)))
        for name, descriptor in (("stdout", output), ("stderr", errors)):
            if descriptor is None:
                continue
            try:
                os.fsync(descriptor)
                report[name + "_fsync_completed"] = True
            except BaseException as error:
                report["secondary_errors"].append(dict(scope=name + "_fsync", **error_record(error)))
            finally:
                try:
                    os.close(descriptor)
                except BaseException as error:
                    report["secondary_errors"].append(dict(scope=name + "_close", **error_record(error)))
        for name, path, pin, cap in checks:
            try:
                report["after"][name], _ = file_pin(path, cap)
                if report["after"][name] != pin:
                    raise ValueError("owner after pin: " + name)
            except BaseException as error:
                report["secondary_errors"].append(dict(scope=name, **error_record(error)))
        try:
            report["freeze_after"], _ = file_pin(argv[1], MIB)
            if report["freeze_after"] != dict(bytes=int(argv[2]), sha256=argv[3]):
                raise ValueError("owner freeze after identity")
        except BaseException as error:
            report["secondary_errors"].append(dict(scope="freeze_after", **error_record(error)))
        if root is not None:
            for name in ("stdout", "stderr"):
                path = root / ("WORKER." + name + ".original")
                try:
                    report[name + "_pin"], raw = file_pin(path, 64 * MIB, capture=name == "stdout")
                    report["subprocess_" + name + "_complete"] = report["child_terminal_confirmed"]
                    if report[name + "_pin"]["bytes"] > MIB:
                        raise ValueError("complete worker stream exceeds acceptance cap")
                    if name == "stdout" and raw:
                        report["worker_summary"] = json.loads(raw)
                except BaseException as error:
                    report["secondary_errors"].append(dict(scope=name + "_retain", **error_record(error)))
            try:
                report["result_pin"], _ = file_pin(root / "actual_v1/RESULT.json", 64 * MIB)
                summary = report.get("worker_summary", {})
                if (summary.get("status") != "PASS" or summary.get("result") != report["result_pin"]
                        or summary.get("work_entered") != 1 or summary.get("work_returned") != 1
                        or summary.get("first_error") is not None or summary.get("secondary_errors") != []
                        or summary.get("pending_signal") is not None):
                    raise ValueError("exact worker success and complete result pin")
            except BaseException as error:
                report["secondary_errors"].append(dict(scope="RESULT_acceptance", **error_record(error)))
        report["elapsed_ns"] = time.monotonic_ns() - started
        passed = (primary is None and not report["secondary_errors"] and report["child_launch_attempts"] == 1
                  and report["child_terminal_confirmed"] and report.get("child_exit") == 0
                  and report["subprocess_stdout_complete"] and report["subprocess_stderr_complete"])
        report["status"] = "PASS" if passed else "FAILED"
        if root is not None:
            try:
                retained = write_json(root / "OWNER_RESULT.json", report)
            except BaseException as error:
                report["status"] = "FAILED"
                report["secondary_errors"].append(dict(scope="OWNER_RESULT_retention", **error_record(error)))
    print(json.dumps(dict(status=report["status"], owner_result=retained, first_error=report["first_error"],
        secondary_errors=report["secondary_errors"], child_launch_attempts=report["child_launch_attempts"],
        child_terminal_confirmed=report["child_terminal_confirmed"], child_exit=report.get("child_exit")),
        sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False))
    return 0 if report["status"] == "PASS" and retained is not None else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
