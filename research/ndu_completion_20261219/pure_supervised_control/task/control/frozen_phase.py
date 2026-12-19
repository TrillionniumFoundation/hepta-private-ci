"""Single child phase with bounded logs and a fixed process-group deadline."""
from contextlib import ExitStack
import hashlib
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time


def group_exists(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False


def kill_group(pid):
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_phase(argv, *, environment, logs, deadline, cap=262144):
    """No retry. Final hashes count toward deadline; cleanup has one2s deadline."""
    paths = {name: Path(logs[name]) for name in ("stdout", "stderr")}
    started, process, cleanup_started, cleanup_until = time.monotonic(), None, None, None
    record = {"argv": list(argv), "started_monotonic": started, "log_cap_per_stream": cap,
              "timeout": False, "log_overflow": [], "unexpected_group_after_leader": False,
              "complete": False, "automatic_retries": 0, "cleanup_budget_seconds": 2}
    counts = dict(stdout=0, stderr=0)
    selector = selectors.DefaultSelector()
    try:
        with ExitStack() as stack:
            outputs = {name: stack.enter_context(path.open("xb")) for name, path in paths.items()}
            if time.monotonic() >= deadline:
                raise TimeoutError("phase deadline exhausted before launch")
            process = subprocess.Popen(argv, env=environment, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       start_new_session=True)
            record["pid"] = process.pid
            for name, pipe in (("stdout", process.stdout), ("stderr", process.stderr)):
                os.set_blocking(pipe.fileno(), False)
                selector.register(pipe, selectors.EVENT_READ, name)
            while True:
                now = time.monotonic()
                if now >= deadline:
                    record["timeout"] = True
                exited = process.poll() is not None
                if exited and group_exists(process.pid):
                    record["unexpected_group_after_leader"] = True
                must_kill = record["timeout"] or record["log_overflow"] or record["unexpected_group_after_leader"]
                if must_kill and cleanup_until is None:
                    cleanup_started = time.monotonic()
                    cleanup_until = cleanup_started+2
                    kill_group(process.pid)
                wait_until = deadline if cleanup_until is None else cleanup_until
                wait_seconds = max(0.0, min(0.02, wait_until-time.monotonic()))
                for key, _ in selector.select(timeout=wait_seconds):
                    name, pipe = key.data, key.fileobj
                    block = os.read(pipe.fileno(), 65536)
                    if not block:
                        selector.unregister(pipe)
                        pipe.close()
                        continue
                    keep = min(len(block), cap-counts[name])
                    if keep:
                        outputs[name].write(block[:keep])
                        counts[name] += keep
                    if keep != len(block) and name not in record["log_overflow"]:
                        record["log_overflow"].append(name)
                if process.poll() is not None and not selector.get_map() and not group_exists(process.pid):
                    break
                if cleanup_until is not None and time.monotonic() >= cleanup_until:
                    break
    except Exception as error:
        record["failure"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    finally:
        if process is not None:
            if process.poll() is None or group_exists(process.pid):
                if cleanup_until is None:
                    cleanup_started = time.monotonic()
                    cleanup_until = cleanup_started+2
                kill_group(process.pid)
                while (process.poll() is None or group_exists(process.pid)) and time.monotonic() < cleanup_until:
                    time.sleep(max(0.0, min(0.01, cleanup_until-time.monotonic())))
            record["exit_code"] = process.poll()
            record["group_absent"] = not group_exists(process.pid)
            for pipe in (process.stdout, process.stderr):
                if pipe is not None and not pipe.closed:
                    pipe.close()
        selector.close()
        cleanup_observed = time.monotonic()
        record["cleanup_elapsed_seconds"] = 0.0 if cleanup_started is None else cleanup_observed-cleanup_started
        record["cleanup_deadline_exceeded"] = cleanup_until is not None and cleanup_observed > cleanup_until
        record["logs"] = {}
        for name, path in paths.items():
            if path.is_file():
                raw = path.read_bytes()
                record["logs"][name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        record["elapsed_seconds"] = time.monotonic()-started
        record["finished_monotonic"] = time.monotonic()
        record["timeout"] = record["timeout"] or record["finished_monotonic"] > deadline
        record["complete"] = (record.get("exit_code") == 0 and record.get("group_absent") is True
                              and not record["timeout"] and not record["log_overflow"]
                              and not record["unexpected_group_after_leader"] and not record["cleanup_deadline_exceeded"]
                              and "failure" not in record)
    return record
