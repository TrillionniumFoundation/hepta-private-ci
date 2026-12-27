"""Linux-only, one-shot supervisor for the frozen complete-parameter probe."""

import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
BUNDLE = ROOT / "full_parameter_bundle_v1"
OUTPUT = ROOT / "full_parameter_inverse_run_v1"
SUPERVISION = ROOT / "full_parameter_inverse_supervision_v1"
FREEZE_SHA = "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f"
MEMORY_BYTES = 8 * 1024**3
WALL_SECONDS = 900
CPU_SECONDS = 3600
THREAD_ENV = {"OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4", "OPENBLAS_NUM_THREADS": "4",
              "NUMEXPR_NUM_THREADS": "4", "VECLIB_MAXIMUM_THREADS": "4"}
SOURCE_NAMES = (
    "launch_registered.py", "run_full_parameter.py", "inverse_math.py",
    "parameter_identity.py", "full_parameter_probe.py", "PROTOCOL.json",
    "../calibration_forward/calibration_forward.py", "../calibration_forward/PROTOCOL.json",
    "../calibration_forward/SOURCE_FREEZE.json",
    "../calibration_forward/original_worker/natural_protocol.py",
    "../calibration_forward/original_worker/natural_runtime.py",
)
MODEL = "/home/qian-qi/models/116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1__model.safetensors"
CONFIG = "/home/qian-qi/HeptaRuntimeTasks/pft-original-core-recovery-20261214-065e51657624/run02/core_extracted/models/pythia-14m/config.json"
INPUTS = "/home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-preparation-v1/inputs"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_path(path):
    path = Path(path)
    require(path.is_absolute(), "absolute path required")
    require(not any(item.is_symlink() for item in (path, *path.parents)),
            "symlink path component rejected")
    return path


def read_regular(path, limit=4 * 1024**2):
    path = safe_path(path)
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "bounded regular file required")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == info.st_size <= limit and
            (info.st_ino, info.st_dev, info.st_size, info.st_mtime_ns) ==
            (after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns),
            "file changed during read")
    return raw


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def verify_source(bundle):
    root = safe_path(bundle) / "full_parameter_inverse"
    raw = read_regular(root / "SOURCE_FREEZE.json")
    require(digest(raw) == FREEZE_SHA, "scientific source freeze differs")
    document = json.loads(raw)
    require(document["schema"] == "pft.full-parameter-inverse.source-freeze.v1" and
            set(document["files"]) == set(SOURCE_NAMES), "unexpected scientific source set")
    files, directories = {}, set()
    for name in SOURCE_NAMES:
        path = safe_path(root / name)
        contents = read_regular(path)
        require(digest(contents) == document["files"][name], "scientific source changed: " + name)
        files[name] = {"sha256": digest(contents), "bytes": len(contents)}
        directories.add(path.parent)
    for directory in directories:
        require(not (directory / "__pycache__").exists() and not list(directory.glob("*.pyc")),
                "fresh bytecode-free bundle required")
    return files


def qualified_environment(path):
    raw = read_regular(path)
    value = json.loads(raw)
    runtime = value["runtime"]
    require(value["complete"] is True and runtime["torch"] == "2.13.0+cpu" and
            runtime["transformers"] == "4.57.3" and runtime["cuda"] is None and
            runtime["hip"] is None and runtime["gpt_neox_imported"] is True and
            value["pip_check"]["returncode"] == 0, "CPU environment is not qualified")
    return {"sha256": digest(raw), "bytes": len(raw), "runtime": runtime,
            "actual_runtime_checked_again_by_scientific_entry": True}


def process_group_members(pgid):
    require(int(Path("/proc/self").resolve().name) == os.getpid(),
            "matching Linux proc PID namespace required")
    members = []
    page_size = os.sysconf("SC_PAGE_SIZE")
    for directory in Path("/proc").iterdir():
        if not directory.name.isdecimal():
            continue
        try:
            raw = (directory / "stat").read_text()
        except (FileNotFoundError, ProcessLookupError):
            continue
        fields = raw[raw.rfind(")") + 2:].split()
        if len(fields) < 22 or int(fields[2]) != pgid:
            continue
        require(int(fields[3]) == pgid, "owned process group has unexpected session")
        members.append({"pid": int(directory.name), "state": fields[0],
                        "start_ticks": int(fields[19]),
                        "rss_bytes": max(0, int(fields[21])) * page_size})
    return members


def wait_without_reaping(pid):
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)


