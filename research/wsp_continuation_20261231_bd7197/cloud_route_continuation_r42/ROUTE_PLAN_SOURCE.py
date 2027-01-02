"""Original-identity metadata: call installed dispatch_plan exactly once; never main."""
import hashlib, importlib.util, json, os, pathlib, pwd, re, resource, signal, stat, sys, time, traceback

KEY = "wsp-bd719729-ewma-original-route-plan-observer-v1"
TOP = "/home/qian-qi/.hepta-colab-releases/scoped-artifact-bytes-h8-282018-v2/scoped_artifact_dispatcher.py"
MAP = "/home/qian-qi/.config/hepta-colab/release-map.json"
WRAPPER = "/home/qian-qi/.local/bin/hepta-colab-account"
PYTHON = "/usr/bin/python3.14"
PINS = {
    TOP: ("f8f013fa98293961d15dc20fbd9793f8b1dce0922a4bf621b1ebfc7746466a85", 65536),
    MAP: ("16a018d9d102060a60e89f18d3b68315778d1d86cca9d40d9bee7176b0cab9d9", 262144),
    WRAPPER: ("a8992a1de86a90fd5d19f1eb78f6113a23044b92d30fbaf61851ba132cba75eb", 16384),
    PYTHON: ("52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41", 33554432),
}
ARGV = ("tomas", "--provision-key", "hc-e02ac717f81280f73a7e2c845b31961e5177fcd6",
        "run", "status", "--job-id", "9d599ea5-e960-48d2-8b46-53256978143f")
DISPATCH_CODES = frozenset(["DISPATCH_ACCOUNT_STATE_AMBIGUOUS","DISPATCH_ACCOUNT_UNKNOWN","DISPATCH_ARGUMENTS_INVALID","DISPATCH_COMMAND_UNSUPPORTED","DISPATCH_CONFIG_AMBIGUOUS","DISPATCH_CONFIG_INVALID","DISPATCH_CONTROL_BINDING_INVALID","DISPATCH_CONTROL_CLOSURE_INVALID","DISPATCH_CONTROL_DIRECTORY_AMBIGUOUS","DISPATCH_FILE_CHANGED","DISPATCH_FILE_TOO_LARGE","DISPATCH_FILE_UNSAFE","DISPATCH_IDENTITY_AMBIGUOUS","DISPATCH_IDENTITY_INVALID","DISPATCH_INTERPRETER_HASH_MISMATCH","DISPATCH_INTERPRETER_UNSAFE","DISPATCH_JOB_NOT_FOUND","DISPATCH_LEDGER_AMBIGUOUS","DISPATCH_LEDGER_CHANGED","DISPATCH_LEDGER_INVALID","DISPATCH_LEDGER_MISSING","DISPATCH_LOCAL_EVIDENCE_UNAVAILABLE","DISPATCH_NEW_SCIENCE_BINDING_INVALID","DISPATCH_NEW_SCIENCE_CLOSURE_INVALID","DISPATCH_NEW_SCIENCE_DIRECTORY_AMBIGUOUS","DISPATCH_NEW_SCIENCE_ENVELOPE_INVALID","DISPATCH_NEW_SCIENCE_SCOPE_INVALID","DISPATCH_OBSERVATION_BINDING_INVALID","DISPATCH_OBSERVATION_CLOSURE_INVALID","DISPATCH_OBSERVATION_DIRECTORY_AMBIGUOUS","DISPATCH_OBSERVATION_ENVELOPE_INVALID","DISPATCH_OBSERVATION_SCOPE_INVALID","DISPATCH_PATH_UNSAFE","DISPATCH_RELEASE_HASH_MISMATCH","DISPATCH_RELEASE_INVALID","DISPATCH_RELEASE_MAP_AMBIGUOUS","DISPATCH_RELEASE_MAP_INVALID","DISPATCH_RELEASE_UNMANIFESTED_CODE","DISPATCH_ROUTING_ENVELOPE_INVALID","DISPATCH_RUNNER_UNKNOWN"])
START = time.monotonic()
phase = "start"
counts = {"dispatch_plan_entered": 0, "dispatch_plan_returned": 0,
          "main_calls": 0, "provider_calls": 0, "child_processes": 0,
          "scientific_calls": 0, "blocked_audit_events": 0}

class ObserverLimit(Exception):
    pass

def alarm(signum, frame):
    raise ObserverLimit("OBSERVER_WALL_OR_CPU_LIMIT")

def guard(event, args):
    blocked = (event.startswith("socket.") or event in {
        "subprocess.Popen", "os.exec", "os.posix_spawn", "os.system",
        "os.fork", "os.forkpty", "os.remove", "os.rename", "os.rmdir",
        "os.mkdir", "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate",
    })
    if event == "open":
        mode, flags = args[1], args[2]
        blocked = blocked or (isinstance(mode, str) and any(x in mode for x in "wax+"))
        blocked = blocked or (isinstance(flags, int) and bool(flags & (
            os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)))
    if blocked:
        counts["blocked_audit_events"] += 1
        raise PermissionError("OBSERVER_FORBIDDEN_EFFECT")

