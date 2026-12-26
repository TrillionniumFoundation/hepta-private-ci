"""Original owned lifecycle with an optional sampled free-space check; close chain unchanged."""
from hashlib import sha256
from pathlib import Path
import errno
import os
import selectors
import signal
import subprocess
import time

from byte_inputs import check_time, require, write_json, write_new

DISK_INTERVAL_NS = 10_000_000_000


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
    last_disk_sample = getattr(disk_measure, "last_completed_ns", None)
    carried_source = getattr(disk_measure, "last_completed_source", None)
    free_check = getattr(disk_measure, "check_free", None)
    free_attempts_before = getattr(disk_measure, "free_attempted", None)
    disk_peak_sampled = 0
    disk_sampling = {"interval_ns": DISK_INTERVAL_NS, "clock": "monotonic_ns",
        "interval_origin": "completion_of_same_meter_full_sample",
        "carried_completed_ns": last_disk_sample, "carried_source": carried_source,
        "attempted": 0, "returned": 0, "accepted": 0, "wall_ns": 0,
        "minimum_start_gap_ns": None, "last": None,
        "skipped_calls_are_not_disk_measurements": True}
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
        require(free_check is None or callable(free_check), "optional_free_space_check_callable")
        require((last_disk_sample is None and carried_source is None) or
                (type(last_disk_sample) is int and 0 <= last_disk_sample <= time.monotonic_ns() and
                 type(carried_source) is dict and carried_source.get("complete") is True and
                 carried_source.get("completed_ns") == last_disk_sample and
                 carried_source.get("root") == str(disk_root)), "completed_disk_clock_identity")
        for key in counts:
            if key != "stdout" or sink is None:
                logs[key] = (logroot / (name + "." + key + ".bin")).open("xb")
        if free_check is not None:
            free_check(deadline, "owner_before_spawn", force=True)
        with input_path.open("rb") as input_stream:
            child = subprocess.Popen(command, cwd=str(cwd), env=env, stdin=input_stream,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        for key, stream in (("stdout", child.stdout), ("stderr", child.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, key)
        while selector.get_map() or child.poll() is None:
            check_time(deadline)
            if free_check is not None:
                free_check(deadline, "owner_poll")
            now = time.monotonic()
            sample_start = time.monotonic_ns()
            if disk_root is not None and (last_disk_sample is None or
                    sample_start - last_disk_sample >= DISK_INTERVAL_NS):
                gap = None if last_disk_sample is None else sample_start - last_disk_sample
                if gap is not None:
                    prior_gap = disk_sampling["minimum_start_gap_ns"]
                    disk_sampling["minimum_start_gap_ns"] = gap if prior_gap is None else min(gap, prior_gap)
                sample = {"started_ns": sample_start, "finished_ns": None,
                    "deadline": deadline, "bytes": None, "first_error": None}
                disk_sampling["attempted"] += 1
                disk_sampling["last"] = sample
                try:
                    size = owned_bytes(disk_root) if disk_measure is None else disk_measure.sample(
                        disk_root, deadline=deadline, strict=False)
                    disk_sampling["returned"] += 1
                    sample["bytes"] = size
                    disk_peak_sampled = max(disk_peak_sampled, size)
                    require(size <= disk_limit, "owned_disk_sample_limit")
                    disk_sampling["accepted"] += 1
                except BaseException as exc:
                    sample["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
                    raise
                finally:
                    last_disk_sample = time.monotonic_ns()
                    sample["finished_ns"] = last_disk_sample
                    disk_sampling["wall_ns"] += last_disk_sample - sample_start
            now = time.monotonic()
            check_time(deadline)
            drain_once(min(0.1, max(0.0, deadline - now)), True)
        child.wait(timeout=max(0.001, deadline - time.monotonic()))
        waited = True
        require(child.returncode == 0, "child_exit_nonzero")
        require(all(eof.values()), "child_both_eof")
        require(group_absent(child.pid), "child_group_not_empty")
        if sink is not None:
            sink.finish()
        if free_check is not None:
            free_check(deadline, "owner_after_success", force=True)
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
            "owned_disk_peak_sampled_bytes": disk_peak_sampled if disk_sampling["returned"] else None,
            "disk_sampling": disk_sampling,
            "free_space_sampling": {"enabled": free_check is not None,
                "meter_attempts_before": free_attempts_before,
                "meter_attempts_after": getattr(disk_measure, "free_attempted", None)},
            "owner_successor": "hepta.native35.free-space-hook.v1",
            "owner_parent_sha256": "3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e",
            "latest_complete_disk_sample_source": getattr(disk_measure, "last_completed_source", None),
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
