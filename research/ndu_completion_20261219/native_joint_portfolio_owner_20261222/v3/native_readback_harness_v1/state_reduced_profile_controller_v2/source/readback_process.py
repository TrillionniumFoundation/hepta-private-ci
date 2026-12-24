"""Bounded fixed-input capture derived from pinned v6, including its final deadline gate."""
import os
import selectors
import signal
import subprocess
import time
from bounded_process import final_command_check, identity, write_json

def input_command(logdir, name, argv, cwd, overrides, seconds, guard, input_path):
    guard.scan()
    outpath, errpath = logdir/(name+".stdout"), logdir/(name+".stderr")
    before = guard.snapshot()
    write_json(logdir/(name+".RESERVATION.json"), dict(argv=argv, cwd=str(cwd),
        environment_overrides=overrides, command_wall_seconds=seconds, usage_before=before,
        stdin=identity(input_path), per_stream_byte_limit=131072))
    env = dict(os.environ)
    env.update(overrides)
    started, reason, terminated = time.monotonic(), None, None
    process, launch_error = None, None
    counts = {key: dict(seen=0, stored=0, eof=False) for key in ("stdout", "stderr")}
    handles = {"stdout": outpath.open("xb"), "stderr": errpath.open("xb")}
    selector = selectors.DefaultSelector()
    try:
        with input_path.open("rb", buffering=0) as null_input:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=null_input,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        for key, stream in (("stdout", process.stdout), ("stderr", process.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, key)
        while selector.get_map():
            now = time.monotonic()
            if reason is None:
                try:
                    guard.check()
                    if now-started >= seconds:
                        raise RuntimeError("COMMAND_WALL_LIMIT")
                    if now-guard.last_scan >= 0.5:
                        guard.scan()
                except Exception as error:
                    reason = str(error)
            if reason is not None and terminated is None:
                terminated = time.monotonic()
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            if terminated is not None:
                if time.monotonic()-terminated >= 2:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if time.monotonic()-terminated >= 5:
                    break
            for item, _ in selector.select(timeout=0.1):
                block = os.read(item.fileobj.fileno(), 65536)
                if not block:
                    counts[item.data]["eof"] = True
                    selector.unregister(item.fileobj)
                    item.fileobj.close()
                    continue
                row = counts[item.data]
                row["seen"] += len(block)
                available = max(0, 131072-row["stored"])
                prefix = block[:available]
                handles[item.data].write(prefix)
                row["stored"] += len(prefix)
                if len(prefix) != len(block) and reason is None:
                    reason = "NATIVE_OUTPUT_STREAM_CAP"
        if process.poll() is None:
            try:
                process.wait(timeout=max(0.01, min(2, seconds-(time.monotonic()-started))))
            except subprocess.TimeoutExpired:
                reason = reason or "PROCESS_NOT_EXITED_AFTER_EOF"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        process.wait(timeout=2)
    except Exception as error:
        launch_error = dict(type=type(error).__name__, message=str(error))
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=2)
    finally:
        for item in list(selector.get_map().values()):
            item.fileobj.close()
        selector.close()
        for handle in handles.values():
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
    for key, path in (("stdout", outpath), ("stderr", errpath)):
        counts[key].update(identity(path))
        counts[key]["truncated"] = counts[key]["seen"] != counts[key]["stored"]
    code = None if process is None else process.returncode
    complete = all(row["eof"] and not row["truncated"] for row in counts.values())
    final = final_command_check(started, seconds, guard)
    reason = reason or final["stop_reason"]
    result = dict(name=name, argv=argv, cwd=str(cwd), environment_overrides=overrides,
        returncode=code, child_created=process is not None, launch_error=launch_error, stop_reason=reason, streams=counts,
        complete_double_eof=complete, elapsed_seconds=final["elapsed_seconds"],
        final_postcondition=final,
        timed_out=final["timed_out"] or reason in (
            "COMMAND_WALL_LIMIT", "PROGRAM_WALL_LIMIT", "PROCESS_NOT_EXITED_AFTER_EOF"),
        succeeded=code == 0 and launch_error is None and reason is None and complete and final["passed"],
        usage_before=before, usage_after=guard.snapshot())
    write_json(logdir/(name+".RESULT.json"), result)
    return result