def supervise(command, working_directory, logs, cpus, stop_signal, *,
              wall_seconds=WALL_SECONDS, memory_bytes=MEMORY_BYTES, cpu_seconds=CPU_SECONDS,
              sample_seconds=0.1, cleanup_grace_seconds=2.0):
    """Keep the leader unreaped until all group signalling has finished."""
    started, supervisor_cpu = time.monotonic(), time.process_time()
    deadline = started + wall_seconds
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("PYTHON", "DYLD_")) and key not in
           {"LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH", "__PYVENV_LAUNCHER__"}}
    env.update(THREAD_ENV, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
               PYTHONDONTWRITEBYTECODE="1")

    def limits():
        os.umask(0o077)
        os.sched_setaffinity(0, cpus)
        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    proc, usage, returncode, reason = None, None, None, None
    anchor_intact, stopped = True, False
    peak_rss, samples, last_members, cleanup_actions = 0, 0, [], []
    stdout_path, stderr_path = logs / "stdout.bin", logs / "stderr.bin"

    def observe():
        nonlocal anchor_intact, peak_rss, samples, last_members
        try:
            exited = wait_without_reaping(proc.pid) is not None
        except ChildProcessError:
            anchor_intact = False
            raise RuntimeError("owned leader was unexpectedly reaped")
        last_members = process_group_members(proc.pid)
        samples += 1
        live = [item for item in last_members if item["state"] not in {"Z", "X"}]
        rss = sum(item["rss_bytes"] for item in live)
        peak_rss = max(peak_rss, rss)
        return exited, live, rss

    with stdout_path.open("xb", buffering=0) as stdout, stderr_path.open("xb", buffering=0) as stderr:
        try:
            require(not stop_signal["number"], "signal received before launch")
            proc = subprocess.Popen(command, cwd=working_directory, env=env, shell=False,
                                    stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                    start_new_session=True, preexec_fn=limits)
            write_new(logs / "CHILD_STARTED.json", {"pid": proc.pid, "process_group": proc.pid,
                "session": proc.pid, "argv": command, "source_checked_before_launch": True})
            while True:
                exited, live, rss = observe()
                if stop_signal["number"]:
                    reason = "signal_" + str(stop_signal["number"])
                    break
                if rss > memory_bytes:
                    reason = "sampled_group_rss_limit"
                    break
                if time.monotonic() >= deadline:
                    reason = "wall_timeout"
                    break
                if exited:
                    if live:
                        reason = "leader_exited_with_live_descendants"
                    break
                time.sleep(sample_seconds)
        except BaseException as error:
            reason = "supervision_" + type(error).__name__
        finally:
            # Signal handlers only set a flag, so cleanup and receipts remain uninterrupted.
            if proc is not None and anchor_intact:
                for signum in (signal.SIGTERM, signal.SIGKILL):
                    try:
                        exited, live, _rss = observe()
                    except Exception:
                        exited, live = False, None
                    if not anchor_intact:
                        break
                    if exited and live == []:
                        stopped = True
                        break
                    # The unreaped direct child reserves this session/group identifier.
                    try:
                        os.killpg(proc.pid, signum)
                        cleanup_actions.append({"signal": signum, "process_group": proc.pid})
                    except ProcessLookupError:
                        pass
                    grace_end = time.monotonic() + cleanup_grace_seconds
                    while time.monotonic() < grace_end:
                        try:
                            exited, live, _rss = observe()
                        except Exception:
                            break
                        if exited and not live:
                            stopped = True
                            break
                        time.sleep(sample_seconds)
                    if stopped:
                        break
                # No group lookup or signal is performed after this final reap.
                if anchor_intact:
                    try:
                        if wait_without_reaping(proc.pid) is not None:
                            _pid, status, usage = os.wait4(proc.pid, 0)
                            returncode = os.waitstatus_to_exitcode(status)
                            proc.returncode = returncode
                    except ChildProcessError:
                        anchor_intact = False
                        stopped = False
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
    if proc is None:
        stopped = True
    if stop_signal["number"] and reason is None:
        reason = "signal_" + str(stop_signal["number"])
    return {"state": "succeeded" if stopped and returncode == 0 and reason is None
            else "failed" if stopped else "unknown", "reason": reason,
            "pid": None if proc is None else proc.pid, "returncode": returncode,
            "owned_process_group_stopped": stopped, "leader_retained_until_cleanup": anchor_intact,
            "cleanup_actions": cleanup_actions, "last_group_members_before_reap": last_members,
            "signal_received": stop_signal["number"], "automatic_retry": False,
            "wall_seconds": time.monotonic() - started,
            "supervisor_cpu_seconds": time.process_time() - supervisor_cpu,
            "wait4_cpu_user_seconds": None if usage is None else usage.ru_utime,
            "wait4_cpu_system_seconds": None if usage is None else usage.ru_stime,
            "wait4_peak_rss_bytes": None if usage is None else usage.ru_maxrss * 1024,
            "wait4_scope": "direct launcher and descendants it waited; not un-waited orphan usage",
            "sampled_group_rss_peak_bytes": peak_rss, "group_samples": samples,
            "sampled_group_rss_scope": "sum of live member RSS; shared pages may be counted repeatedly",
            "hard_address_space_limit_bytes_per_process": memory_bytes,
            "aggregate_hard_memory_cap": False, "partial_outputs_preserved": True}


