"""One controlled qualification process with exact-PID cost and full frozen inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import sys
import time
import traceback

BUILD_SHA256 = "4b6f194fd29ada4060d541a3ef0ea4c130023c4d8bd3860bafbe8baea2516532"
BINARY_SHA256 = "3f82fbef263f2fb681187da65fadb229546226976b11e1c75a32831b3ce4e961"
SOURCE_MANIFEST_SHA256 = "b46fcaf39b5441689e92e7101587af50b09db1186799637a46a0319f0efc3fef"
QUALIFICATION_SECONDS = 900
CLEANUP_SECONDS = 45


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=1048576):
    path = Path(path)
    assert path.is_absolute()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_size <= limit
        raw = bytearray()
        while len(raw) <= limit:
            part = os.read(fd, min(65536, limit+1-len(raw)))
            if not part:
                break
            raw.extend(part)
        after, named = os.fstat(fd), path.stat(follow_symlinks=False)
        stamp = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        assert stamp(before) == stamp(after) == stamp(named) and len(raw) == before.st_size
        return bytes(raw)
    finally:
        os.close(fd)


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"))+"\n").encode()
    assert len(raw) <= 1048576
    pending = path.with_name("."+path.name+".pending")
    with pending.open("xb") as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(pending, path, follow_symlinks=False)
    fd = os.open(path.parent, os.O_RDONLY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
        pending.unlink()
        os.fsync(fd)
    finally:
        os.close(fd)


def frozen_inputs(repository, manifest, build_path):
    project = {}
    for item in manifest["sources"]:
        name = item["path"]
        path = Path(name)
        assert not path.is_absolute() and ".." not in path.parts and name not in project
        raw = read(repository/path)
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"], name
        project[name] = sha(raw)
    build_raw = read(build_path)
    assert sha(build_raw) == BUILD_SHA256
    build = json.loads(build_raw)
    source_raw = read(Path(build["source_manifest_path"]))
    assert sha(source_raw) == SOURCE_MANIFEST_SHA256
    source = json.loads(source_raw)
    leaf, actual = Path(source["leaf"]), {}
    assert len(build["source_after"]) == 228 and build["source_before"] == build["source_after"]
    for name, expected in build["source_after"].items():
        path = Path(name)
        assert not path.is_absolute() and ".." not in path.parts
        raw = read(leaf/path)
        assert sha(raw) == expected, name
        actual[name] = sha(raw)
    for name, field in (("Cargo.toml", "workspace_sha256"), ("Cargo.lock", "lock_sha256")):
        assert sha(read(leaf/"codex-rs"/name)) == build[field]
    binary = read(Path(build["binary"]["path"]), 16777216)
    assert sha(binary) == BINARY_SHA256 == build["binary"]["sha256"]
    assert len(binary) == build["binary"]["bytes"] == 2271312
    return dict(project=project, compiled_sources=actual,
        build_sha256=BUILD_SHA256, source_manifest_sha256=SOURCE_MANIFEST_SHA256,
        binary_sha256=BINARY_SHA256, workspace_sha256=build["workspace_sha256"],
        lock_sha256=build["lock_sha256"])


def failure(error, phase):
    return dict(phase=phase, error_type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:16384])


def execute(command, repository, out):
    began = time.monotonic_ns()
    process = None
    status = usage = None
    lost, signaled, killed = False, False, False
    errors, streams = [], {}
    deadline = began+QUALIFICATION_SECONDS*1000000000
    cleanup_deadline = None
    def reap():
        nonlocal status, usage, lost
        if process is None or status is not None or lost:
            return
        try:
            pid, observed, observed_usage = os.wait4(process.pid, os.WNOHANG)
            if pid:
                assert pid == process.pid
                status, usage = observed, observed_usage
                process.returncode = os.waitstatus_to_exitcode(status)
        except BaseException:
            lost = True
            raise
    def signal_child(signum):
        if process is not None and status is None and not lost:
            os.killpg(process.pid, signum)
    try:
        for name in ("stdout", "stderr"):
            streams[name] = (out/name).open("xb")
        process = subprocess.Popen(command, cwd=repository, stdin=subprocess.DEVNULL,
            stdout=streams["stdout"], stderr=streams["stderr"], start_new_session=True,
            env={**os.environ, "PYTHONPATH":str(repository), "PYTHONDONTWRITEBYTECODE":"1"})
        while status is None and not lost:
            reap()
            if status is not None:
                break
            now = time.monotonic_ns()
            exceeded = any(os.fstat(stream.fileno()).st_size > 1048576 for stream in streams.values())
            if not signaled and (now >= deadline or exceeded):
                errors.append(dict(phase="qualification_deadline" if now >= deadline else "qualification_log_budget"))
                signaled = True
                cleanup_deadline = now+CLEANUP_SECONDS*1000000000
                signal_child(signal.SIGTERM)
            if cleanup_deadline is not None and now >= cleanup_deadline:
                killed = True
                signal_child(signal.SIGKILL)
                break
            select.select((), (), (), 0.02)
    except BaseException as error:
        errors.append(failure(error, "qualification_execution"))
    finally:
        if process is not None and status is None and not lost:
            if not signaled and not killed:
                try:
                    signaled = True
                    cleanup_deadline = time.monotonic_ns()+CLEANUP_SECONDS*1000000000
                    signal_child(signal.SIGTERM)
                except BaseException as error:
                    errors.append(failure(error, "qualification_cleanup_term"))
            if not killed:
                cleanup_deadline = cleanup_deadline or time.monotonic_ns()
                while status is None and not lost and time.monotonic_ns() < cleanup_deadline:
                    try:
                        reap()
                        if status is None:
                            select.select((), (), (), 0.02)
                    except BaseException as error:
                        errors.append(failure(error, "qualification_cleanup_wait4"))
                        break
                if status is None and not lost:
                    try:
                        killed = True
                        signal_child(signal.SIGKILL)
                    except BaseException as error:
                        errors.append(failure(error, "qualification_cleanup_kill"))
            final_deadline = time.monotonic_ns()+2_000_000_000
            while status is None and not lost and time.monotonic_ns() < final_deadline:
                try:
                    reap()
                    if status is None:
                        select.select((), (), (), 0.02)
                except BaseException as error:
                    errors.append(failure(error, "qualification_final_wait4"))
                    break
        for name, stream in streams.items():
            for phase, operation in (("flush", stream.flush),
                    ("fsync", lambda stream=stream: os.fsync(stream.fileno())), ("close", stream.close)):
                try:
                    operation()
                except BaseException as error:
                    errors.append(failure(error, name+"_"+phase))
        if process is not None and status is None:
            UNREAPED.append(process)
            errors.append(dict(phase="qualification_exit_unconfirmed",
                nested_governed_use_completion=None))
    return dict(pid=None if process is None else process.pid, wait_status=status,
        exit_code=None if status is None else os.waitstatus_to_exitcode(status),
        exact_pid_rusage=None if usage is None else dict(pid=process.pid,
            user_seconds=str(usage.ru_utime), system_seconds=str(usage.ru_stime),
            maxrss=usage.ru_maxrss, scope="OS wait4 qualification PID; do not sum nested Rust child costs"),
        wall_ns=time.monotonic_ns()-began, errors=errors, terminated=signaled, killed=killed,
        confirmed_qualification_exit=status is not None,
        nested_quiescence_from_signal_alone=False)


UNREAPED = []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--sources", required=True)
    parser.add_argument("--sources-sha256", required=True)
    parser.add_argument("--compiled-build", required=True)
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[3]
    out, build_path = Path(args.out), Path(args.compiled_build)
    assert out.is_absolute() and build_path.is_absolute()
    manifest_raw = read(Path(args.sources))
    assert sha(manifest_raw) == args.sources_sha256
    manifest = json.loads(manifest_raw)
    assert manifest["schema"] == "hepta.memory-router.model-control-source.v1"
    before = frozen_inputs(repository, manifest, build_path)
    out.mkdir()
    command = [sys.executable, "-m", "research.cell_federation.memory_router_adapter.verify_model_control",
        "--out", str(out/"cases"), "--sources", args.sources,
        "--sources-sha256", args.sources_sha256, "--compiled-build", str(build_path)]
    write(out/"START.json", dict(command=command, python=sys.version,
        source_manifest_sha256=args.sources_sha256, source_commit=manifest["source_commit"],
        source_before=before, qualification_processes=1, registered_rust_children=66,
        registered_public_method_requests=297, registered_actual_predictions=50,
        registered_host_pair_evaluations=42, hia_native_cell_scalar_calls=0,
        deadline_seconds=QUALIFICATION_SECONDS, graceful_cleanup_seconds=CLEANUP_SECONDS))
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    process_cost = execute(command, repository, out)
    errors, after, result, result_raw = [], None, None, None
    try:
        after = frozen_inputs(repository, manifest, build_path)
    except BaseException as error:
        errors.append(failure(error, "source_after"))
    try:
        result_raw = read(out/"cases/RESULT.json")
        result = json.loads(result_raw)
        assert result["schema"] == "hepta.memory-router.actual-controls.result.v1"
        assert result["source_manifest_sha256"] == args.sources_sha256
    except BaseException as error:
        errors.append(failure(error, "result_readback"))
    passed = (not errors and not process_cost["errors"] and process_cost["exit_code"] == 0
        and result is not None and result["status"] == "passed" and before == after
        and len(result["cases"]) == 16 and not result["not_attempted"]
        and all(row["passed"] for row in result["cases"]))
    receipt = dict(schema="hepta.memory-router.actual-controls.process.v1",
        status="passed" if passed else "failed", qualification=process_cost, errors=errors,
        source_before=before, source_after=after,
        result_sha256=None if result_raw is None else sha(result_raw),
        actual_accounting=None if result is None else result["accounting"],
        wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
        hia_native_cell_scalar_calls=0, ordinary_execute_receipts=0,
        old_trajectory_replays=0, automatic_retry=False,
        all_nested_rust_exits_confirmed=bool(passed),
        any_unmatched_or_unread_prefix_remains_unknown=not passed)
    write(out/"FINISH.json", receipt)
    print(json.dumps(dict(status=receipt["status"], qualification_pid=process_cost["pid"],
        qualification_exit_code=process_cost["exit_code"],
        result_sha256=receipt["result_sha256"], source_before_equals_after=before == after,
        out=str(out)), sort_keys=True), flush=True)
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
