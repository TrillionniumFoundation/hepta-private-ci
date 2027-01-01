"""Bounded custody wrapper for one frozen standard-library math qualification."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import stat
import subprocess
import time
import traceback

START = time.monotonic()
ROOT = None
CHILD = None
SIGNAL = None
EVENTS = []
MAX_BYTES = 2 * 1024 ** 2
WALL = 140.0
EXPECTED_BINARY_SIZE = 7477160
EXPECTED_BINARY_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
REJECTIONS = ["horizon_65", "shape_zero", "shape_bool", "observation_zero",
              "observation_bool", "wrong_identity", "bad_shape", "nonfinite_mass",
              "cursor_65", "exhausted_declared_horizon"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path, data):
    raw = data if isinstance(data, bytes) else (
        json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def on_signal(number, _frame):
    global SIGNAL
    SIGNAL = number


def inventory(root):
    result = []
    directories = 0
    for folder, subs, names in os.walk(root, followlinks=False):
        directories += 1
        if directories > 8:
            raise RuntimeError("directory count budget")
        for name in subs:
            if (Path(folder) / name).is_symlink():
                raise RuntimeError("symlink directory is outside this capsule")
        for name in names:
            path = Path(folder) / name
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise RuntimeError("nonregular capsule file")
            result.append((str(path.relative_to(root)), info.st_size))
            if len(result) > 32:
                raise RuntimeError("file count budget")
    if sum(size for _, size in result) > MAX_BYTES:
        raise RuntimeError("total capsule output budget")
    return sorted(result)


def guard():
    if SIGNAL is not None:
        raise InterruptedError("wrapper received signal " + str(SIGNAL))
    if time.monotonic() - START >= WALL:
        raise TimeoutError("wrapper custody wall budget")
    if ROOT is not None:
        inventory(ROOT)


def require_source(source, entries):
    expected = {entry["name"] for entry in entries}
    if {path.name for path in source.iterdir()} != expected:
        raise RuntimeError("source directory membership changed")
    checked = []
    for entry in entries:
        path = source / entry["name"]
        if not stat.S_ISREG(path.lstat().st_mode):
            raise RuntimeError("source is not a regular file")
        raw = path.read_bytes()
        if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
            raise RuntimeError("source byte identity changed")
        checked.append(dict(name=entry["name"], bytes=len(raw), sha256=digest(raw)))
    return checked


def finish_child():
    """Only the known no-spawn child; no numeric process-group signalling."""
    if CHILD is None:
        return dict(started=False, stopped=True, exit_code=None)
    steps = []
    try:
        code = CHILD.poll()
        if code is None:
            CHILD.terminate()
            steps.append("terminate")
            try:
                code = CHILD.wait(timeout=2)
            except subprocess.TimeoutExpired:
                CHILD.kill()
                steps.append("kill")
                code = CHILD.wait(timeout=2)
        return dict(started=True, stopped=True, exit_code=code, actions=steps)
    except BaseException as error:
        return dict(started=True, stopped=False, exit_code=CHILD.returncode,
                    actions=steps, error=type(error).__name__ + ": " + str(error))


def require_limit(kind, required, name):
    soft, hard = resource.getrlimit(kind)
    if hard != resource.RLIM_INFINITY and hard < required:
        raise RuntimeError(name + " inherited hard limit is insufficient")
    return dict(soft=soft, hard=hard)


def verify_result(result):
    expected = dict(cases_count=765, enumeration_forward_step_calls=5379,
                    total_forward_step_calls_entered=5383,
                    total_forward_step_calls_completed=5380,
                    rejected_forward_step_calls=3,
                    enumerated_hidden_path_weights=196602,
                    models_trained=0, fresh_observations_generated=0,
                    provider_jobs=0, native_calls=0)
    if result.get("schema") != "hepta.continuous-count-bayes.qualification.v1":
        raise AssertionError("result schema")
    for key, value in expected.items():
        if type(result.get(key)) is not int or result[key] != value:
            raise AssertionError(("saved result count", key))
    if result.get("owner_authorization_proved") is not False:
        raise AssertionError("owner claim")
    if result.get("tolerance") != 2e-12 or result.get("rejected_inputs") != REJECTIONS:
        raise AssertionError("frozen tolerance/rejection list")
    cases = result.get("cases")
    if type(cases) is not list or len(cases) != 765:
        raise AssertionError("complete saved case set required")
    index = comparisons = weights = steps = 0
    largest = 0.0
    for shapes in ([1, 1, 1, 1], [2, 1, 1, 3], [2, 2, 2, 2]):
        for length in range(8):
            for bits in range(1 << length):
                row = cases[index]
                observations = [1 if bits & (1 << (length - j - 1)) else -1
                                for j in range(length)]
                count = 10 if length == 0 else 8 + 2 * length * (length + 1)
                paths = 2 if length == 0 else 3 * (1 << length)
                if row.get("shapes") != shapes or row.get("observations") != observations:
                    raise AssertionError(("saved case identity", index))
                if type(row.get("scalar_comparisons")) is not int or row["scalar_comparisons"] != count:
                    raise AssertionError(("comparison count", index))
                if type(row.get("hidden_path_weights")) is not int or row["hidden_path_weights"] != paths:
                    raise AssertionError(("path count", index))
                error = row.get("max_absolute_error")
                if type(error) is not float or not math.isfinite(error) or not 0 <= error <= 2e-12:
                    raise AssertionError(("finite saved comparison", index))
                largest = max(largest, error)
                comparisons += count
                weights += paths
                steps += length + 1
                index += 1
    if (index, comparisons, weights, steps) != (765, 73686, 196602, 5379):
        raise AssertionError("independent case aggregation")
    if type(result.get("max_absolute_error")) is not float or result["max_absolute_error"] != largest:
        raise AssertionError("saved maximum differs")
    elapsed = result.get("elapsed_before_result_write_seconds")
    if type(elapsed) is not float or not math.isfinite(elapsed) or not 0 <= elapsed < 120:
        raise AssertionError("child recorded timing")
    return dict(cases=index, scalar_comparisons=comparisons,
                hidden_path_weights=weights, enumeration_forward_steps=steps,
                maximum_absolute_error=largest, original_model_calls=0,
                new_random_observations=0, native_calls=0)


def main():
    global ROOT, CHILD
    if len(sys.argv) != 4:
        raise ValueError("root, payload SHA256, protocol SHA256 required")
    supplied_root = Path(sys.argv[1])
    if not supplied_root.is_absolute() or supplied_root.name in ("", ".", ".."):
        raise ValueError("absolute create-only root required")
    if supplied_root.parent.resolve() != supplied_root.parent:
        raise ValueError("root parent must already be canonical")
    if supplied_root.exists() or supplied_root.is_symlink():
        raise FileExistsError("original attempt directory already exists")
    binary = Path(sys.executable).resolve()
    binary_bytes = binary.read_bytes()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("frozen Linux x86_64 runtime required")
    if tuple(sys.version_info[:3]) != (3, 14, 4):
        raise RuntimeError("frozen Python version differs")
    if len(binary_bytes) != EXPECTED_BINARY_SIZE or digest(binary_bytes) != EXPECTED_BINARY_SHA:
        raise RuntimeError("frozen interpreter bytes differ")
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise RuntimeError("isolated no-site no-bytecode interpreter required")
    available = shutil.disk_usage(supplied_root.parent).free
    if available < 64 * 1024 ** 2:
        raise RuntimeError("minimum free disk precondition")
    inherited = dict(
        cpu=require_limit(resource.RLIMIT_CPU, 105, "CPU"),
        address_space=require_limit(resource.RLIMIT_AS, 768 * 1024 ** 2, "address space"),
        file_size=require_limit(resource.RLIMIT_FSIZE, MAX_BYTES, "file size"))
    resource.setrlimit(resource.RLIMIT_AS, (768 * 1024 ** 2, 768 * 1024 ** 2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    raw = sys.stdin.buffer.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024 or digest(raw) != sys.argv[2]:
        raise RuntimeError("frozen payload bytes differ")
    payload = json.loads(raw)
    protocol_raw = payload["protocol_text"].encode()
    if digest(protocol_raw) != sys.argv[3]:
        raise RuntimeError("frozen protocol bytes differ")
    protocol = json.loads(protocol_raw)
    if protocol["stage"] != "small_math_qualification" or protocol["execution_authorized"] is not True:
        raise RuntimeError("frozen child protocol required")
    names = ["continuous_count.py", "path_oracle.py", "qualify_reference.py"]
    if [item["name"] for item in protocol["sources"]] != names or sorted(payload["sources"]) != sorted(names):
        raise RuntimeError("exact three-source capsule required")
    guard()
    supplied_root.mkdir()
    ROOT = supplied_root
    source = ROOT / "source"
    source.mkdir()
    for name in names:
        content = payload["sources"][name].encode()
        write_new(source / name, content)
        (source / name).chmod(0o444)
    before = require_source(source, protocol["sources"])
    source.chmod(0o555)
    write_new(ROOT / "PROTOCOL.json", protocol_raw)
    write_new(ROOT / "PAYLOAD.json", raw)
    write_new(ROOT / "RUNTIME.json", dict(
        platform=platform.platform(), python=sys.version, executable_sha256=digest(binary_bytes),
        executable_bytes=len(binary_bytes), inherited_limits=inherited,
        free_bytes_at_preflight=available, source_before=before,
        child_process_contract="one fixed stdlib Python child; candidate does not spawn",
        child_inherits_supervisor_process_group=True,
        qualification_scope="short exact enumeration / F64 comparison, no stochastic data"))
    bootstrap = ("import runpy,sys;sys.dont_write_bytecode=True;"
                 "sys.path.insert(0,sys.argv.pop(1));"
                 "entry=sys.argv.pop(1);sys.argv[0]=entry;"
                 "runpy.run_path(entry,run_name='__main__')")
    argv = [str(binary), "-I", "-S", "-B", "-c", bootstrap, str(source),
            str(source / "qualify_reference.py"), "--output", str(ROOT / "result"),
            "--protocol", str(ROOT / "PROTOCOL.json")]
    write_new(ROOT / "CHILD_REQUEST.json", dict(argv=argv, cwd=str(ROOT),
              stdout="child.stdout", stderr="child.stderr",
              start_new_session=False, automatic_retries=0))
    guard()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    child_started = time.monotonic()
    with (ROOT / "child.stdout").open("xb") as out, (ROOT / "child.stderr").open("xb") as err:
        CHILD = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=err, start_new_session=False)
        # The child retains the inherited CPU hard limit; its own frozen entry
        # sets 100/105. Lower only this wrapper after the child has been spawned.
        resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
        EVENTS.append(dict(event="child_started", pid=CHILD.pid,
                           elapsed_seconds=time.monotonic() - START))
        while CHILD.poll() is None:
            guard()
            time.sleep(0.05)
        code = CHILD.returncode
        out.flush()
        err.flush()
        os.fsync(out.fileno())
        os.fsync(err.fileno())
    guard()
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    write_new(ROOT / "CHILD_TERMINAL.json", dict(
        exit_code=code, elapsed_until_reap_seconds=time.monotonic() - child_started,
        user_cpu_seconds=usage_after.ru_utime - usage_before.ru_utime,
        system_cpu_seconds=usage_after.ru_stime - usage_before.ru_stime,
        linux_child_peak_rss_kib=usage_after.ru_maxrss,
        complete_stdout=True, complete_stderr=True))
    if code != 0:
        raise RuntimeError("qualification child failed: " + str(code))
    if (ROOT / "result" / "FAILURE.txt").exists():
        raise RuntimeError("child failure artifact is present")
    if (ROOT / "result" / "PROTOCOL.json").read_bytes() != protocol_raw:
        raise RuntimeError("child saved protocol differs")
    result_raw = (ROOT / "result" / "RESULT.json").read_bytes()
    verified = verify_result(json.loads(result_raw))
    after = require_source(source, protocol["sources"])
    if after != before:
        raise RuntimeError("source changed")
    verified["result_bytes"] = len(result_raw)
    verified["result_sha256"] = digest(result_raw)
    write_new(ROOT / "SAVED_RESULT_VERIFICATION.json", verified)
    guard()
    write_new(ROOT / "OUTER_TERMINAL.json", dict(
        accepted=True, child_exit_code=code, source_unchanged=True,
        exact_payload_sha256=digest(raw), exact_protocol_sha256=digest(protocol_raw),
        elapsed_before_terminal_write_seconds=time.monotonic() - START,
        files_before_terminal_write=inventory(ROOT),
        required_authoritative_supervisor_exit_code=0,
        zero_model_training=True, zero_new_random_data=True, zero_native_calls=True))
    # A success file alone is not acceptance: preserve any tail failure and
    # require the authoritative outer exit 0 after this post-custody guard.
    guard()
    print(json.dumps(dict(accepted=True, cases=765, scalar_comparisons=73686,
                          result_sha256=verified["result_sha256"])), flush=True)


signal.signal(signal.SIGTERM, on_signal)
signal.signal(signal.SIGINT, on_signal)
try:
    main()
except BaseException:
    trace = traceback.format_exc()
    stopped = finish_child()
    failure = dict(accepted=False, error=trace, child=stopped,
                   signal_number=SIGNAL, events=EVENTS,
                   elapsed_before_failure_write_seconds=time.monotonic() - START)
    if ROOT is not None:
        name = "TAIL_FAILURE.json" if (ROOT / "OUTER_TERMINAL.json").exists() else "OUTER_FAILURE.json"
        try:
            write_new(ROOT / name, failure)
        except BaseException:
            sys.stderr.write("failure custody error:\n" + traceback.format_exc())
    sys.stderr.write(trace)
    sys.stderr.write(json.dumps(dict(child=stopped, signal_number=SIGNAL)) + "\n")
    sys.exit(1)
