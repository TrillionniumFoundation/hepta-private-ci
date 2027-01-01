
import fcntl, json, os, pathlib, shutil, subprocess, sys, time

def inline_runner_argument(source):
    # The argument budget includes the terminating NUL byte.
    limit = 128 * 1024
    if len(source.encode("utf-8")) + 1 <= limit:
        return source
    import base64, zlib
    encoded = base64.b64encode(zlib.compress(source.encode("utf-8"), 9)).decode("ascii")
    argument = ("import base64,zlib;exec(compile(zlib.decompress(base64.b64decode("
        + repr(encoded) + ")), '<string>', 'exec', dont_inherit=True, optimize=0))")
    if len(argument.encode("utf-8")) + 1 > limit:
        raise SystemExit("trusted inline runner exceeds the original argument byte limit")
    return argument

req = json.load(sys.stdin)
hia_original_terminal = None
if req.get("hia_worker_terminal") is not None:
    import types
    HIA_TERMINAL_SOURCES = req.get("hia_worker_terminal_sources")
    if not isinstance(HIA_TERMINAL_SOURCES, dict):
        raise SystemExit("compiled original terminal closure is unavailable")
    hia_original_terminal = types.ModuleType("_hia_original_terminal")
    exec(compile(HIA_TERMINAL_SOURCES["custody"], "<compiled-runtime:custody>",
                 "exec", dont_inherit=True, optimize=0), hia_original_terminal.__dict__)
    hia_original_terminal.setup(HIA_TERMINAL_SOURCES)

