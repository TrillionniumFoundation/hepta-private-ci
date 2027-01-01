"""One owned child; atomic wait4 observation and signal-masked final cleanup."""
import argparse
import ctypes
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import types

PROFILES = {"generic": {"cpu": (20, 25), "wall": 60},
            "actual": {"cpu": (90, 100), "wall": 140}}


def bootstrap(path, sha, name):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        raw = os.read(fd, 65537)
    finally:
        os.close(fd)
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("BOOTSTRAP_PIN_" + name)
    module = types.ModuleType(name)
    module.__file__ = path
    sys.modules[name] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    return module


def timeout_signal(_number, _frame):
    raise TimeoutError("OUTER_WALL_DEADLINE")


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    for name in ("helper", "helper-sha256", "cleanup", "cleanup-sha256",
                 "config", "config-sha256", "runner-sha256", "output", "run-id"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if not 1 <= len(args.run_id) <= 128 or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for c in args.run_id):
        raise ValueError("RUN_ID_FORMAT")
    io = bootstrap(args.helper, args.helper_sha256, "pft_owned_io")
    cleanup = bootstrap(args.cleanup, args.cleanup_sha256, "pft_owned_cleanup")
    directory = io.make_output(args.output, args.run_id)
    files = {}
    result = {"schema": "pft.owned-child-once.v1", "run_id": args.run_id,
              "launcher_pid": os.getpid(), "status": "STARTED",
              "launch_attempts": 0, "launch_returns": 0,
              "child_terminal_received": False, "source_bookends_verified": False,
              "wait4_poll_attempts": 0, "wait4_poll_returns": 0,
              "mathematical_conclusion": "NOT_INFERRED_FROM_PROCESS_EXIT"}
    process = None
    stdout_fd = stderr_fd = None
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_scope_start = time.monotonic()

    def take(label, path, sha, cap=65536):
        raw, identity = io.read_pinned(path, sha, cap)
        files[label] = {"path": path, "sha256": sha, "cap": cap, "identity": identity}
        return raw

    try:
        io.put_once(directory, "STARTED.json", io.encode(result))
        take("helper", args.helper, args.helper_sha256)
        take("cleanup", args.cleanup, args.cleanup_sha256)
        take("runner", os.path.abspath(__file__), args.runner_sha256)
        config_raw = take("config", args.config, args.config_sha256, 32768)
        def pairs(items):
            out = {}
            for key, value in items:
                if key in out:
                    raise ValueError("DUPLICATE_CONFIG_KEY")
                out[key] = value
            return out
        config = json.loads(config_raw, object_pairs_hook=pairs)
        if (type(config) is not dict or set(config) != {
                "schema", "profile", "worker", "arguments"} or
                config["schema"] != "pft.owned-child-command.v1" or
                config["profile"] not in PROFILES):
            raise ValueError("CONFIG_CONTRACT")
        worker = config["worker"]
        if type(worker) is not dict or set(worker) != {"path", "sha256"}:
            raise ValueError("WORKER_FIELDS")
        take("worker", worker["path"], worker["sha256"])
        argv_tail = config["arguments"]
        if (type(argv_tail) is not list or len(argv_tail) > 80 or
                not all(type(a) is str and 0 < len(a) <= 8192 and "\x00" not in a
                        for a in argv_tail)):
            raise ValueError("ARGV_BOUND")
        profile = PROFILES[config["profile"]]
        available = sorted(os.sched_getaffinity(0))
        if not available:
            raise ValueError("EMPTY_AFFINITY")
        cpu = available[0]
        expected_parent = os.getpid()
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                              ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        requested = {resource.RLIMIT_CPU: profile["cpu"],
                     resource.RLIMIT_AS: (256 * 1024 * 1024,) * 2,
                     resource.RLIMIT_FSIZE: (4 * 1024 * 1024,) * 2,
                     resource.RLIMIT_NOFILE: (64, 64), resource.RLIMIT_CORE: (0, 0)}
        wanted = {}
        for key, values in requested.items():
            old = resource.getrlimit(key)
            wanted[key] = tuple(v if o == resource.RLIM_INFINITY else min(v, o)
                                for v, o in zip(values, old, strict=True))

        def child_setup():
            if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
                raise OSError(ctypes.get_errno(), "PR_SET_PDEATHSIG")
            if os.getppid() != expected_parent:
                os._exit(125)
            os.umask(0o077)
            for key, values in wanted.items():
                resource.setrlimit(key, values)
                if resource.getrlimit(key) != values:
                    os._exit(125)
            os.sched_setaffinity(0, {cpu})
            current_nice = os.getpriority(os.PRIO_PROCESS, 0)
            if current_nice < 15:
                os.nice(15 - current_nice)
            if (os.sched_getaffinity(0) != {cpu} or
                    os.getpriority(os.PRIO_PROCESS, 0) < 15):
                os._exit(125)

        stdout_fd = os.open("STDOUT.txt", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                            | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=directory)
        stderr_fd = os.open("STDERR.txt", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                            | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=directory)
        command = [sys.executable, "-I", "-B", "-u", worker["path"], *argv_tail]
        env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
               "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
               "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1"}
        result["dispatch"] = {"argv": command, "profile": config["profile"],
                              "outer_wall_seconds": profile["wall"], "single_cpu": cpu,
                              "preexec_rlimits": {str(k): list(v) for k, v in wanted.items()},
                              "nice_minimum": 15, "parent_death_signal": int(signal.SIGKILL),
                              "fresh_process_session": True, "shell": False,
                              "inherited_environment": False}
        io.put_once(directory, "DISPATCH.json", io.encode(result["dispatch"]))
        signal.signal(signal.SIGALRM, timeout_signal)
        signal.alarm(profile["wall"])
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        child_scope_start = time.monotonic()
        result["launch_attempts"] += 1
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout_fd,
                                   stderr=stderr_fd, env=env, close_fds=True,
                                   start_new_session=True, preexec_fn=child_setup)
        result["launch_returns"] += 1
        result["child_pid"] = process.pid
        io.put_once(directory, "CHILD_PID.json", io.encode({"child_pid": process.pid,
                    "launcher_pid": os.getpid(), "run_id": args.run_id}))
        deadline = child_scope_start + profile["wall"]
        poll_cap = profile["wall"] * 50 + 100
        while time.monotonic() < deadline and result["wait4_poll_attempts"] < poll_cap:
            previous_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM, signal.SIGINT})
            try:
                result["wait4_poll_attempts"] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                result["wait4_poll_returns"] += 1
                terminal = cleanup.observe_terminal(process, result, waited, "normal_bounded_wait4")
            finally:
                signal.pthread_sigmask(signal.SIG_SETMASK, previous_mask)
            if terminal:
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        if not result["child_terminal_received"]:
            raise TimeoutError("OUTER_TERMINAL_DEADLINE")
        result["status"] = "CHILD_EXITED" if result["child_exit_code"] == 0 else "CHILD_FAILED"
    except BaseException as error:
        result["status"] = "LAUNCH_OR_WAIT_FAILED"
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    finally:
        cleanup_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM, signal.SIGINT})
        signal.alarm(0)
        try:
            cleanup.cleanup_child(process, result)
            usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
            cleanup.finalize_cost(process, result, usage_before, usage_after,
                                  time.monotonic() - child_scope_start)
            if result["launch_attempts"] and process is None:
                result.update(status="UNKNOWN_LAUNCH_NO_OWNED_HANDLE", terminal_unknown=True,
                              complete_child_cost_available=False, whole_child_tree_cpu_seconds=None,
                              waited_process_peak_rss_kib=None)
            for fd in (stdout_fd, stderr_fd):
                if fd is not None:
                    os.fsync(fd)
                    os.close(fd)
            try:
                for label, item in files.items():
                    _raw, identity = io.read_pinned(item["path"], item["sha256"], item["cap"])
                    if identity != item["identity"]:
                        raise ValueError("BOOKEND_IDENTITY_CHANGED_" + label)
                result["source_bookends_verified"] = len(files) == 5
            except Exception as error:
                result["status"] = "SOURCE_BOOKEND_FAILED"
                result["bookend_error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
            result["pinned_files"] = files
            result["launcher_wall_to_result_assembly_seconds"] = time.monotonic() - start
            result["final_launcher_write_and_exit_excluded"] = True
            try:
                io.put_once(directory, "OWNED_CHILD_RESULT.json", io.encode(result))
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, cleanup_mask)
    print(json.dumps({"run_id": args.run_id, "status": result["status"],
                      "child_terminal_received": result["child_terminal_received"],
                      "complete_child_cost_available": result["complete_child_cost_available"]},
                     sort_keys=True))
    return 0 if (result["status"] == "CHILD_EXITED" and result["source_bookends_verified"]
                 and result["complete_child_cost_available"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
