"""Fresh cooperative single-science-process owner; no /proc child enumeration."""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import select
import signal
import subprocess
import sys
import time
import traceback
import zipfile


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def child_snapshot():
    """None means live children may remain. Only ECHILD establishes emptiness."""
    try:
        result = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        return ("LIVE_OR_NOT_WAITABLE", None) if result is None else ("WAITABLE", result.si_pid)
    except ChildProcessError as error:
        if error.errno != errno.ECHILD:
            raise
        return "ECHILD", None


def inventory(directory):
    files = sorted(x for x in Path(directory).rglob("*") if x.is_file())
    if (len(files) > 330 or any(x.is_symlink() or x.stat().st_size > 128 << 20 for x in files)
            or sum(x.stat().st_size for x in files) > 512 << 20):
        raise ValueError("bounded owned output closure")
    return files


def supervise(argv, directory, wall_seconds, child_cpu=(120, 125), cleanup_seconds=3):
    """Caller supplies a reviewed no-spawn science program, never a general sandbox."""
    started = time.monotonic()
    if child_snapshot()[0] != "ECHILD":
        raise RuntimeError("fresh owner already has children")
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")
    actual = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(actual), 0, 0, 0) != 0 or actual.value != 1:
        raise RuntimeError("subreaper acknowledgement missing")
    hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard != resource.RLIM_INFINITY and hard < child_cpu[1]:
        raise ValueError("inherited CPU hard limit cannot establish child contract")
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    logs = [None, None]; process = None; pidfd = None
    reaped = False; empty = False; timed_out = False; live_seen = False
    waited = 0.; rows = []; errors = []; child_exit = None; child_signal = None
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")

    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, child_cpu)
        resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE, (128 << 20, 128 << 20))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

    def collect(pid, leader=False):
        nonlocal waited, reaped, child_exit, child_signal
        observed, status, usage = os.wait4(pid, 0)
        if observed != pid:
            raise RuntimeError("wait4 identity mismatch")
        cpu = usage.ru_utime + usage.ru_stime; waited += cpu
        rows.append(dict(pid=pid, leader=leader, status=status, cpu_seconds=cpu))
        if leader:
            reaped = True
            child_exit = os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
            child_signal = os.WTERMSIG(status) if os.WIFSIGNALED(status) else None
            process.returncode = child_exit if child_signal is None else -child_signal

    try:
        logs = [(directory / name).open("xb") for name in ("STDOUT.log", "STDERR.log")]
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=logs[0], stderr=logs[1],
            env=env, start_new_session=True, close_fds=True, preexec_fn=limits)
        pidfd = os.pidfd_open(process.pid, 0)
        while not select.select([pidfd], [], [], .02)[0]:
            if time.monotonic() - started >= wall_seconds:
                timed_out = True
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                break
        if select.select([pidfd], [], [], cleanup_seconds)[0]:
            collect(process.pid, True)
        else:
            raise TimeoutError("owned leader death not acknowledged")
        until = time.monotonic() + cleanup_seconds
        while True:
            state, pid = child_snapshot()
            if state == "ECHILD":
                empty = True; break
            if state == "WAITABLE":
                collect(pid); continue
            live_seen = True
            if time.monotonic() >= until:
                break
            time.sleep(.01)
    except BaseException:
        errors.append(traceback.format_exc())
        if process is not None and not reaped and pidfd is not None:
            try:
                signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                if select.select([pidfd], [], [], cleanup_seconds)[0]:
                    collect(process.pid, True)
            except BaseException:
                errors.append(traceback.format_exc())
        try:
            empty = child_snapshot()[0] == "ECHILD"
        except BaseException:
            errors.append(traceback.format_exc())
    finally:
        for stream in logs:
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno()); stream.close()
                except BaseException:
                    errors.append(traceback.format_exc())
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException:
                errors.append(traceback.format_exc())
    complete = reaped and empty
    result = dict(schema="hepta-single-science-owner-process-v1", child_reaped=reaped,
        all_children_absent_echild=empty, live_child_observed=live_seen,
        unexpected_descendants=len(rows) > 1 or live_seen, waited=rows,
        waited_cpu_prefix_seconds=waited, scientific_cpu_seconds=waited if complete else None,
        scientific_cost_complete=complete, child_exit_code=child_exit, child_signal=child_signal,
        timed_out=timed_out, cleanup_certain=complete and not errors, errors=errors,
        wall_seconds=time.monotonic() - started)
    write(directory / "PROCESS_RESULT.json", result)
    return result