req["default_cwd"] = os.getcwd()
os.umask(0o077)
job = private_job_directory(req["job_dir"], create=True)
lock_fd = os.open(job / "launch.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
lock_info = os.fstat(lock_fd)
if not stat.S_ISREG(lock_info.st_mode) or lock_info.st_uid != os.geteuid() or lock_info.st_nlink != 1 or stat.S_IMODE(lock_info.st_mode) != 0o600:
    raise SystemExit("unsafe remote launch lock")
launch_lock = os.fdopen(lock_fd, "a")
fcntl.flock(launch_lock.fileno(), fcntl.LOCK_EX)


def read_json(name):
    return private_read_json(name)

def atomic(name, value):
    target = job / name
    tmp = job / (name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True) + "\n")
        stream.flush(); os.fsync(stream.fileno())
    os.replace(tmp, target)
    fd = os.open(job, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

def stage_file(name, data, mode):
    # A durable request/launch must never refer to an unsynchronized input or
    # supervisor archive. Partial creates remain tombstones, never replacements.
    fd = os.open(job / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        os.fchmod(stream.fileno(), mode)
        stream.flush()
        os.fsync(stream.fileno())
    os.fsync(_hepta_directory_pins[-1])

stdin_text = req.pop("stdin", None)
existing = read_json("request.json")
if existing is not None:
    if (existing.get("job_id") != req.get("job_id") or existing.get("request_fingerprint") != req.get("request_fingerprint") or
            existing.get("job_dir") != req.get("job_dir") or existing.get("unit") != req.get("unit") or
            existing.get("request_digest", existing.get("request_fingerprint")) != req.get("request_digest", req.get("request_fingerprint"))):
        raise SystemExit("remote job directory is bound to a different request")
    if existing.get("allowed_cwd_prefixes", []) != req.get("allowed_cwd_prefixes", []):
        raise SystemExit("remote job execution root policy changed")
    launch = read_json("launch.json")
    exit_data = read_json("exit.json")
    # An existing request never launches again. Owner tombstones need not be
    # parsed here; status owns their conservative interpretation.
    if launch and launch.get("backend") == "launch_failed":
        raise SystemExit("prior remote launch failed; reconcile original identity without replay")
    if launch or exit_data:
        print(json.dumps({"ok": True, "reused_remote": True, **(launch or {"backend": "completed"})}, sort_keys=True))
        raise SystemExit(0)
    raise SystemExit("ambiguous prior launch: inspect this job; do not relaunch under another key")
else:
    if any(os.path.lexists(job / name) for name in ("stdin.bin","runner.py","owner-intent.json","started.json","child.json","launch.json","exit.json","exit.witness.json","exit.witness.json.tmp","stdout.log","stderr.log")):
        raise SystemExit("prior or uncertain job artifacts exist without request binding; no launch submitted")
    req["launch_nonce"] = os.urandom(16).hex()
    req["terminal_publication_protocol"] = 1
    # Only the fixed Java worker can adopt this namespace. No caller chooses
    # a cleanup path; old requests keep their original immutable metadata.
    if req.get("args") == ["rea-static-worker"] and stdin_text is not None:
        try:
            static_request = json.loads(stdin_text)
            if (static_request.get("schema") == "hepta.rea.static-request.v1" and
                    static_request.get("profile", {}).get("provider") in ("jadx", "ghidra")):
                req["engine_scratch_protocol"] = 1
        except (ValueError, TypeError, AttributeError):
            pass
    if stdin_text is not None:
        stage_file("stdin.bin", stdin_text.encode("utf-8"), 0o600)
        req["stdin_path"] = str(pathlib.Path(req["job_dir"]) / "stdin.bin")
    fd = os.open(job / "request.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(req, stream, sort_keys=True); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(job, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
if hia_original_terminal is not None:
    hia_original_terminal.start_keeper(HIA_TERMINAL_SOURCES, req,
        time.monotonic() + req["hia_worker_terminal"]["timeout_seconds"])
runner = r'''#!/usr/bin/env python3
import errno, fcntl, hashlib, json, os, pathlib, select, shutil, signal, stat, subprocess, sys, threading, time
# Only the trusted launcher chooses this argv marker, never request metadata.
# A legacy unmarked runner retains the original detached nice adjustment.
if len(sys.argv) not in (3, 4):
    raise SystemExit("invalid supervisor launch backend; no workload submitted")
launch_backend = sys.argv[3] if len(sys.argv) == 4 else "detached"
if launch_backend not in ("systemd", "detached"):
    raise SystemExit("invalid supervisor launch backend; no workload submitted")
binding = json.loads(sys.argv[2])
job = private_bound_job_directory(sys.argv[1], binding)
req = private_read_json("request.json")
if (req.get("job_id"), req.get("launch_nonce"), req.get("request_fingerprint")) != (binding["job_id"], binding["launch_nonce"], binding["request_fingerprint"]):
    raise SystemExit("remote launch identity changed; no workload submitted")

def atomic(name, value):
    target = job / name
    tmp = job / (name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    encoded = (json.dumps(value, sort_keys=True) + "\n").encode("utf-8")
    with os.fdopen(fd, "wb") as stream:
        stream.write(encoded)
        stream.flush(); os.fsync(stream.fileno())
    os.replace(tmp, target)
    os.fsync(_hepta_directory_pins[-1])
    return encoded

# Embedded only in the existing original-job supervisor, before any workload.
engine_scratch = None

def prepare_engine_scratch():
    if req.get("engine_scratch_protocol") != 1:
        return None
    if sys.platform != "linux":
        raise RuntimeError("managed static scratch requires Linux original-group observation")
    parent = _hepta_directory_pins[-1]
    os.mkdir("engine-scratch", 0o700, dir_fd=parent)
    fd = os.open("engine-scratch", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                 dir_fd=parent)
    info = os.fstat(fd)
    binding = {"schema": "hepta.rea.engine-scratch-owner.v1", "job_id": req["job_id"],
               "launch_nonce": req["launch_nonce"], "path": req["job_dir"] + "/engine-scratch",
               "device": info.st_dev, "inode": info.st_ino}
    if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
        os.close(fd)
        raise RuntimeError("managed engine directory is not private")
    os.fsync(fd)
    atomic("engine-scratch.json", binding)
    return {"fd": fd, "binding": binding}

def engine_group_members(group, deadline):
    members = []
    for count, entry in enumerate(os.scandir("/proc")):
        if count > 100000 or time.monotonic() >= deadline:
            raise RuntimeError("engine original-group observation budget exceeded")
        if not entry.name.isdigit():
            continue
        try:
            with open(entry.path + "/stat", "rb") as stream:
                raw = stream.read(16385)
        except (FileNotFoundError, ProcessLookupError):
            continue
        if len(raw) > 16384:
            raise RuntimeError("engine process identity exceeds its bound")
        fields = raw.rsplit(b")", 1)[1].split()
        if int(fields[2]) == group and fields[0] not in (b"Z", b"X"):
            members.append(int(entry.name))
    return members

def stop_engine_group_before_reap(child):
    # A held, unreaped leader reserves the original PGID. No saved numeric
    # group is ever signalled after the wait boundary or after ECHILD.
    with open("/proc/self/mountinfo", "rb") as source:
        mounts = source.read(1048577)
    if len(mounts) > 1048576:
        raise RuntimeError("engine process visibility exceeds its bound")
    for line in mounts.decode().splitlines():
        parts = line.split()
        if len(parts) > 5 and parts[4] == "/proc":
            for option in ",".join(parts[5:]).split(","):
                if option.startswith("hidepid=") and option not in ("hidepid=0", "hidepid=off"):
                    raise RuntimeError("engine original-group visibility is restricted")
    deadline = time.monotonic() + 2
    while True:
        exited = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        if exited is None or exited.si_pid != child.pid:
            raise RuntimeError("engine original child exit is unconfirmed; scratch retained")
        if not engine_group_members(child.pid, deadline):
            return True
        # Static Java children deliberately inherit this original group. A
        # crashed worker cannot leave its native decompiler writing scratch.
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        if time.monotonic() >= deadline:
            raise RuntimeError("engine original process group has not stopped")
        time.sleep(.01)

def engine_mount_id(fd):
    with open(f"/proc/self/fdinfo/{fd}", "rb") as source:
        raw = source.read(16385)
    if len(raw) > 16384:
        raise RuntimeError("engine mount identity exceeds its bound")
    return next(int(line.split(b":", 1)[1]) for line in raw.splitlines() if line.startswith(b"mnt_id:"))

def clear_engine_directory(fd, count, depth, deadline):
    if depth > 32:
        raise RuntimeError("engine cleanup depth exceeded")
    with os.scandir(fd) as entries:
        for entry in entries:
            count[0] += 1
            if count[0] > 100000 or time.monotonic() >= deadline:
                raise RuntimeError("engine cleanup budget exceeded")
            if entry.is_dir(follow_symlinks=False):
                child_fd = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                   dir_fd=fd)
                try:
                    if engine_mount_id(fd) != engine_mount_id(child_fd):
                        raise RuntimeError("engine cleanup refuses a mounted descendant")
                    original = os.fstat(child_fd)
                    clear_engine_directory(child_fd, count, depth + 1, deadline)
                    current = os.stat(entry.name, dir_fd=fd, follow_symlinks=False)
                    if (original.st_dev, original.st_ino) != (current.st_dev, current.st_ino):
                        raise RuntimeError("engine cleanup descendant identity changed")
                    os.rmdir(entry.name, dir_fd=fd)
                finally:
                    os.close(child_fd)
            else:
                os.unlink(entry.name, dir_fd=fd)

def finish_engine_scratch(group_stopped, child_reaped, error=None):
    binding = engine_scratch["binding"]
    result = {"schema": "hepta.rea.engine-scratch-cleanup.v1", "job_id": req["job_id"],
              "launch_nonce": req["launch_nonce"], "directory": "engine-scratch",
              "device": binding["device"], "inode": binding["inode"],
              "state": "retained", "removed": False, "durable": False, "worker_adopted": False,
              "original_process_group_stopped": group_stopped, "original_child_reaped": child_reaped}
    if not (group_stopped and child_reaped):
        result["error"] = error or "original child/group outcome unconfirmed; no cleanup submitted"
        return result
    fd = engine_scratch["fd"]
    parent = _hepta_directory_pins[-1]
    def verify():
        current = os.stat("engine-scratch", dir_fd=parent, follow_symlinks=False)
        if (not stat.S_ISDIR(current.st_mode) or current.st_uid != os.geteuid() or
                stat.S_IMODE(current.st_mode) != 0o700 or
                (current.st_dev, current.st_ino) != (binding["device"], binding["inode"])):
            raise RuntimeError("engine directory identity changed; original and replacement retained")
    try:
        verify()
        try:
            claim_fd = os.open("claim.json", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
                               dir_fd=fd)
            with os.fdopen(claim_fd, "rb") as claim_file:
                meta = os.fstat(claim_file.fileno())
                if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_uid != os.geteuid() or stat.S_IMODE(meta.st_mode) != 0o600 or meta.st_size > 16384:
                    raise ValueError("invalid worker adoption file")
                claim = json.loads(claim_file.read(16385))
            result["worker_adopted"] = (claim.get("schema") == "hepta.rea.engine-scratch-claim.v1" and
                                        claim.get("owner") == binding and claim.get("worker_pid") == child.pid and
                                        claim.get("engine") in ("ghidra", "jadx"))
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        result["state"] = "incomplete"
        clear_engine_directory(fd, [0], 0, time.monotonic() + 3)
        verify()
        os.rmdir("engine-scratch", dir_fd=parent)
        result["removed"] = True
        os.fsync(parent)
        result.update(state="removed", durable=True)
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)
    return result

def publish_terminal(value):
    if engine_scratch is not None and "scratch_cleanup" not in value:
        value = {**value, "scratch_cleanup": finish_engine_scratch(False, False)}
    value = {**value, "terminal_publication_protocol": 1,
             "job_id": req["job_id"], "launch_nonce": req["launch_nonce"]}
    encoded = atomic("exit.json", value)
    # A visible witness proves that the preceding exit file and directory
    # barriers returned. Losing the witness only makes status unconfirmed;
    # its presence does not claim its own final directory fsync survived loss.
    atomic("exit.witness.json", {
        "terminal_publication_protocol": 1,
        "job_id": req["job_id"],
        "launch_nonce": req["launch_nonce"],
        "exit_sha256": hashlib.sha256(encoded).hexdigest(),
    })

def reap_original_child(child, timeout):
    # Finish every original-group signal before entering this bounded wait.
    # Popen.wait maps ECHILD to a successful-looking zero; only an actual
    # waitpid return for this original child can prove a reap and exit code.
    wait_deadline = time.monotonic() + timeout
    while True:
        waited_pid, status = os.waitpid(child.pid, os.WNOHANG)
        if waited_pid == child.pid:
            child.returncode = os.waitstatus_to_exitcode(status)
            return child.returncode
        if waited_pid != 0:
            raise RuntimeError("wait returned an unexpected child identity")
        remaining = wait_deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("original child wait deadline exceeded")
        time.sleep(min(0.01, remaining))

def process_identity(pid):
    if sys.platform == "linux":
        try:
            ticks = int(pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()[19])
            boot = pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            return {"kind": "proc_start_ticks", "value": boot + ":" + str(ticks)} if boot else None
        except Exception:
            return None
    try:
        value = subprocess.check_output(["ps", "-p", str(pid), "-o", "lstart="], text=True, timeout=3).strip()
        return {"kind": "ps_lstart", "value": value} if value else None
    except Exception:
        return None

os.umask(0o077)
owner_fd = os.open(job / "owner.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
owner_stat = os.fstat(owner_fd)
if not stat.S_ISREG(owner_stat.st_mode) or owner_stat.st_uid != os.geteuid() or owner_stat.st_nlink != 1 or owner_stat.st_mode & 0o077:
    raise SystemExit("unsafe supervisor lifetime lock")
fcntl.flock(owner_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
if any(os.path.lexists(job / name) for name in ("owner-intent.json","started.json","exit.json","exit.witness.json","exit.witness.json.tmp")):
    raise SystemExit("prior supervisor intent or binding exists; workload must not be replayed")
if sys.platform == "linux":
    if not hasattr(os, "waitid") or not hasattr(os, "WNOWAIT"):
        raise SystemExit("non-reaping child identity observation unavailable; no workload submitted")
elif not all(hasattr(select, name) for name in ("kqueue","kevent","KQ_FILTER_PROC","KQ_NOTE_EXIT")):
    raise SystemExit("non-reaping child exit observation unavailable; no workload submitted")
owner_identity = process_identity(os.getpid())
if not owner_identity:
    raise SystemExit("supervisor start identity unavailable; no workload submitted")
owner_binding = {"at_unix_ms":int(time.time()*1000),"job_id":req["job_id"],
    "launch_nonce":req["launch_nonce"],"supervisor_pid":os.getpid(),
    "supervisor_uid":os.geteuid(),"supervisor_identity":owner_identity,
    "invocation_id":os.environ.get("INVOCATION_ID")}
def stage_owner(name):
    fd = os.open(job / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(owner_binding, stream, sort_keys=True); stream.flush(); os.fsync(stream.fileno())
# Both files must be synced and closed before one barrier publishes their names.
# Surviving partial creates remain tombstones; no workload precedes this barrier.
stage_owner("owner-intent.json")
stage_owner("started.json")
os.fsync(_hepta_directory_pins[-1])
child = None
cancel_requested = False

def stop_handler(signum, _frame):
    global cancel_requested
    cancel_requested = True

signal.signal(signal.SIGTERM, stop_handler)
signal.signal(signal.SIGINT, stop_handler)
# systemd has already applied Nice=; only the detached path needs an adjustment.
if launch_backend == "detached" and req.get("nice"):
    try:
        os.nice(int(req["nice"]))
    except OSError:
        pass
out = open(job / "stdout.log", "ab", buffering=0)
err = open(job / "stderr.log", "ab", buffering=0)
stdin_handle = subprocess.DEVNULL
if req.get("stdin_path"):
    stdin_handle = open(job / "stdin.bin", "rb", buffering=0)
env = os.environ.copy()
env.update(req.get("env", {}))
env["HEPTA_RUNTIME_JOB_ID"] = req["job_id"]
# The launcher alone chooses this binding, overriding caller or inherited env.
env.pop("HEPTA_RUNTIME_ENGINE_SCRATCH", None)

def pin_workload_cwd():
    # Keep the supervisor in its descriptor-pinned job directory: all receipt
    # paths below are relative to that owner, never the workload directory.
    roots = req.get("allowed_cwd_prefixes", [])
    if not isinstance(roots, list) or any(
        not isinstance(root, str) or not os.path.isabs(root) for root in roots
    ):
        raise PermissionError("invalid remote cwd policy")
    if roots and not req.get("cwd"):
        raise PermissionError("cwd required by remote execution policy")
    cwd = req.get("cwd") or req.get("default_cwd") or "."
    access = getattr(os, "O_PATH", os.O_RDONLY) if sys.platform == "linux" else getattr(os, "O_SEARCH", os.O_RDONLY)
    owner = os.open(cwd, access | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        physical_roots = [os.path.realpath(root) for root in roots]
        os.fchdir(owner)
        actual_cwd = os.getcwd()
        if physical_roots and not any(
            os.path.commonpath([actual_cwd, root]) == root for root in physical_roots
        ):
            raise PermissionError("cwd resolves outside allowed execution roots")
    except BaseException:
        os.close(owner)
        raise
    finally:
        os.fchdir(_hepta_directory_pins[-1])
    return owner

# BEGIN HIA EVALUATION OWNER BOUND V1
def hia_evaluation_owner_bound(req, env, selected_deadline):
    # This runs on the execution host in the original supervisor, before
    # Popen. It does not move the ordinary owner timer below, or grant time.
    name = "HEPTA_HIA_EVALUATION_DEADLINE_V1"
    if "--hia-evaluate-window-v1" not in req.get("args", []):
        return
    env.pop(name, None)
    if selected_deadline is not None or req.get("platform", "linux") != "linux":
        raise ValueError("evaluation window v1 does not replace a selected Worker owner")
    clock = time.get_clock_info("monotonic")
    if (clock.implementation != "clock_gettime(CLOCK_MONOTONIC)"
            or not clock.monotonic or clock.adjustable):
        raise ValueError("same-kernel Linux monotonic clock is required")
    timeout = req.get("timeout_seconds")
    if type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ValueError("finite original evaluation timeout is required")
    before = time.monotonic_ns()
    upper = before + timeout * 1000000000
    if type(before) is not int or not 0 <= before < upper <= (1 << 63) - 1:
        raise ValueError("original monotonic clock is outside the bounded domain")
    # The ordinary owner's float monotonic+timeout is sampled after Popen
    # and reader startup. One millisecond also dominates its <2 us rounding
    # error over this domain. This cap is conservative, not that timer's ID.
    env[name] = json.dumps({
        "schema": "hepta.hia.evaluate-owner-bound.v1",
        "clock": "linux-clock-monotonic-ns",
        "deadline_ns": upper - 1000000,
        "job_id": req["job_id"], "parent_pid": os.getpid(),
    }, sort_keys=True, separators=(",", ":"))
# END HIA EVALUATION OWNER BOUND V1

cwd_owner = None
selected_worker = None
selected_worker_deadline = None
try:
    cwd_owner = pin_workload_cwd()
    # No capture threads exist at this point. Descriptor custody and the
    # optional diagnostic prelude run in this original child before exec.
    def inherit_workload_cwd():
        os.fchdir(cwd_owner)
        os.close(cwd_owner)
        if selected_worker is not None:
            # The fixed ELF has no interpreter. Resolve its sealed FD at exec,
            # then close that FD; the native entry consumes the ordinary anchor.
            fcntl.fcntl(selected_worker.image, fcntl.F_SETFD, fcntl.FD_CLOEXEC)
            selected_worker.capture_child_launch_diagnostic()
            # Optional diagnostics must not move the physical exec boundary
            # beyond the same original deadline checked by the supervisor.
            if time.monotonic() >= selected_worker_deadline:
                raise TimeoutError("original selected Worker deadline expired before exec")
    engine_scratch = prepare_engine_scratch()
    if engine_scratch is not None:
        env["HEPTA_RUNTIME_ENGINE_SCRATCH"] = json.dumps(engine_scratch["binding"], sort_keys=True)
    if req.get("hia_worker_release") is not None:
        selected_worker = prepare_hia_worker_entry(req, env, stdin_handle)
        selected_worker_deadline = selected_worker.deadline
        if type(req.get("hia_worker_cgroup_protocol")) is not int or req["hia_worker_cgroup_protocol"] != 1:
            raise RuntimeError("selected Worker cgroup protocol is unavailable before exec")
        atomic("worker-release-cgroup.json", capture_hia_worker_cgroup(
            req, owner_binding, launch_backend, selected_worker_deadline))
        if req.get("hia_worker_terminal") is not None:
            hia_original_terminal.before_exec(req["hia_worker_terminal"], selected_worker_deadline)
        atomic("worker-release-entry.json", {
            "schema": "hepta.hia.worker-release-entry-capture.v1",
            "job_id": req["job_id"], "request_digest": req["request_digest"],
            "subject_sha256": selected_worker.subject_sha256,
            "entry_sha256": selected_worker.entry_sha256,
            "image_bytes": os.fstat(selected_worker.image).st_size,
            "image_mode": stat.S_IMODE(os.fstat(selected_worker.image).st_mode),
            "image_seals": fcntl.fcntl(selected_worker.image, fcntl.F_GET_SEALS),
            "stdin_sha256": selected_worker.stdin_sha256,
            "stdin_bytes": os.fstat(selected_worker.stdin).st_size,
            "stdin_mode": stat.S_IMODE(os.fstat(selected_worker.stdin).st_mode),
            "stdin_seals": fcntl.fcntl(selected_worker.stdin, fcntl.F_GET_SEALS),
            "capture_complete_monotonic": time.monotonic(),
            "original_deadline_monotonic": selected_worker.deadline,
        })
        if cancel_requested:
            raise RuntimeError("original selected Worker was cancelled before exec")
    if selected_worker is not None:
        selected_worker.prepare_launch_diagnostic()
    # Receipt fsync is part of the original finite budget. Never cross the
    # physical exec boundary after persistence has consumed that deadline.
    if selected_worker_deadline is not None and time.monotonic() >= selected_worker_deadline:
        raise TimeoutError("original selected Worker deadline expired before exec")
    hia_evaluation_owner_bound(req, env, selected_worker_deadline)
    child = subprocess.Popen(
        [selected_worker.executable if selected_worker is not None else req["executable"], *req.get("args", [])],
        cwd=None,
        preexec_fn=inherit_workload_cwd,
        pass_fds=(cwd_owner,) + (selected_worker.inherited if selected_worker is not None else ()),
        env=env,
        stdin=selected_worker.stdin if selected_worker is not None else stdin_handle,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    atomic("child.json", {
        "pid": child.pid,
        "identity": process_identity(child.pid),
    })
except Exception as exc:
    if child is not None:
        # Popen crossed the effect boundary. Keep the original child unreaped
        # until every group signal is sent, and never report a prelaunch error.
        group_signal = "submitted"
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            group_signal = "already_absent"
        except OSError:
            group_signal = "failed"
        child_reaped = False
        try:
            reap_original_child(child, 2)
            child_reaped = True
        except Exception:
            pass
        publish_terminal({
            "at_unix_ms": int(time.time() * 1000),
            "exit_code": 125,
            "supervisor_error": "child receipt publication failed after spawn",
            "effect_outcome": "unknown",
            "status_authoritative": False,
            "automatic_retry": False,
            "child_spawned": True,
            "child_pid": child.pid,
            "child_group_signal": group_signal,
            "child_reaped": child_reaped,
            "child_exit_code": child.returncode if child_reaped else None,
            "output_complete": False,
            "output_durable": False,
            "cancelled": False,
            "timed_out": False,
        })
        raise SystemExit(125)
    # A failed exec still owns two retained streams. Publish their exact
    # counts and barriers before the terminal witness, just as for a child
    # which ran; otherwise native observers cannot authenticate this failure.
    if selected_worker is not None:
        try:
            atomic("worker-release-launch-diagnostic.json", selected_worker.launch_diagnostic(exc))
        except Exception:
            # Missing diagnostics remain missing. They cannot replace the
            # original failure or authorize another execution attempt.
            pass
    diagnostic = (str(exc) + "\n").encode("utf-8", errors="replace")
    log_errors = {"stdout": None, "stderr": None}
    log_bytes = {"stdout": {"seen": 0, "stored": 0},
                 "stderr": {"seen": len(diagnostic), "stored": 0}}
    log_synced = {"stdout": False, "stderr": False}
    try:
        while log_bytes["stderr"]["stored"] < len(diagnostic):
            stored = err.write(diagnostic[log_bytes["stderr"]["stored"]:])
            if stored is None or stored <= 0:
                raise OSError("launch diagnostic write made no progress")
            log_bytes["stderr"]["stored"] += stored
    except Exception as output_error:
        log_errors["stderr"] = "write: " + str(output_error)
    for label, sink in (("stdout", out), ("stderr", err)):
        try:
            sink.flush()
            os.fsync(sink.fileno())
            log_synced[label] = True
        except Exception as sync_error:
            log_errors[label] = log_errors[label] or "sync: " + str(sync_error)
    output_complete = not any(log_errors.values())
    publish_terminal({
        "at_unix_ms": int(time.time() * 1000),
        "exit_code": 127,
        "launch_error": str(exc),
        "cancelled": False,
        "timed_out": False,
        "log_truncated": {"stdout": False, "stderr": False},
        "log_errors": log_errors,
        "log_bytes": log_bytes,
        "log_synced": log_synced,
        "output_complete": output_complete,
        "output_durable": output_complete and all(log_synced.values()),
    })
    raise SystemExit(127)
finally:
    if selected_worker is not None:
        selected_worker.close()
    if cwd_owner is not None:
        os.close(cwd_owner)

# Operator archives retain every byte; isolated compatibility remains bounded.
# Disk failures are explicit capture errors, never silent tail eviction.
log_truncated = {"stdout": False, "stderr": False}
log_errors = {"stdout": None, "stderr": None}
log_eof = {"stdout": False, "stderr": False}
log_drain_finished = {"stdout": None, "stderr": None}
log_bytes = {"stdout": {"seen": 0, "stored": 0}, "stderr": {"seen": 0, "stored": 0}}
def drain(stream, sink, label):
    stored = 0
    try:
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                log_eof[label] = True
                break
            log_bytes[label]["seen"] += len(chunk)
            keep = chunk if req.get("execution_mode") == "operator" else chunk[:max(0, 16 * 1024 * 1024 - stored)]
            if len(keep) != len(chunk):
                log_truncated[label] = True
            if log_errors[label] is None:
                try:
                    pending = memoryview(keep)
                    while pending:
                        written = sink.write(pending)
                        if written is None or written <= 0 or written > len(pending):
                            raise OSError("log write made invalid progress")
                        stored += written
                        log_bytes[label]["stored"] = stored
                        pending = pending[written:]
                except Exception as exc:
                    # Continue draining after storage failure; never deadlock the
                    # producer or publish silent success for lost output.
                    log_errors[label] = "write: " + str(exc)
    except Exception as exc:
        log_errors[label] = "read: " + str(exc)
    finally:
        try:
            stream.close()
        except Exception as exc:
            if log_errors[label] is None:
                log_errors[label] = "close: " + str(exc)
        log_drain_finished[label] = time.monotonic()

readers = None
try:
    readers = [threading.Thread(target=drain, args=(child.stdout, out, "stdout"), daemon=True),
               threading.Thread(target=drain, args=(child.stderr, err, "stderr"), daemon=True)]
    for reader in readers:
        reader.start()
except Exception as exc:
    # Reader startup is after Popen and the durable child receipt. Keep the
    # original child unreaped until the last group signal, just as for a
    # post-spawn receipt failure; this must never become a prelaunch error.
    primary_error = type(exc).__name__ + ": " + str(exc)
    cleanup_errors = []
    group_signal = "submitted"
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        group_signal = "already_absent"
    except Exception as cleanup:
        group_signal = "failed"
        cleanup_errors.append("signal: " + str(cleanup))
    child_reaped = False
    try:
        reap_original_child(child, 2)
        child_reaped = True
    except Exception as cleanup:
        cleanup_errors.append("wait: " + str(cleanup))
    for index, (label, stream) in enumerate((("stdout", child.stdout), ("stderr", child.stderr))):
        reader = readers[index] if readers is not None else None
        # ident remains set after a thread exits. Join every reader whose
        # startup is observable; do not join one without an observed ident.
        try:
            if reader is not None and reader.ident is not None:
                reader.join(timeout=2)
                if reader.is_alive():
                    cleanup_errors.append(label + ": output reader did not stop")
            else:
                stream.close()
        except Exception as cleanup:
            cleanup_errors.append(label + ": " + str(cleanup))
    try:
        publish_terminal({
            "at_unix_ms": int(time.time() * 1000),
            "exit_code": 125,
            "supervisor_error": "output reader startup failed after spawn: " + primary_error,
            "supervisor_cleanup_errors": cleanup_errors,
            "effect_outcome": "unknown",
            "status_authoritative": False,
            "automatic_retry": False,
            "child_spawned": True,
            "child_pid": child.pid,
            "child_group_signal": group_signal,
            "child_reaped": child_reaped,
            "child_exit_code": child.returncode if child_reaped else None,
            "output_complete": False,
            "output_durable": False,
            "cancelled": False,
            "timed_out": False,
        })
    except Exception as publication_error:
        # A failed error receipt must not replace the original startup error.
        raise exc from publication_error
    raise SystemExit(125)
timed_out = False
timeout = req.get("timeout_seconds")
deadline = selected_worker_deadline if selected_worker_deadline is not None else time.monotonic() + float(timeout) if timeout else None
stop_deadline, kill_submitted = None, False
# Preserve both original join budgets while the leader remains unreaped:
# stdout gets two seconds, then stderr gets two seconds after stdout finishes.
# The absolute four-second cap also bounds any cleanup after a failed join.
leader_drain_until, leader_reader_deadline = None, None
leader_reader_index, leader_reader_expired = 0, False
leader_drain_error, leader_group_signal = None, "not_submitted"
leader_group_signal_number = None
leader_kill_submitted, leader_cancel_signalled = False, False
leader_cleanup_errors = []
exit_queue, exit_seen = None, False
def exit_observation_failed(exc):
    # A failed observer does not establish that the submitted child stopped.
    # Except for ECHILD, this owner has never reaped its original child: finish
    # every group signal before its bounded wait. ECHILD expressly removes
    # that custody; neither a saved PID nor Popen's ECHILD compatibility result
    # may then authorize signalling or be presented as a known child exit.
    primary_error = type(exc).__name__ + ": " + str(exc)
    cleanup_errors = []
    custody_retained = not isinstance(exc, ChildProcessError) and getattr(exc, "errno", None) != errno.ECHILD
    group_signal, group_signal_number, child_reaped = "not_submitted", None, False
    if custody_retained:
        group_signal, group_signal_number = "submitted", int(signal.SIGKILL)
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError:
            group_signal = "already_absent"
        except Exception as cleanup:
            group_signal = "failed"
            cleanup_errors.append("signal: " + str(cleanup))
        try:
            reap_original_child(child, 2)
            child_reaped = True
        except Exception as cleanup:
            if isinstance(cleanup, ChildProcessError) or getattr(cleanup, "errno", None) == errno.ECHILD:
                custody_retained = False
            cleanup_errors.append("wait: " + str(cleanup))
    else:
        cleanup_errors.append("wait: original child custody unavailable; no signal or wait submitted")
    # This is a separate failure cleanup budget, never a new workload timeout
    # or a retry. One absolute join budget covers both already-started readers.
    join_deadline = time.monotonic() + 2
    for label, reader in zip(("stdout", "stderr"), readers):
        try:
            reader.join(timeout=max(0, join_deadline - time.monotonic()))
            if reader.is_alive():
                cleanup_errors.append(label + ": output reader did not stop")
        except Exception as cleanup:
            cleanup_errors.append(label + ": " + str(cleanup))
    if exit_queue is not None:
        try:
            exit_queue.close()
        except Exception as cleanup:
            cleanup_errors.append("observer close: " + str(cleanup))
    try:
        publish_terminal({
            "at_unix_ms": int(time.time() * 1000),
            "exit_code": 125,
            "supervisor_error": "child exit observation failed after spawn: " + primary_error,
            "supervisor_cleanup_errors": cleanup_errors,
            "effect_outcome": "unknown",
            "status_authoritative": False,
            "automatic_retry": False,
            "child_spawned": True,
            "child_pid": child.pid,
            "child_custody_retained": custody_retained,
            "child_group_signal": group_signal,
            "child_group_signal_number": group_signal_number,
            "child_reaped": child_reaped,
            "child_exit_code": child.returncode if child_reaped else None,
            "output_complete": False,
            "output_durable": False,
            "cancelled": bool(cancel_requested),
            "timed_out": bool(timed_out),
        })
    except Exception as publication_error:
        raise exc from publication_error
    raise SystemExit(125)

if sys.platform != "linux":
    try:
        exit_queue = select.kqueue()
        try:
            exit_queue.control([select.kevent(child.pid, filter=select.KQ_FILTER_PROC,
                flags=select.KQ_EV_ADD | select.KQ_EV_ENABLE, fflags=select.KQ_NOTE_EXIT)], 0, 0)
        except ProcessLookupError:
            exit_seen = True
    except Exception as exc:
        exit_observation_failed(exc)
while True:
    # waitid(WNOWAIT) / kqueue observes exit without reaping. The original
    # leader holds its PID/PGID until this one path completes all group signals.
    try:
        if sys.platform == "linux":
            exited = os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        else:
            exit_seen = exit_seen or bool(exit_queue.control([], 1, 0))
            exited = True if exit_seen else None
    except Exception as exc:
        exit_observation_failed(exc)
    now = time.monotonic()
    if exited is None and deadline is not None and now >= deadline:
        timed_out = True
    stopping = timed_out or cancel_requested
    if exited is not None and not stopping and leader_drain_until is None:
        leader_reader_deadline, leader_drain_until = now + 2, now + 4
    if leader_drain_until is not None:
        if not leader_kill_submitted:
            while leader_reader_index < len(readers):
                label = ("stdout", "stderr")[leader_reader_index]
                finished = log_drain_finished[label]
                # Natural completion requires EOF and an ended thread: a read
                # failure also ends drain without releasing inherited writers.
                # A completion timestamp later than this reader's deadline
                # cannot turn an expired join into success.
                if (log_eof[label] and not readers[leader_reader_index].is_alive() and finished is not None
                        and finished <= leader_reader_deadline):
                    leader_reader_index += 1
                    if leader_reader_index < len(readers):
                        leader_reader_deadline = min(leader_drain_until, now + 2)
                    continue
                if now >= leader_reader_deadline:
                    leader_reader_expired = True
                break
            if leader_reader_index == len(readers):
                break
        elif not any(reader.is_alive() for reader in readers):
            break
        # Cancellation during this existing drain window must not renew it
        # with a fresh eight-second cancellation grace period.
        if cancel_requested and not leader_cancel_signalled and not leader_kill_submitted:
            leader_cancel_signalled = True
            # SIGTERM can close the inherited pipes immediately. Record the
            # interrupted capture before signalling, not only on escalation.
            leader_drain_error = "output drain cancelled after leader exit"
            for label in log_errors:
                if not log_eof[label]:
                    log_errors[label] = log_errors[label] or leader_drain_error
            leader_group_signal, leader_group_signal_number = "submitted", int(signal.SIGTERM)
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                leader_group_signal = "already_absent"
            except Exception as cleanup:
                leader_group_signal = "failed"
                leader_cleanup_errors.append("signal: " + str(cleanup))
        if leader_reader_expired and not leader_kill_submitted:
            leader_kill_submitted = True
            leader_drain_error = leader_drain_error or "output drain deadline exceeded after leader exit"
            expired_label = ("stdout", "stderr")[leader_reader_index]
            log_errors[expired_label] = log_errors[expired_label] or leader_drain_error
            for label in log_errors:
                if not log_eof[label]:
                    log_errors[label] = log_errors[label] or leader_drain_error
            leader_group_signal, leader_group_signal_number = "submitted", int(signal.SIGKILL)
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                leader_group_signal = "already_absent"
            except Exception as cleanup:
                leader_group_signal = "failed"
                leader_cleanup_errors.append("signal: " + str(cleanup))
        if now >= leader_drain_until:
            # A late stderr timeout may leave no join time. Signal while the
            # original leader is still held, then report any undrained reader;
            # never grant another interval or claim cleanup completed.
            break
    elif stopping:
        if stop_deadline is None:
            stop_deadline = now + 8
            try: os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError: pass
        elif now >= stop_deadline and not kill_submitted:
            kill_submitted = True
            try: os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        if exited is not None and (all(log_eof.values()) or now >= stop_deadline):
            break
    time.sleep(.05)
engine_group_stopped, engine_group_error = False, None
if engine_scratch is not None:
    try:
        engine_group_stopped = stop_engine_group_before_reap(child)
    except Exception as exc:
        engine_group_error = type(exc).__name__ + ": " + str(exc)
try:
    # Every loop exit already observed the original leader's exit. Consume its
    # actual status once, without creating another child-wait interval.
    reap_original_child(child, 0)
except Exception as exc:
    # This is after the final reap boundary, unlike observer failures above.
    # A failed final wait grants no further signal or wait authority: ECHILD
    # may mean the original identity is already gone. Never rescue by old PGID.
    cleanup_errors = list(leader_cleanup_errors)
    # An existing leader drain deadline also bounds this error path, including
    # the zero remaining time after expiry; do not grant another two seconds.
    join_deadline = leader_drain_until if leader_drain_until is not None else time.monotonic() + 2
    for label, reader in zip(("stdout", "stderr"), readers):
        try:
            reader.join(timeout=max(0, join_deadline - time.monotonic()))
            if reader.is_alive():
                cleanup_errors.append(label + ": output reader did not stop")
        except Exception as cleanup:
            cleanup_errors.append(label + ": " + str(cleanup))
    if exit_queue is not None:
        try:
            exit_queue.close()
        except Exception as cleanup:
            cleanup_errors.append("observer close: " + str(cleanup))
    terminal = {
        "at_unix_ms": int(time.time() * 1000),
        "exit_code": 125,
        "supervisor_error": "final child wait failed after exit observation: " + type(exc).__name__ + ": " + str(exc),
        "supervisor_cleanup_errors": cleanup_errors,
        "effect_outcome": "unknown",
        "status_authoritative": False,
        "automatic_retry": False,
        "child_spawned": True,
        "child_pid": child.pid,
        "child_reaped": False,
        "child_exit_code": None,
        "output_complete": False,
        "output_durable": False,
        "log_truncated": log_truncated,
        "log_errors": log_errors,
        "log_bytes": log_bytes,
        "log_synced": {"stdout": False, "stderr": False},
        "cancelled": bool(cancel_requested),
        "timed_out": bool(timed_out),
    }
    if leader_drain_error is not None:
        terminal.update({
            "prior_output_drain_error": leader_drain_error,
            "child_group_signal": leader_group_signal,
            "child_group_signal_number": leader_group_signal_number,
        })
    try:
        publish_terminal(terminal)
    except Exception as publication_error:
        raise exc from publication_error
    raise SystemExit(125)
if exit_queue is not None: exit_queue.close()
rc = 124 if timed_out else child.returncode
log_synced = {"stdout": False, "stderr": False}
for label, reader, sink in zip(("stdout", "stderr"), readers, (out, err)):
    remaining = max(0, leader_drain_until - time.monotonic()) if leader_drain_until is not None else 2
    reader.join(timeout=remaining)
    if reader.is_alive():
        log_errors[label] = log_errors[label] or "output drain deadline exceeded"
        if leader_drain_error is not None:
            leader_cleanup_errors.append(label + ": output reader did not stop")
        continue
    try:
        # One barrier per completed stream, never per chunk. A durable exit
        # receipt must not precede the output bytes whose completion it claims.
        sink.flush()
        os.fsync(sink.fileno())
        log_synced[label] = True
    except Exception as exc:
        log_errors[label] = log_errors[label] or "sync: " + str(exc)
output_complete = leader_drain_error is None and all(log_eof.values()) and not any(log_errors.values()) and not any(log_truncated.values())
output_durable = output_complete and all(log_synced.values())
terminal = {
    "at_unix_ms": int(time.time() * 1000),
    "exit_code": int(rc),
    "cancelled": bool(cancel_requested),
    "timed_out": bool(timed_out),
    "log_truncated": log_truncated,
    "log_errors": log_errors,
    "log_bytes": log_bytes,
    "output_complete": output_complete,
    "output_durable": output_durable,
    "log_synced": log_synced,
}
if leader_drain_error is not None:
    # EOF after terminating an inherited writer cannot restore successful
    # capture or establish which external effects that writer performed.
    terminal.update({
        "exit_code": 125,
        "supervisor_error": leader_drain_error,
        "supervisor_cleanup_errors": leader_cleanup_errors,
        "effect_outcome": "unknown",
        "status_authoritative": False,
        "automatic_retry": False,
        "child_spawned": True,
        "child_pid": child.pid,
        "child_group_signal": leader_group_signal,
        "child_group_signal_number": leader_group_signal_number,
        "child_reaped": True,
        "child_exit_code": child.returncode,
    })
if engine_scratch is not None:
    # The actual waitpid above consumed the retained original child only after
    # its complete group was observed stopped. Unknown paths never reach here.
    terminal["scratch_cleanup"] = finish_engine_scratch(engine_group_stopped, True, engine_group_error)
if req.get("hia_worker_terminal") is not None and leader_drain_error is None and rc != 0:
    try:
        terminal = hia_original_terminal.retain_supervisor(req["hia_worker_terminal"],
            terminal, child, time.monotonic() + req["hia_worker_terminal"]["timeout_seconds"])
    except Exception:
        terminal["hia_terminal_custody"] = "HOLD"
publish_terminal(terminal)
supervisor_rc = 125 if leader_drain_error is not None else rc if output_durable or rc != 0 else 74
if req.get("hia_worker_terminal") is not None and "hia_terminal" in terminal and rc != 0:
    try:
        if hia_original_terminal.retention_decision(req["hia_worker_terminal"],
                time.monotonic() + req["hia_worker_terminal"]["timeout_seconds"]):
            supervisor_rc = 0
    except Exception:
        pass
raise SystemExit(int(supervisor_rc) if 0 <= int(supervisor_rc) <= 255 else 1)
'''
runner_path = job / "runner.py"
if hia_original_terminal is not None:
    import base64, zlib
    encoded = base64.b64encode(zlib.compress(json.dumps(HIA_TERMINAL_SOURCES,
        sort_keys=True, separators=(",", ":")).encode(), 9)).decode()
    prefix = ("import base64,zlib,json,types,sys\nsys.dont_write_bytecode=True\n"
        "HIA_TERMINAL_SOURCES=json.loads(zlib.decompress(base64.b64decode(" + repr(encoded) + ")))\n"
        "hia_original_terminal=types.ModuleType('_hia_original_terminal')\n"
        "exec(compile(HIA_TERMINAL_SOURCES['custody'],'<compiled-runtime:custody>',"
        "'exec',dont_inherit=True,optimize=0),hia_original_terminal.__dict__)\n"
        "hia_original_terminal.setup(HIA_TERMINAL_SOURCES)\n")
    runner = prefix + runner
if req.get("hia_worker_release") is not None:
    runner = HIA_WORKER_ENTRY_SOURCE + "\n" + HIA_WORKER_TERMINAL_SOURCE + "\n" + runner
runner = REMOTE_DIRECTORY_SOURCE + "\n" + runner
runner_argument = inline_runner_argument(runner)
stage_file("runner.py", runner.encode("utf-8"), 0o700)
info = os.fstat(_hepta_directory_pins[-1])
binding = json.dumps({"device":info.st_dev,"inode":info.st_ino,"job_id":req["job_id"],"launch_nonce":req["launch_nonce"],"request_fingerprint":req["request_fingerprint"]}, sort_keys=True)
uid = os.getuid()
env = os.environ.copy()
env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
cmd = [
    "systemd-run", "--user", "--quiet", "--collect",
    "--unit", req["unit"],
    "--property", "KillMode=control-group",
    "--property", "TimeoutStopSec=10s",
    "--property", f"Description=Hepta Runtime job {req['job_id']} {req['launch_nonce']}",
]
if req.get("hia_worker_release") is not None:
    cmd += ["--property", "RemainAfterExit=yes", "--property", "Restart=no",
            "--property", "ProtectControlGroups=yes", "--property", "NoNewPrivileges=yes",
            "--property", "Delegate=no"]
if req.get("cpu_quota_percent"):
    cmd += ["--property", f"CPUQuota={int(req['cpu_quota_percent'])}%"]
if req.get("memory_max_bytes"):
    cmd += ["--property", f"MemoryMax={int(req['memory_max_bytes'])}"]
if req.get("nice"):
    cmd += ["--property", f"Nice={int(req['nice'])}"]
if req.get("execution_mode", "isolated") != "operator":
    cmd += ["--property", "NoNewPrivileges=yes", "--property", "RestrictSUIDSGID=yes"]
if not req.get("allow_job_network", False):
    cmd += ["--property", "PrivateNetwork=yes", "--property", "RestrictAddressFamilies=AF_UNIX AF_NETLINK"]
# Execute the trusted source inline. A renamed shared ancestor must never
# redirect the interpreter into an unverified replacement runner.py.
cmd += ["--", sys.executable, "-I", "-S", "-c", runner_argument, req["job_dir"], binding, "systemd"]
if req.get("platform", "linux") == "linux" and shutil.which("systemd-run"):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
else:
    result = subprocess.CompletedProcess(cmd, 127, "", "systemd user units unavailable on this platform")
if result.returncode == 0:
    launch = {"backend": "systemd", "unit": req["unit"], "launcher_pid": None}
else:
    if req.get("hia_worker_release") is not None or not req.get("allow_detached_fallback", False):
        atomic("launch.json", {
            "backend": "launch_failed",
            "unit": req["unit"],
            "systemd_error": result.stderr.strip(),
        })
        print(result.stderr.strip(), file=sys.stderr)
        raise SystemExit(result.returncode or 1)
    if req.get("cpu_quota_percent") or req.get("memory_max_bytes"):
        raise SystemExit("detached backend cannot enforce requested CPU/memory limits")
    process = subprocess.Popen(
        [sys.executable, "-I", "-S", "-c", runner_argument, req["job_dir"], binding, "detached"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
        env=env,
    )
    launch = {
        "backend": "detached",
        "unit": req["unit"],
        "launcher_pid": process.pid,
        "systemd_error": result.stderr.strip(),
    }
atomic("launch.json", launch)
print(json.dumps({"ok": True, **launch}, sort_keys=True))
