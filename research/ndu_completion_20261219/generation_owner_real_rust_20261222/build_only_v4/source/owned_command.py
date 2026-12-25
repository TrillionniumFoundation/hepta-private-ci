"""One owned child, bounded retained streams, no automatic replay."""
from hashlib import sha256
from pathlib import Path
import errno
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new


def group_absent(pid):
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return True
    return False


def owned_bytes(root):
    total = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        require(not any((Path(directory) / name).is_symlink() for name in dirs), "owned_directory_symlink")
        for name in files:
            path = Path(directory) / name
            try:
                st = path.lstat()
            except FileNotFoundError:
                continue
            require(not path.is_symlink(), "owned_file_symlink")
            total += st.st_size
    return total


def run(command, cwd, env, logroot, name, deadline, stdout_limit,
        stdin=b"", sink=None, disk_root=None, disk_limit=3 * 1024 ** 3,
        stderr_limit=8 * 1024 ** 2, disk_measure=None):
    check_time(deadline)
    logroot = Path(logroot)
    write_json(logroot / (name + ".argv.json"), {"argv": command, "cwd": str(cwd),
        "stdin_bytes": len(stdin), "stdin_sha256": sha256(stdin).hexdigest(),
        "environment_values_not_published": True})
    input_path = logroot / (name + ".stdin.bin")
    write_new(input_path, stdin)
    counts = {"stdout": 0, "stderr": 0}
    kept = dict(counts)
    hashes = {k: sha256() for k in counts}
    eof = {k: False for k in counts}
    limits = {"stdout": stdout_limit, "stderr": stderr_limit}
    logs, outputs = {}, {}
    first = cleanup = None
    child = None
    started = time.monotonic_ns()
    selector = selectors.DefaultSelector()
    last_disk_sample = 0.0
    disk_peak_sampled = 0
    waited = echild = absent = False

    def consume(key, chunk, deliver):
        nonlocal first
        counts[key] += len(chunk)
        hashes[key].update(chunk)
        remaining = limits[key] - kept[key]
        if key == "stdout" and sink is not None:
            if deliver and counts[key] <= limits[key]:
                sink.feed(chunk)
            kept[key] = 0
        else:
            prefix = chunk[:max(0, remaining)]
            logs[key].write(prefix)
            kept[key] += len(prefix)
        require(counts[key] <= limits[key], key + "_byte_limit")

    def drain_once(timeout, deliver):
        for item, _ in selector.select(timeout):
            chunk = os.read(item.fd, 65536)
            key = item.data
            if chunk:
                consume(key, chunk, deliver)
            else:
                eof[key] = True
                selector.unregister(item.fileobj)
                item.fileobj.close()

    try:
        for key in counts:
            if key != "stdout" or sink is None:
                logs[key] = (logroot / (name + "." + key + ".bin")).open("xb")
        with input_path.open("rb") as input_stream:
            child = subprocess.Popen(command, cwd=str(cwd), env=env, stdin=input_stream,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        for key, stream in (("stdout", child.stdout), ("stderr", child.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, key)
        while selector.get_map() or child.poll() is None:
            check_time(deadline)
            now = time.monotonic()
            if disk_root is not None and now - last_disk_sample >= 1:
                size = owned_bytes(disk_root) if disk_measure is None else disk_measure(disk_root)
                disk_peak_sampled = max(disk_peak_sampled, size)
                require(size <= disk_limit, "owned_disk_sample_limit")
                last_disk_sample = now
            drain_once(min(0.1, max(0.0, deadline - now)), True)
        child.wait(timeout=max(0.001, deadline - time.monotonic()))
        waited = True
        require(child.returncode == 0, "child_exit_nonzero")
        require(all(eof.values()), "child_both_eof")
        require(group_absent(child.pid), "child_group_not_empty")
        if sink is not None:
            sink.finish()
        check_time(deadline)
    except BaseException as exc:
        first = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if child is not None:
            try:
                if not group_absent(child.pid):
                    os.killpg(child.pid, signal.SIGKILL)
                close_deadline = time.monotonic() + 5
                while selector.get_map() and time.monotonic() < close_deadline:
                    try:
                        drain_once(min(0.1, max(0.0, close_deadline - time.monotonic())), False)
                    except BaseException as exc:
                        if cleanup is None:
                            cleanup = {"type": type(exc).__name__, "message": str(exc)}
                if not waited:
                    child.wait(timeout=max(0.001, close_deadline - time.monotonic()))
                    waited = True
                try:
                    os.waitpid(child.pid, os.WNOHANG)
                except ChildProcessError:
                    echild = True
                absent = group_absent(child.pid)
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        for item in list(selector.get_map().values()):
            try:
                item.fileobj.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        try:
            selector.close()
        except BaseException as exc:
            cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        if sink is not None:
            try:
                sink.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        for key, stream in logs.items():
            try:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
            except BaseException as exc:
                cleanup = cleanup or {"type": type(exc).__name__, "message": str(exc)}
        report = {"schema": "ndu.owner.cargo-build-command.v3", "argv": command,
            "returncode": None if child is None else child.returncode,
            "started": child is not None, "wait_returned": waited, "waitpid_ECHILD": echild,
            "process_group_absent": absent, "eof": eof, "observed_bytes": counts,
            "observed_sha256": {k: v.hexdigest() for k, v in hashes.items()},
            "retained_log_bytes": kept, "stdout_is_materialized_blob_stream": sink is not None,
            "first_error": first, "cleanup_error": cleanup,
            "elapsed_ns_before_receipt": time.monotonic_ns() - started,
            "owned_disk_peak_sampled_bytes": disk_peak_sampled,
            "disk_measurement": None if disk_measure is None else disk_measure.report(),
            "original_owner_sha256": "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391",
            "passed": child is not None and child.returncode == 0 and all(eof.values())
                      and waited and echild and absent and first is None and cleanup is None}
        try:
            write_json(logroot / (name + ".receipt.json"), report)
        except BaseException as exc:
            import json
            raise RuntimeError(json.dumps({"first_error": first, "command_report": report,
                "receipt_write_error": {"type": type(exc).__name__, "message": str(exc)}})) from exc
    require(report["passed"], "owned_command_failed:" + name)
    check_time(deadline)
    if sink is None:
        outputs["stdout"] = (logroot / (name + ".stdout.bin")).read_bytes()
    outputs["receipt"] = report
    return outputs