def main():
    wall, cpu = time.monotonic(), time.process_time()
    os.umask(0o077)
    stop_signal = {"number": None}

    def record_signal(number, _frame):
        if stop_signal["number"] is None:
            stop_signal["number"] = number

    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, record_signal)
    require(sys.platform.startswith("linux") and hasattr(os, "WNOWAIT"), "Linux waitid required")
    require(safe_path(ROOT).is_dir(), "registered task root is absent")
    require(Path(__file__).resolve() == BUNDLE / "supervise_full_parameter.py",
            "registered supervisor location required")
    require(not safe_path(OUTPUT).exists(), "scientific output exists; no resume or automatic retry")
    safe_path(SUPERVISION).mkdir(mode=0o700, exist_ok=False)
    receipt = {"schema": "pft.full-parameter-inverse.outer-supervision.v1", "complete": False,
        "source_freeze_sha256": FREEZE_SHA, "supervisor_sha256": digest(read_regular(Path(__file__).resolve())),
        "bundle": str(BUNDLE), "output": str(OUTPUT), "automatic_retry": False,
        "limits": {"cpu_affinity_count": 4, "wall_seconds": WALL_SECONDS, "cpu_seconds": CPU_SECONDS,
                   "address_space_bytes_per_process": MEMORY_BYTES, "sampled_group_rss_bytes": MEMORY_BYTES,
                   "sample_seconds": 0.1, "cleanup_grace_seconds_per_signal": 2.0}}
    write_new(SUPERVISION / "STARTED.json", receipt)
    try:
        files = verify_source(BUNDLE)
        environment = qualified_environment(ROOT / "CPU_ENVIRONMENT_QUALIFIED.json")
        cpus = sorted(os.sched_getaffinity(0))[:4]
        require(len(cpus) == 4, "at least four available CPU affinity entries required")
        require(shutil.disk_usage(ROOT).free >= 512 * 1024**2, "512 MiB free output space required")
        require(int(Path("/proc/self").resolve().name) == os.getpid(),
                "matching Linux proc PID namespace required before spawning")
        python = ROOT / "forward_venv/bin/python"
        require(python.is_file() and os.access(python, os.X_OK), "qualified interpreter absent")
        command = [str(python), "-B", str(BUNDLE / "full_parameter_inverse/launch_registered.py"),
                   "--source-manifest-sha256", FREEZE_SHA, "--model", MODEL,
                   "--config", CONFIG, "--inputs", INPUTS, "--out", str(OUTPUT)]
        receipt.update(command=command, environment=environment, source_files=files, cpu_affinity=cpus,
                       source_checked_before_ml_launch=True)
        write_new(SUPERVISION / "ADMISSION.json", receipt)
        remaining = WALL_SECONDS - (time.monotonic() - wall)
        require(remaining > 0, "preflight used entire wall budget")
        execution = supervise(command, BUNDLE, SUPERVISION, cpus, stop_signal, wall_seconds=remaining)
        receipt["execution"] = execution
        require(verify_source(BUNDLE) == files, "source bundle changed during run")
        final_path = OUTPUT / "FULL_PARAMETER_INVERSE_RESULT.json"
        if execution["state"] == "succeeded" and final_path.is_file():
            raw = read_regular(final_path, 16 * 1024**2)
            final = json.loads(raw)
            receipt.update(result_sha256=digest(raw), result_bytes=len(raw),
                           all_registered_arms_evaluated=final["experiment"]["all_registered_arms_evaluated"])
            receipt["complete"] = (final["complete"] is True and
                final["parent_parameters_and_buffers_restored"] is True and
                final["source_manifest_sha256"] == FREEZE_SHA)
    except BaseException as error:
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
    receipt.update(wall_seconds=time.monotonic() - wall, supervisor_cpu_seconds=time.process_time() - cpu,
                   signal_received=stop_signal["number"], partial_outputs_preserved=True)
    write_new(SUPERVISION / "RESULT.json", receipt)
    print(json.dumps({"complete": receipt["complete"], "supervision": str(SUPERVISION),
                      "output": str(OUTPUT), "automatic_retry": False}), flush=True)
    return 0 if receipt["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