def read_pin(path, expected, cap):
    p = pathlib.Path(path)
    if not p.is_absolute() or any(x in (".", "..") for x in p.parts):
        raise ValueError("OBSERVER_PATH")
    if str(p.resolve(strict=True)) != str(p):
        raise ValueError("OBSERVER_CANONICAL_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= cap:
            raise ValueError("OBSERVER_FILE_BOUND")
        chunks, total = [], 0
        while True:
            block = os.read(fd, min(131072, cap + 1 - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            if total > cap:
                raise ValueError("OBSERVER_FILE_BOUND")
        raw = b"".join(chunks)
        after = os.fstat(fd)
        end = os.stat(path, follow_symlinks=False)
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if identity(before) != identity(after) or identity(after) != identity(end):
            raise ValueError("OBSERVER_FILE_CHANGED")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("OBSERVER_FILE_HASH")
        return raw, {"path": path, "bytes": len(raw), "sha256": expected,
                     "device": before.st_dev, "inode": before.st_ino,
                     "mtime_ns": before.st_mtime_ns, "ctime_ns": before.st_ctime_ns}
    finally:
        os.close(fd)

def failure(exc):
    cls = type(exc).__name__
    arg0 = exc.args[0] if exc.args else None
    code = arg0 if cls == "DispatchError" and type(arg0) is str and arg0 in DISPATCH_CODES else None
    frames = []
    for item in traceback.extract_tb(exc.__traceback__):
        base = pathlib.Path(item.filename).name
        if re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", base) and re.fullmatch(r"[A-Za-z0-9_<>]{1,100}", item.name):
            frames.append({"source_basename": base, "function": item.name, "line": item.lineno})
    return {"error_class": cls if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,100}", cls) else "OTHER",
            "whitelisted_dispatch_code": code, "raw_message_withheld": True,
            "stack_locations_without_values": frames[-20:]}

def main():
    global phase
    result = {"schema": "hepta.original-cloud-route-plan-observer.v1", "execution_id": KEY,
              "scope": "installed_dispatch_plan_only", "original_argv": list(ARGV),
              "original_cloud_state_not_reconciled": True,
              "sqlite_mode_note": "Original dispatcher read-only ledger access is retained; normal SQLite WAL/SHM coordination may occur. No immutable/nolock/copy.",
              "source_tree_reviewed_by_root": "a6e49869e7169ad6adee9b17f8bd9c51039a93f6",
              "map_observation_branch_excluded_for_this_identity": True,
              "scientific_execution_admitted": False, "pins_before": [], "pins_after": []}
    exit_code = 1
    try:
        phase = "resource_limits"
        if hasattr(os, "sched_getaffinity"):
            allowed = os.sched_getaffinity(0)
            if not allowed:
                raise ValueError("OBSERVER_AFFINITY")
            os.sched_setaffinity(0, {min(allowed)})
        os.nice(15)
        resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
        resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
        signal.signal(signal.SIGALRM, alarm)
        signal.signal(signal.SIGXCPU, alarm)
        signal.setitimer(signal.ITIMER_REAL, 58.0)
        sys.dont_write_bytecode = True
        sys.addaudithook(guard)
        phase = "pin_before"
        top_bytes = None
        for path, (expected, cap) in PINS.items():
            raw, desc = read_pin(path, expected, cap)
            result["pins_before"].append(desc)
            if path == TOP:
                top_bytes = raw
        if pathlib.Path(sys.executable).resolve(strict=True) != pathlib.Path(PYTHON):
            raise ValueError("OBSERVER_EXECUTABLE")
        if pwd.getpwuid(os.geteuid()).pw_dir != "/home/qian-qi":
            raise ValueError("OBSERVER_ACCOUNT_HOME")
        result["python_version"] = sys.version
        result["python_executable"] = sys.executable
        phase = "load_pinned_top_definitions"
        name = "_wsp_original_route_plan_observer_top"
        spec = importlib.util.spec_from_file_location(name, TOP)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        exec(compile(top_bytes, TOP, "exec", dont_inherit=True), module.__dict__)
        phase = "original_dispatch_plan"
        counts["dispatch_plan_entered"] = 1
        try:
            plan = module.dispatch_plan(ARGV)
            counts["dispatch_plan_returned"] = 1
            result["plan"] = {"accepted": True, "release": plan.release, "reason": plan.reason,
                              "command": list(plan.command), "home": plan.home,
                              "executed": False, "environment_method_called": False}
        except ObserverLimit:
            raise
        except Exception as exc:
            if counts["blocked_audit_events"]:
                raise
            result["plan"] = {"accepted": False, "exception": failure(exc), "executed": False}
        phase = "pin_after"
        for path, (expected, cap) in PINS.items():
            _, desc = read_pin(path, expected, cap)
            result["pins_after"].append(desc)
        result["pin_identity_equal"] = result["pins_before"] == result["pins_after"]
        if not result["pin_identity_equal"]:
            raise ValueError("OBSERVER_PIN_CHANGED")
        if time.monotonic() - START >= 58.0:
            raise ObserverLimit("OBSERVER_WALL_OR_CPU_LIMIT")
        result["metadata_observation_completed"] = True
        exit_code = 0
    except BaseException as exc:
        result["metadata_observation_completed"] = False
        result["failure_phase"] = phase
        result["failure"] = failure(exc)
        safe = {"OBSERVER_PATH", "OBSERVER_CANONICAL_PATH", "OBSERVER_FILE_BOUND",
                "OBSERVER_FILE_CHANGED", "OBSERVER_FILE_HASH", "OBSERVER_AFFINITY",
                "OBSERVER_EXECUTABLE", "OBSERVER_ACCOUNT_HOME", "OBSERVER_PIN_CHANGED",
                "OBSERVER_WALL_OR_CPU_LIMIT", "OBSERVER_FORBIDDEN_EFFECT"}
        arg0 = exc.args[0] if exc.args else None
        result["failure"]["internal_code"] = arg0 if type(arg0) is str and arg0 in safe else None
    result["counts"] = counts
    result["elapsed_before_stdout_seconds"] = time.monotonic() - START
    result["intended_exit_code"] = exit_code
    phase = "emit"
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if len(raw) > 65536:
        raise ValueError("OBSERVER_OUTPUT_BOUND")
    view = memoryview(raw)
    while view:
        written = os.write(1, view)
        if written <= 0:
            raise OSError("stdout write failed")
        view = view[written:]
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
