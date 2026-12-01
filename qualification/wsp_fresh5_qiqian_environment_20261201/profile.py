"""One private qiqian CPU environment observation; no research inputs or sampling."""
import contextlib
import hashlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

REQUEST_ID = "wsp-fresh5-qiqian-environment-profile-20261201-4cbd-v1"
OUTPUT = Path("/kaggle/working")
THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
PROFILE = "FRESH5_ENVIRONMENT_PROFILE.json"
MANIFEST = "FRESH5_ENVIRONMENT_MANIFEST.json"


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def file_pin(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
            raise ValueError("bounded regular identity file")
        h, count = hashlib.sha256(), 0
        while True:
            chunk = os.read(fd, min(1 << 20, cap + 1 - count))
            if not chunk:
                break
            count += len(chunk)
            if count > cap:
                raise ValueError("identity byte cap")
            h.update(chunk)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if any(getattr(before, k) != getattr(after, k) for k in fields) or count != before.st_size:
            raise ValueError("identity file changed")
        return dict(bytes=count, sha256=h.hexdigest())
    finally:
        os.close(fd)


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 1 << 20:
        raise ValueError("one MiB report cap")
    path = OUTPUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        if f.write(raw) != len(raw):
            raise IOError("short environment report")
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def simple(value, depth=0):
    if depth > 8:
        return "DEPTH_LIMIT"
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else "NONFINITE_METADATA"
    if isinstance(value, (list, tuple)):
        return [simple(x, depth + 1) for x in value]
    if isinstance(value, dict):
        return {str(k): simple(v, depth + 1) for k, v in value.items()}
    return {"type": type(value).__name__}


def output_manifest():
    rows, total = [], 0
    for root, dirs, files in os.walk(OUTPUT, topdown=True, followlinks=False):
        if len(Path(root).relative_to(OUTPUT).parts) > 4:
            raise ValueError("output directory depth")
        for name in dirs:
            if stat.S_ISLNK(os.lstat(Path(root) / name).st_mode):
                raise ValueError("output directory symlink")
        for name in files:
            p = Path(root) / name
            relative = p.relative_to(OUTPUT).as_posix()
            if relative == MANIFEST:
                raise ValueError("new manifest already exists")
            info = os.lstat(p)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("regular single-link environment output")
            value = file_pin(p, 1 << 20)
            total += value["bytes"]
            if len(rows) >= 64 or total > 4 << 20:
                raise ValueError("environment output bounds")
            rows.append(dict(path=relative, **value))
    return dict(schema="hepta-artifact-manifest-v1", request_id=REQUEST_ID,
                files=sorted(rows, key=lambda x: x["path"]))


def main():
    start, cpu = time.monotonic(), time.process_time()
    record = dict(schema="hepta-fresh5-qiqian-environment-observation-v1",
        request_id=REQUEST_ID, status="STARTING", complete=False, model_calls=0,
        hidden_calls=0, head_calls=0, DP_calls=0, scientific_entropy_calls=0,
        installs=0, network_requests_from_profile=0, private_input_files=0,
        owner_lifecycle_qualified=False, numeric_source_qualified=False,
        production_adoption=False, observed_source_file=None, stage="START",
        error=None)
    os.umask(0o077)
    # Exclusivity is for this observation's new output files. It is not a
    # substitute for scientific process-tree ownership.
    write("FRESH5_PROFILE_STARTED.json",
          dict(schema=record["schema"], request_id=REQUEST_ID, started=True,
               scientific_execution=False))
    try:
        def timeout(*_):
            raise TimeoutError("thirty second cooperative profile deadline")
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(30)
        inherited = {name: list(resource.getrlimit(getattr(resource, name)))
                     for name in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")}
        record["inherited_limits"] = inherited
        for name, value in (("RLIMIT_CPU", (10, 12)),
                            ("RLIMIT_AS", (2 << 30, 2 << 30)),
                            ("RLIMIT_FSIZE", (4 << 20, 4 << 20))):
            resource.setrlimit(getattr(resource, name), value)
        record["effective_limits"] = {
            name: list(resource.getrlimit(getattr(resource, name))) for name in inherited}
        record["stage"] = "RESOURCE_METADATA"
        affinity = sorted(os.sched_getaffinity(0))
        if not affinity:
            raise ValueError("nonempty affinity")
        record["initial_affinity"] = affinity
        os.sched_setaffinity(0, {affinity[0]})
        record["selected_cpu"] = affinity[0]
        record["effective_affinity"] = sorted(os.sched_getaffinity(0))
        for name in THREAD_ENV:
            os.environ[name] = "1"
        record["thread_environment"] = {name: os.environ[name] for name in THREAD_ENV}
        fs = os.statvfs(OUTPUT)
        record["available_bytes"] = fs.f_bavail * fs.f_frsize
        record["scientific_two_GiB_capacity_observed"] = record["available_bytes"] >= 2 << 30
        record["python"] = dict(version=sys.version, executable=sys.executable,
                                implementation=sys.implementation.name,
                                elf=file_pin(os.path.realpath(sys.executable), 64 << 20))
        record["machine"] = os.uname().machine
        record["kernel_release"] = os.uname().release
        try:
            record["boot_id"] = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError as exc:
            record["boot_id_error"] = type(exc).__name__
        if "__file__" in globals():
            try:
                record["observed_source_file"] = file_pin(os.path.realpath(__file__), 1 << 20)
            except OSError as exc:
                record["observed_source_file_error"] = type(exc).__name__
        try:
            outcome = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except ChildProcessError:
            record["current_process_children_observation"] = "ECHILD"
        else:
            record["current_process_children_observation"] = "WAITABLE" if outcome is not None else "LIVE"
        record["process_interfaces"] = {
            "pidfd_open": hasattr(os, "pidfd_open"),
            "pidfd_send_signal": hasattr(signal, "pidfd_send_signal"),
            "wait4": hasattr(os, "wait4"),
            "waitid_P_ALL_WNOWAIT": all(hasattr(os, x) for x in ("waitid", "P_ALL", "WNOWAIT")),
            "setsid": hasattr(os, "setsid"),
            "self_children_path_exists": Path("/proc/self/task", str(os.getpid()), "children").exists(),
            "thread_self_children_path_exists": Path("/proc/thread-self/children").exists(),
        }
        record["mxcsr"] = "NOT_OBSERVED_NO_UNAUTHENTICATED_READER_EXECUTED"
        record["stage"] = "NUMPY_IMPORT"
        record["numpy_metadata_version"] = importlib.metadata.version("numpy")
        captured = io.StringIO()
        try:
            with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
                import numpy as np
        finally:
            import_prefix = captured.getvalue()
            record["numpy_import_output"] = import_prefix[:16384]
            record["numpy_import_output_complete"] = len(import_prefix) <= 16384
        core = np._core._multiarray_umath
        record["numpy"] = dict(version=np.__version__,
            extension=file_pin(os.path.realpath(core.__file__), 64 << 20),
            cpu_baseline=simple(getattr(core, "__cpu_baseline__", None)),
            cpu_dispatch=simple(getattr(core, "__cpu_dispatch__", None)),
            cpu_features=simple(getattr(core, "__cpu_features__", None)))
        record["numpy_235_observed"] = np.__version__ == "2.3.5"
        # No NumPy arithmetic or model module is called. Availability/metadata
        # does not prove dispatch, RN/gradual mode or any old checkpoint parity.
        record["stage"] = "OBSERVED"
        record["complete"] = True
        record["status"] = "ENVIRONMENT_OBSERVED_ONLY"
    except BaseException as exc:
        record["status"] = "OBSERVATION_FAILED"
        record["error"] = dict(type=type(exc).__name__,
            message_sha256=hashlib.sha256(str(exc).encode()).hexdigest())
    finally:
        signal.alarm(0)
        record.update(self_cpu_before_final=time.process_time() - cpu,
                      wall_before_final=time.monotonic() - start,
                      cost_scope="One observation process; imports before main, final writes and provider parent costs are separate.",
                      whole_scientific_owner_qualification=False,
                      declared_provider_timeout_is_not_server_hard_limit=True)
        try:
            result_pin = write(PROFILE, record)
            # This manifest is an observed snapshot. The official collector
            # must reject any later provider file-set or byte mismatch.
            manifest_pin = write(MANIFEST, output_manifest())
            print(json.dumps(dict(request_id=REQUEST_ID, profile=result_pin,
                                  manifest=manifest_pin, result=record),
                             sort_keys=True, allow_nan=False), flush=True)
        except BaseException as exc:
            print(json.dumps(dict(request_id=REQUEST_ID, result_prefix=record,
                    publication_error=dict(type=type(exc).__name__,
                    message_sha256=hashlib.sha256(str(exc).encode()).hexdigest())),
                    sort_keys=True, allow_nan=False), flush=True)
            return 1
    return 0 if record["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
