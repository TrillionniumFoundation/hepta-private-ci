"""Single child owner; WNOWAIT, kill the held group, then direct reap."""
import hashlib
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import threading
import time
import traceback
import types

CHILD = None
REAPED = False
STARTED = None
MASK = {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM}
BOOTSTRAP = """import os,sys,hashlib
p,expected=sys.argv[1:3]
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
try:
 data=b''
 while True:
  block=os.read(fd,65536)
  if not block: break
  data+=block
  if len(data)>65536: raise ValueError('WORKER_SOURCE_CAP')
finally: os.close(fd)
if hashlib.sha256(data).hexdigest()!=expected: raise ValueError('WORKER_SOURCE_PIN')
sys.argv=[p]+sys.argv[3:]
exec(compile(data,p,'exec'),{'__name__':'__main__','__file__':p,'__builtins__':__builtins__})
"""

def kill_group():
    if CHILD is not None and not REAPED:
        try:
            os.killpg(CHILD.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

def reap():
    global REAPED
    if CHILD is None or REAPED:
        return None
    old = signal.pthread_sigmask(signal.SIG_BLOCK, MASK)
    try:
        pid, status = os.waitpid(CHILD.pid, 0)
        if pid != CHILD.pid:
            raise RuntimeError("REAP_IDENTITY")
        REAPED = True
        CHILD.returncode = os.waitstatus_to_exitcode(status)
        return CHILD.returncode
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)

def emergency(signum, frame):
    kill_group()
    try:
        reap()
    finally:
        os._exit(124 if signum == signal.SIGALRM else 152 if signum == signal.SIGXCPU else 143)

def load_packager(C, package, freeze):
    path = "source/archive_parts.py"
    raw = C.read(package/path, freeze["files"][path])
    module = types.ModuleType("guard_relax22_packager")
    module.__file__ = str(package/path)
    sys.modules[module.__name__] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module