def main():
    started = time.monotonic()
    request_path, request_sha = sys.argv[1:]
    raw = Path(request_path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != request_sha:
        raise ValueError("request bytes changed")
    request = json.loads(raw)
    if set(request) != {"schema", "source_root", "protocol_sha256", "inputs", "output"} or request["schema"] != "hepta-single-python-owned-request-v1":
        raise ValueError("request schema")
    source = Path(request["source_root"])
    raw_protocol = (source / "PROTOCOL.json").read_bytes()
    if hashlib.sha256(raw_protocol).hexdigest() != request["protocol_sha256"]:
        raise ValueError("protocol bytes changed")
    p = json.loads(raw_protocol)
    if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY":
        raise ValueError("unfrozen protocol")
    limits = p["limits"]
    bounds = dict(child_wall_seconds=140, cleanup_wall_seconds=3, whole_cpu_seconds=120, whole_wall_seconds=150)
    if set(limits) != set(bounds) or any(type(limits[k]) not in (int, float) or not 0 < limits[k] <= maximum for k, maximum in bounds.items()):
        raise ValueError("bounded fixed process limits")
    for name, pin in p["source_files"].items():
        body = (source / name).read_bytes()
        if len(body) != pin["bytes"] or hashlib.sha256(body).hexdigest() != pin["sha256"]:
            raise ValueError("source closure changed: " + name)
    root = Path(request["output"])
    argv = [sys.executable, "-B", str(source / "run.py"), str(source / "PROTOCOL.json"),
            request["protocol_sha256"], request["inputs"], str(root / "science")]
    process = supervise(argv, root, limits["child_wall_seconds"], cleanup_seconds=limits["cleanup_wall_seconds"])
    result = dict(schema="hepta-single-python-owned-final-v1", request_sha256=request_sha,
        protocol_sha256=request["protocol_sha256"], process=process, archive=None,
        terminal="FAILED", scientific_complete=False, readback_error=None)
    if process["cleanup_certain"]:
        try:
            files = inventory(root / "science")
            manifest = {str(x.relative_to(root / "science")): dict(bytes=x.stat().st_size,
                sha256=hashlib.sha256(x.read_bytes()).hexdigest()) for x in files}
            archive = root / "RESULTS.zip"
            with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as z:
                for x in files: z.write(x, str(x.relative_to(root / "science")))
                z.writestr("ARTIFACT_MEMBERS.json", json.dumps(manifest, sort_keys=True))
            with zipfile.ZipFile(archive) as z:
                if set(z.namelist()) != set(manifest) | {"ARTIFACT_MEMBERS.json"} or z.testzip() is not None:
                    raise ValueError("archive membership or CRC")
                for name, pin in manifest.items():
                    data = z.read(name)
                    if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
                        raise ValueError("archive member bytes")
            data = archive.read_bytes()
            if len(data) > 512 << 20: raise ValueError("archive limit")
            result["archive"] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), members=len(manifest) + 1)
            scientific = json.loads((root / "science" / "RESULT.json").read_bytes())
            result["scientific_complete"] = scientific["status"] == "COMPLETE"
        except BaseException:
            result["readback_error"] = traceback.format_exc()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result["owner_cpu_cumulative_seconds"] = usage.ru_utime + usage.ru_stime
    result["whole_cpu_seconds"] = result["owner_cpu_cumulative_seconds"] + process["scientific_cpu_seconds"] if process["scientific_cost_complete"] else None
    result["whole_wall_seconds"] = time.monotonic() - started
    result["unmeasured_tail"] = "final receipt write and interpreter exit; external exit is additionally required"
    if (process["cleanup_certain"] and not process["unexpected_descendants"] and process["child_exit_code"] == 0
            and result["scientific_complete"] and result["readback_error"] is None
            and result["whole_cpu_seconds"] <= limits["whole_cpu_seconds"] and result["whole_wall_seconds"] <= limits["whole_wall_seconds"]):
        result["terminal"] = "SUCCEEDED"
    if not process["cleanup_certain"]: result["terminal"] = "UNKNOWN_CLEANUP"
    write(root / "OWNED_FINAL.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["terminal"] == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
