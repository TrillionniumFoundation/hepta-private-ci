"""One original ordinary CLI invocation; an uncertain return is never retried."""
import os
import resource
import signal
import subprocess
import time
from experiments.stateful_tool_loop_v2.common import canonical, sha
from experiments.stateful_tool_loop_v2.public_process import save_raw, write
from .startup_io import original, strict


def call(folder, binary, request):
    original(binary, 512*1024*1024)
    folder.mkdir(mode=0o700)
    raw = (canonical(request)+"\n").encode("ascii")
    digest = save_raw(folder / "REQUEST.json", raw)
    output = folder / "RETURN.json"
    argv = [binary["path"], str(folder / "REQUEST.json"), digest, str(output)]
    write(folder / "LAUNCH.json", dict(argv=argv, binary=binary, request_sha256=digest,
        maximum_wrapper_seconds=180, production_deadlines_changed=False, retry_authorized=False))
    wall, before = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    record = dict(pid=None, returncode=None, timed_out=False, status="UNKNOWN", kill_requested=False)
    process = None
    with (folder / "STDOUT.bin").open("xb") as stdout, (folder / "STDERR.bin").open("xb") as stderr:
        try:
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
            record["pid"] = process.pid
            try:
                record["returncode"] = process.wait(timeout=180)
            except subprocess.TimeoutExpired:
                record.update(timed_out=True, kill_requested=True, descendant_quiescence="UNKNOWN")
                os.killpg(process.pid, signal.SIGKILL)
                record["returncode"] = process.wait()
        except OSError as error:
            record.update(error_type=type(error).__name__, error=str(error))
        finally:
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    value = None
    try:
        if output.is_file() and not output.is_symlink() and output.stat().st_size <= 32*1024*1024:
            returned = output.read_bytes()
            record["original_return_sha256"] = sha(returned)
            value = strict(returned)
            if type(value) is dict and value.get("request_sha256") == digest and record["returncode"] == 0 and not record["timed_out"]:
                record["status"] = "COMPLETED"
    except (OSError, ValueError, TypeError) as error:
        record["return_read_error"] = dict(error_type=type(error).__name__, error=str(error))
    record.update(wall_seconds=time.perf_counter()-wall,
        complete_reaped_child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        stdout_sha256=sha((folder / "STDOUT.bin").read_bytes()), stderr_sha256=sha((folder / "STDERR.bin").read_bytes()),
        request_sha256=digest, no_automatic_retry=True)
    write(folder / "PROCESS.json", record)
    if record["status"] != "COMPLETED":
        raise RuntimeError("original ordinary native command failed or is UNKNOWN; retained originals require reconciliation")
    return value, record


def complete_state(receipt, expected_pin, generation):
    captured = receipt["original"]
    if (captured["namespace_pin"] != expected_pin or captured["completion"] != {"Ok": None}
            or captured["namespace_postcheck"] != {"Ok": None} or captured["memory_close"] != {"Ok": None}):
        raise ValueError("native command or postcheck did not complete in the original namespace")
    result = captured["original_result"]
    raw = result["complete_payload_utf8"].encode("ascii")
    value = strict(raw)
    if (len(raw) != result["complete_payload_bytes"] or sha(raw) != result["complete_payload_sha256"]
            or raw != (canonical(value)+"\n").encode("ascii") or result["generation"] != generation):
        raise ValueError("complete cold native return bytes, pins or generation differ")
    return raw, value, result["complete_manifest_sha256"]