def run(C, package_path, config_sha):
    """Called once by the byte-verified Root-local entry; no other child dispatch."""
    global CHILD, REAPED, STARTED
    C.need(STARTED is None, "OWNER_NO_REENTRY")
    STARTED = time.monotonic()
    C.need(threading.active_count() == 1, "OWNER_FRESH_SINGLE_THREAD")
    for sig in MASK:
        signal.signal(sig, emergency)
    signal.setitimer(signal.ITIMER_REAL, C.RESOURCE["owner_alarm_seconds"])
    os.umask(0o077)
    allowed = os.sched_getaffinity(0)
    C.need(bool(allowed), "NONEMPTY_ALLOWED_CPU_SET")
    os.sched_setaffinity(0, {min(allowed)})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < C.RESOURCE["minimum_nice"]:
        os.nice(C.RESOURCE["minimum_nice"]-current_nice)
    package = C.safe_path(package_path)
    cfg, inputs, freeze, source_before, admission, runtime = C.bind(package, config_sha)
    C.read(__file__, freeze["files"]["source/run_owner.py"])
    artifact_root = C.safe_path(cfg["artifact_root"])
    C.need(not artifact_root.exists(), "FRESH_ARTIFACT_NAMESPACE")
    artifact_root.mkdir(mode=0o700)
    C.fsync_dir(artifact_root.parent)
    out = package/"actual_once"
    C.need(not out.exists(), "ONCE_NAMESPACE_ABSENT")
    out.mkdir(mode=0o700)
    control_out = out/"control"
    control_out.mkdir(mode=0o700)
    C.fsync_dir(out); C.fsync_dir(package)
    stdout_path, stderr_path = out/"worker.stdout", out/"worker.stderr"
    stdout_fd = os.open(stdout_path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    stderr_fd = os.open(stderr_path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    observation, code, timed_out, failure = None, None, False, None
    spawned = None
    try:
        worker = package/"source/run_worker.py"
        worker_sha = freeze["files"]["source/run_worker.py"]["sha256"]
        control_sha = freeze["files"]["source/control.py"]["sha256"]
        C.read(worker, freeze["files"]["source/run_worker.py"])
        command = [sys.executable, "-I", "-B", "-c", BOOTSTRAP, str(worker), worker_sha,
                   "--package", str(package), "--config-sha", config_sha,
                   "--control-sha", control_sha]
        env = dict(os.environ)
        env.update({k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                                     "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")})
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["PYTHONHASHSEED"] = "0"
        C.create(control_out/"OWNER_INTENT.private.json", C.json_bytes({
            "schema": "hepta.guard-relax22.owner-intent.v2", "execution_id": C.KEY,
            "config_sha256": config_sha, "source_freeze_sha256": cfg["source_freeze_sha256"],
            "resources": C.RESOURCE, "worker_command": command,
            "one_worker_submission": True, "automatic_retry": False,
            "external_owner_bound_by_root": admission["external_owner"]}))
        old = signal.pthread_sigmask(signal.SIG_BLOCK, MASK)
        try:
            spawned = time.monotonic()
            CHILD = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout_fd, stderr=stderr_fd,
                                     start_new_session=True, close_fds=True, env=env, cwd=str(package))
            # Child inherits the larger external ceiling; parent lowers only after registration.
            resource.setrlimit(resource.RLIMIT_CPU, (C.RESOURCE["owner_cpu_soft"], C.RESOURCE["owner_cpu_hard"]))
            resource.setrlimit(resource.RLIMIT_AS, (C.RESOURCE["owner_as_bytes"], C.RESOURCE["owner_as_bytes"]))
            resource.setrlimit(resource.RLIMIT_FSIZE, (C.RESOURCE["file_bytes"], C.RESOURCE["file_bytes"]))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
        while True:
            observed = os.waitid(os.P_PID, CHILD.pid, os.WEXITED|os.WNOWAIT|os.WNOHANG)
            if observed is not None and observed.si_pid == CHILD.pid:
                elapsed = time.monotonic()-spawned
                observation = {"pid": observed.si_pid, "si_code": observed.si_code,
                               "si_status": observed.si_status, "first_WNOWAIT_elapsed_seconds": elapsed}
                timed_out = elapsed >= C.RESOURCE["worker_exit_observation_seconds"]
                break
            if time.monotonic()-spawned >= C.RESOURCE["worker_exit_observation_seconds"]:
                timed_out = True
                break
            if stdout_path.stat().st_size > C.RESOURCE["log_bytes"] or stderr_path.stat().st_size > C.RESOURCE["log_bytes"]:
                raise RuntimeError("LIVE_WORKER_LOG_CAP")
            time.sleep(.02)
        kill_group()
        code = reap()
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc)[:4096],
                   "traceback": traceback.format_exc()[-24576:]}
        kill_group()
        code = reap()
    finally:
        if CHILD is not None and not REAPED:
            kill_group()
            code = reap()
        os.fsync(stdout_fd); os.fsync(stderr_fd)
        os.close(stdout_fd); os.close(stderr_fd)
        C.fsync_dir(out)
    # Exit-window writes are covered by this post-reap check too.
    log_ok = stdout_path.stat().st_size <= C.RESOURCE["log_bytes"] and stderr_path.stat().st_size <= C.RESOURCE["log_bytes"]
    worker_terminal = None
    post_ok = False
    try:
        worker_terminal = C.loads(C.read(control_out/"WORKER_TERMINAL.private.json"))
        source_after = C.source_check(package, freeze, verify=False)
        C.create(control_out/"OUTER_SOURCE_AFTER.private.json", C.json_bytes(source_after))
        input_after = {n: C.digest(C.read(Path(cfg["private_input_root"])/n)) for n in C.INPUT_NAMES}
        C.create(control_out/"OUTER_INPUTS_AFTER.private.json", C.json_bytes(input_after))
        post_ok = source_after == source_before and input_after == cfg["inputs"]
    except Exception as exc:
        failure = failure or {"type": type(exc).__name__, "message": str(exc)[:4096]}
        C.create(control_out/"OUTER_POSTCHECK_FAILURE.private.json", C.json_bytes(failure))
    success_candidate = bool(code == 0 and REAPED and not timed_out and log_ok and failure is None
        and worker_terminal is not None and worker_terminal.get("status") == "SUCCEEDED"
        and worker_terminal.get("post_identity_pass") is True and post_ok)
    summary = {"schema": "hepta.guard-relax22.owner-terminal.v2", "execution_id": C.KEY,
        "worker_exit_code": code, "worker_reaped": REAPED, "first_exit_observation": observation,
        "worker_timeout": timed_out, "post_reap_logs_within_cap": log_ok, "failure": failure,
        "scientific_result_candidate_success": success_candidate,
        "elapsed_before_terminal_seconds": time.monotonic()-STARTED,
        "owner_cpu_prefix_seconds": time.process_time(),
        "worker_cpu_reaped_seconds": resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
                                    resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        "package_and_final_time_gate_still_required": True,
        "worker_intended_terminal_is_not_authoritative_exit": True,
        "external_timeout_bootstrap_CPU_included_claimed": False}
    C.create(control_out/"OWNER_TERMINAL.private.json", C.json_bytes(summary))
    manifest = C.tree_inventory(out)
    C.create(out/"EVIDENCE_MANIFEST.private.json", C.json_bytes({
        "schema": "hepta.guard-relax22.evidence-manifest.v2", **manifest,
        "self_exclusion": "EVIDENCE_MANIFEST.private.json only",
        "includes_owner_and_worker_terminals": True}))
    final_tree = C.tree_inventory(out)  # includes manifest size and count
    C.fsync_dir(control_out); C.fsync_dir(out)
    packager = load_packager(C, package, freeze)
    delivered = packager.package(C, out, package, cfg, cfg["artifact_root"], summary)
    elapsed = time.monotonic()-STARTED
    success = success_candidate and elapsed < C.RESOURCE["owner_success_seconds"] and delivered["complete"]
    report = {"schema": "hepta.guard-relax22.external-owner-observation.v2", "execution_id": C.KEY,
        "owner_success": success, "intended_exit_code": 0 if success else 1,
        "elapsed_after_artifact_fsync_seconds": elapsed, "worker_reaped": REAPED,
        "worker_exit_code": code, "run_tree": {k: final_tree[k] for k in ("bytes","files")},
        "delivery": delivered, "authoritative_root_external_terminal_still_required": True}
    print(C.json_bytes(report).decode("ascii"), end="", flush=True)
    signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if success else 1
