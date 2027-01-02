"""Own one fixed Newton worker; resource admission precedes the science gate."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback

REQUEST = "hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1"
COMMIT = "e06730e5416b708598fc3e6968afcb005a75b6a5"
DRIVER = "tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/qualify_newton.py"
NEWTON = "tools/hcsn/rate_variability_20261231_r11/finite_inverse/monotone_fixed_box_20261231/run_v1/RESULTS.json"
PARENT_BYTES = 256 * 1024**2
WORKER_BYTES = 768 * 1024**2
ARTIFACT_BYTES = 32 * 1024**2
WORKER_SECONDS = 240
READINESS_SECONDS = 30


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp." + str(os.getpid()))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
    finally:
        temporary.unlink(missing_ok=True)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    return {"bytes": len(raw), "sha256": digest(raw)}


def identity(pid=None):
    pid = os.getpid() if pid is None else pid
    stat = Path(f"/proc/{pid}/stat").read_text()
    tail = stat.rsplit(")", 1)[1].split()
    return {"pid": pid, "pgid": os.getpgid(pid), "start_ticks": int(tail[19])}


def memory():
    result = {}
    for row in Path("/proc/self/status").read_text().splitlines():
        if row.startswith(("VmPeak:", "VmSize:", "VmRSS:")):
            name, size, unit = row.split()
            require(unit == "kB", "Unexpected Linux memory unit")
            result[name.rstrip(":") + "_bytes"] = int(size) * 1024
    return result


def observed():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.fegetround.restype = ctypes.c_int
    death = ctypes.c_int(-1)
    require(libc.prctl(2, ctypes.byref(death), 0, 0, 0) == 0, "Read parent-death signal")
    return {
        "identity": identity(),
        "parent_pid": os.getppid(),
        "rounding_mode": libc.fegetround(),
        "parent_death_signal_number": death.value,
        "rlimit_as": list(resource.getrlimit(resource.RLIMIT_AS)),
        "rlimit_cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "rlimit_fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "thread_affinities": {
            p.name: sorted(os.sched_getaffinity(int(p.name)))
            for p in Path("/proc/self/task").iterdir()
        },
        "memory": memory(),
        "python": sys.version,
    }


def worker(config_path):
    config = json.loads(Path(config_path).read_text())
    control = Path(config["control"])
    require(config["request_id"] == REQUEST and os.getpgrp() == os.getpid(), "Owned worker group")
    require(os.getppid() == config["parent_pid"], "Original parent disappeared")
    ready = observed()
    ready.update(request_id=REQUEST, manifest_sha256=config["manifest_sha256"])
    save(control / "WORKER_READY.json", ready)
    started = time.monotonic()
    while not (control / "SCIENCE_GO.json").exists():
        require(time.monotonic() - started < READINESS_SECONDS, "Parent science gate absent")
        require(os.getppid() == config["parent_pid"], "Original parent disappeared")
        time.sleep(0.02)
    gate = json.loads((control / "SCIENCE_GO.json").read_text())
    require(gate["request_id"] == REQUEST and gate["worker_identity"] == identity()
            and gate["manifest_sha256"] == config["manifest_sha256"], "Science gate identity")
    os.execv(sys.executable, config["worker_argv"])


def manifest_observation(root, manifest_path, manifest_sha):
    raw = manifest_path.read_bytes()
    require(digest(raw) == manifest_sha, "Execution manifest identity")
    data = json.loads(raw)
    require(data["request_id"] == REQUEST and data["upstream_commit"] == COMMIT, "Frozen request")
    rows = {}
    for row in data["files"]:
        rel = Path(row["path"])
        require(not rel.is_absolute() and ".." not in rel.parts and str(rel) not in rows,
                "Invalid manifest member")
        path = root / rel
        require(path.resolve().is_relative_to(root) and path.is_file() and not path.is_symlink(),
                "Redirected or missing source")
        content = path.read_bytes()
        require(len(content) == row["bytes"] and digest(content) == row["sha256"],
                "Frozen member differs: " + str(rel))
        rows[str(rel)] = {"bytes": len(content), "sha256": digest(content)}
    own = Path(__file__).resolve()
    require(own.is_relative_to(root) and str(own.relative_to(root)) in rows, "Wrapper absent from freeze")
    return rows


def own_child_still_present(process, original):
    if process.poll() is not None:
        return False
    try:
        return identity(process.pid) == original
    except (FileNotFoundError, ProcessLookupError):
        return False


def output_bytes(paths):
    total = 0
    for root in paths:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except FileNotFoundError:
                # A temporary progress file may be atomically replaced in flight.
                continue
    return total


def parent(args):
    require(sys.platform == "linux" and sys.implementation.name == "cpython"
            and sys.version_info[:2] in ((3, 12), (3, 13), (3, 14)), "Frozen CPython platform")
    root = Path(args.root).resolve(strict=True)
    manifest = Path(args.manifest).resolve(strict=True)
    output, control = Path(args.output).absolute(), Path(args.control).absolute()
    require(output != control and not output.exists() and not control.exists(),
            "Original run directory already exists; observe it instead of replaying")
    require(not output.is_relative_to(control) and not control.is_relative_to(output),
            "Separate science and ownership evidence directories")
    require(args.cpu in os.sched_getaffinity(0), "CPU is outside permitted affinity")
    control.mkdir(parents=True, exist_ok=False)
    initial = manifest_observation(root, manifest, args.manifest_sha256)
    # The child inherits hard ceilings. Keep only its declared ceiling available
    # until Popen returns, then tighten the parent's hard limits before GO.
    resource.setrlimit(resource.RLIMIT_AS, (PARENT_BYTES, WORKER_BYTES))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ARTIFACT_BYTES, ARTIFACT_BYTES))
    used = resource.getrusage(resource.RUSAGE_SELF)
    cpu_base = math.ceil(used.ru_utime + used.ru_stime)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_base + 60, max(cpu_base + 65, 210)))
    os.sched_setaffinity(0, {args.cpu})
    save(control / "OWNED_REQUEST.json", {
        "request_id": REQUEST, "manifest_sha256": args.manifest_sha256,
        "source_commit": COMMIT, "parent": observed(), "source_before": initial,
        "output": str(output), "worker_wall_seconds": WORKER_SECONDS,
        "outer_parent_alarm_seconds": 360,
        "readiness_seconds": READINESS_SECONDS, "aggregate_artifact_limit_bytes": ARTIFACT_BYTES,
        "external_provider": None, "runtime_adopted": False,
    })
    handshake_path = control / "RESOURCE_HANDSHAKE.json"
    worker_argv = [
        sys.executable, "-B", str(root / DRIVER), "--execute", "--request-id", REQUEST,
        "--source-commit", COMMIT, "--root", str(root),
        "--field", str(root / "inputs/FIELD.json"),
        "--finite-domain", str(root / "inputs/FINITE_INVERSE_RESULTS.json"),
        "--saved-newton", str(root / NEWTON), "--manifest", str(manifest),
        "--manifest-sha256", args.manifest_sha256, "--handshake", str(handshake_path),
        "--output", str(output),
    ]
    config = {
        "request_id": REQUEST, "parent_pid": os.getpid(), "control": str(control),
        "manifest_sha256": args.manifest_sha256, "worker_argv": worker_argv,
    }
    config_path = control / "WORKER_CONFIG.json"
    save(config_path, config)
    original_parent = os.getpid()

    def constrain_child():
        os.setsid()
        os.sched_setaffinity(0, {args.cpu})
        resource.setrlimit(resource.RLIMIT_AS, (WORKER_BYTES, WORKER_BYTES))
        resource.setrlimit(resource.RLIMIT_CPU, (200, 210))
        resource.setrlimit(resource.RLIMIT_FSIZE, (ARTIFACT_BYTES, ARTIFACT_BYTES))
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(1, signal.SIGTERM, 0, 0, 0) != 0 or os.getppid() != original_parent:
            os._exit(125)

    environment = dict(os.environ)
    environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1",
                       OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    process = None
    child_identity = None
    gate_written = False
    began = time.monotonic()
    status = {"request_id": REQUEST, "manifest_sha256": args.manifest_sha256,
              "runtime_adopted": False, "worker_creation_attempted": False,
              "science_accepted": False, "worker_creation_returned": False}
    try:
        with (control / "WORKER_STDOUT.txt").open("xb") as stdout, \
             (control / "WORKER_STDERR.txt").open("xb") as stderr:
            status["worker_creation_attempted"] = True
            process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()),
                                        "--worker", str(config_path)],
                                       cwd=root, env=environment, stdout=stdout, stderr=stderr,
                                       preexec_fn=constrain_child)
            status["worker_creation_returned"] = True
            resource.setrlimit(resource.RLIMIT_AS, (PARENT_BYTES, PARENT_BYTES))
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_base + 60, cpu_base + 65))
            child_identity = identity(process.pid)
            status["worker_identity"] = child_identity
            ready_path = control / "WORKER_READY.json"
            while not ready_path.exists():
                require(process.poll() is None, "Worker ended before ready")
                require(time.monotonic() - began < READINESS_SECONDS, "Worker readiness deadline")
                time.sleep(0.02)
            require(time.monotonic() - began < READINESS_SECONDS, "Completed readiness exceeded deadline")
            ready = json.loads(ready_path.read_text())
            require(ready["identity"] == child_identity and ready["parent_pid"] == os.getpid()
                    and ready["request_id"] == REQUEST
                    and ready["manifest_sha256"] == args.manifest_sha256
                    and ready["rlimit_as"] == [WORKER_BYTES, WORKER_BYTES]
                    and ready["rlimit_cpu"] == [200, 210]
                    and ready["rlimit_fsize"] == [ARTIFACT_BYTES, ARTIFACT_BYTES]
                    and ready["rounding_mode"] == 0 and ready["parent_death_signal_number"] == 15
                    and all(a == [args.cpu] for a in ready["thread_affinities"].values()),
                    "Worker resource handshake mismatch")
            save(handshake_path, {
                "request_id": REQUEST, "manifest_sha256": args.manifest_sha256,
                "logical_cpu": args.cpu, "parent": observed(), "worker": ready,
                "parent_limit_bytes": PARENT_BYTES, "worker_limit_bytes": WORKER_BYTES,
                "total_address_limit_bytes": PARENT_BYTES + WORKER_BYTES,
            })
            save(control / "SCIENCE_GO.json", {
                "request_id": REQUEST, "manifest_sha256": args.manifest_sha256,
                "worker_identity": child_identity,
            })
            gate_written = True
            while process.poll() is None:
                require(time.monotonic() - began < WORKER_SECONDS, "Owned worker wall deadline")
                require(output_bytes((output, control)) <= ARTIFACT_BYTES - 65536,
                        "Aggregate artifact bound including reserved final status")
                time.sleep(0.2)
            status["worker_elapsed_at_exit"] = time.monotonic() - began
            require(status["worker_elapsed_at_exit"] <= WORKER_SECONDS,
                    "Completed worker exceeded wall deadline")
            status.update(exit_code=process.returncode, state="succeeded" if process.returncode == 0 else "failed")
    except BaseException as error:
        status.update(state="failed", error={
            "type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()})
    finally:
        if process is not None:
            if child_identity is not None and own_child_still_present(process, child_identity):
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    if own_child_still_present(process, child_identity):
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            else:
                process.wait(timeout=5)
            status["worker_returncode"] = process.returncode
            status["owned_worker_reaped"] = True
        status["science_gate_written"] = gate_written
        status["worker_creation_unknown"] = bool(status["worker_creation_attempted"] and process is None)
        status["elapsed_worker_wrapper_seconds"] = time.monotonic() - began
        status["parent_terminal"] = observed()
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        status["child_rusage"] = {"user_cpu_seconds": usage.ru_utime,
                                  "system_cpu_seconds": usage.ru_stime,
                                  "maximum_rss_bytes": usage.ru_maxrss * 1024}
        try:
            status["source_after"] = manifest_observation(root, manifest, args.manifest_sha256)
            status["source_unchanged"] = status["source_after"] == initial
            status["aggregate_artifact_bytes_before_status"] = output_bytes((output, control))
            require(status["source_unchanged"], "Source changed during execution")
            require(status["aggregate_artifact_bytes_before_status"] <= ARTIFACT_BYTES - 65536,
                    "Aggregate artifact bound")
            if status.get("state") == "succeeded" and status.get("worker_returncode") == 0:
                result_bytes = (output / "RESULTS.json").read_bytes()
                result = json.loads(result_bytes)
                require(result.get("schema") == "hepta.hcsn.saved-newton-two-point-qualification.v1"
                        and result.get("request_id") == REQUEST
                        and result.get("manifest_sha256") == args.manifest_sha256
                        and result.get("source_commit") == COMMIT
                        and result.get("accepted") is True and result.get("status") == "completed"
                        and result.get("runtime_adopted") is False,
                        "Successful process lacks the exact accepted scientific result")
                status["science_result"] = {"bytes": len(result_bytes), "sha256": digest(result_bytes),
                                             "execution_id": result["execution_id"]}
                status["science_accepted"] = True
        except BaseException as error:
            status.update(state="failed", science_accepted=False, postflight_error=str(error))
        prefix_bytes = output_bytes((output, control))
        status["aggregate_artifact_bytes_including_status"] = prefix_bytes
        for _ in range(12):
            encoded = (json.dumps(status, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
            total = prefix_bytes + len(encoded)
            if status["aggregate_artifact_bytes_including_status"] == total:
                break
            status["aggregate_artifact_bytes_including_status"] = total
        else:
            raise RuntimeError("Final artifact byte accounting did not stabilize")
        require(len(encoded) <= 65536, "Final status exceeds its reserved space")
        if total > ARTIFACT_BYTES:
            status.update(state="failed", science_accepted=False,
                          artifact_limit_failure={"observed_at_least": total, "limit": ARTIFACT_BYTES})
            for _ in range(12):
                encoded = (json.dumps(status, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
                total = prefix_bytes + len(encoded)
                if status["aggregate_artifact_bytes_including_status"] == total:
                    break
                status["aggregate_artifact_bytes_including_status"] = total
        save(control / "WRAPPER_STATUS.json", status)
    print(json.dumps({key: status.get(key) for key in (
        "state", "worker_returncode", "science_accepted", "science_gate_written", "owned_worker_reaped",
        "source_unchanged", "elapsed_worker_wrapper_seconds", "error", "postflight_error")}))
    return 0 if status.get("state") == "succeeded" else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
        return 0
    parser = argparse.ArgumentParser()
    for name in ("root", "manifest", "manifest-sha256", "output", "control"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()

    def stop_owned_parent(signum, _frame):
        raise TimeoutError("Owned parent supervisor signal " + str(signum))

    signal.signal(signal.SIGALRM, stop_owned_parent)
    signal.signal(signal.SIGTERM, stop_owned_parent)
    signal.alarm(360)
    try:
        return parent(args)
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    raise SystemExit(main())

