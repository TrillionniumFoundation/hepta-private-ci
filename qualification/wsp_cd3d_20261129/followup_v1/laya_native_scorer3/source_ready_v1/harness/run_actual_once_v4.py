"""One immutable Laya scorer3 cached-prefix qualification; no retries or fitting."""
import argparse
import ctypes
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time

SCHEMA = "hepta.laya.scorer3.actual-once.v1"
PLAN_SCHEMA = "hepta.laya.scorer3.actual-plan.v1"
ROOT = Path("/home/qq/.local/share/hepta-research/laya-s3-fixed-prefix-qualification-20261129-v2")
RUN = ROOT / "actual_once_v1"
RUN_ID = "laya-scorer3-split-fixed-5b426868-once-v1"
COMMIT = "5b426868b10048efd28f46c8ea3ba96acf462bf3"
SOURCE = "8cadafda223dab45f37319bf240872abc207847818d5a708d9d3ae1897e35b70"
PYTHON = "/usr/bin/python3.14"
TORCH_PYTHON = "/home/qq/.venvs/rocm10/bin/python"
TORCH_VERSION = "2.13.0+rocm10.0.0"
FIXED = {
    "packet": (22072137, "051fc70e6823daaedeb4ccfb041608d5d331e7a89f36441b927a7df3029bed47"),
    "native": (573600, "3a39a17b40daa17005b9458f66ce3ef3de35811e794b8da2979982af0453a8f3"),
    "reference": (16246, "8828e98494b11ec9f03d93b64248c8225917cbf13cc84a702d4be827f45abd73"),
    "checker": (24418, "942bfb6c325fbeb22ce3a419865d7be07842edda42e8f4bd69a93c22a965a5d4"),
    "python": (7477160, "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"),
}
LIMITS = {
    "whole_window_seconds": 90,
    "native": {"wall_seconds": 20, "cpu_seconds": 10, "address_space_bytes": 536870912, "rss_bytes": 268435456},
    "reference": {"wall_seconds": 30, "cpu_seconds": 20, "address_space_bytes": 17179869184, "rss_bytes": 2147483648},
    "checker": {"wall_seconds": 10, "cpu_seconds": 5, "address_space_bytes": 536870912, "rss_bytes": 268435456},
    "child_file_bytes": 2097152, "child_open_files": 128, "poll_seconds": 0.02,
    "kill_reap_grace_seconds": 5,
}
BUDGET = {"scientific_children": 2, "cohort_phases": 4, "row_suffixes": 2048,
          "linear_calls": 6144, "logical_scalar_products_charged_upper": 22034432,
          "encoder_forwards": 0, "gradient_steps": 0, "calibrator_fits": 0,
          "label_decodes": 0, "parameter_writes": 0, "checker_children": 1}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def identity(value):
    return (value.st_dev, value.st_ino, value.st_nlink, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def valid_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(x in "0123456789abcdef" for x in value)


def read_pin(entry, retain=False, cap=600000000):
    require(set(entry) >= {"path", "bytes", "sha256"}, "complete file pin")
    require(type(entry["bytes"]) is int and 0 <= entry["bytes"] <= cap and valid_sha(entry["sha256"]), "bounded complete pin")
    path = Path(entry["path"])
    require(path.is_absolute() and path.resolve() == path, "canonical pinned path")
    before = path.stat(follow_symlinks=False)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1 and opened.st_size == entry["bytes"],
                "regular single-link fixed-size input")
        require(identity(before) == identity(opened), "input changed before open")
        digest, chunks, count = hashlib.sha256(), [], 0
        while True:
            value = os.read(fd, min(1048576, entry["bytes"] + 1 - count))
            if not value:
                break
            count += len(value)
            require(count <= entry["bytes"], "input grew")
            digest.update(value)
            if retain:
                chunks.append(value)
        require(identity(before) == identity(os.fstat(fd)) == identity(path.stat(follow_symlinks=False)),
                "input changed during authentication")
        require(count == entry["bytes"] and digest.hexdigest() == entry["sha256"], "whole pinned input SHA")
        return b"".join(chunks) if retain else {**entry, "identity": list(identity(before))}
    finally:
        os.close(fd)



def ordinary_executable(entry):
    authenticated = read_pin(entry)
    path = Path(entry["path"])
    before = path.stat(follow_symlinks=False)
    require(tuple(authenticated["identity"]) == identity(before), "executable changed after SHA authentication")
    require(before.st_mode & (stat.S_ISUID | stat.S_ISGID) == 0, "set-ID executable would clear parent-death signal")
    try:
        os.getxattr(path, "security.capability", follow_symlinks=False)
    except OSError as error:
        require(error.errno == errno.ENODATA, "executable capability state unavailable")
    else:
        raise ValueError("file-capability executable would clear parent-death signal")
    after = path.stat(follow_symlinks=False)
    require(identity(before) == identity(after) and before.st_mode == after.st_mode,
            "executable privilege state changed")
    return {"path": str(path), "sha256": entry["sha256"], "bytes": entry["bytes"],
            "mode": before.st_mode, "set_id_absent": True, "security_capability_absent": True,
            "authenticated_identity": authenticated["identity"]}


def observed(path, cap=2097152):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "canonical observed output")
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "bounded regular observed output")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        chunks, count = [], 0
        while value := os.read(fd, min(1048576, cap + 1 - count)):
            count += len(value)
            require(count <= cap, "output grew past cap")
            chunks.append(value)
        require(identity(before) == identity(opened) == identity(os.fstat(fd)) ==
                identity(path.stat(follow_symlinks=False)), "observed output changed")
        raw = b"".join(chunks)
    finally:
        os.close(fd)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}, raw


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, value):
    path = Path(path)
    require(path.parent.resolve() == path.parent and path.parent == RUN, "owned output directory")
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    require(len(raw) <= 524288, "receipt byte bound")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            require(written > 0, "receipt short write")
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_directory(RUN)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


class OriginalWindow:
    def __init__(self):
        self.wall = time.time()
        self.monotonic = time.monotonic()
        self.boot = time.clock_gettime(time.CLOCK_BOOTTIME)

    def remaining(self):
        elapsed = (time.time() - self.wall,
                   time.monotonic() - self.monotonic,
                   time.clock_gettime(time.CLOCK_BOOTTIME) - self.boot)
        require(all(math.isfinite(x) and x >= 0 for x in elapsed), "original clock moved backward")
        return LIMITS["whole_window_seconds"] - max(elapsed)

    def require_live(self):
        require(self.remaining() > 0, "original whole window expired")

    def snapshot(self):
        return {"wall_origin": self.wall, "monotonic_origin": self.monotonic,
                "boottime_origin": self.boot, "remaining_seconds": self.remaining()}


def validate_plan(plan):
    require(plan["schema"] == PLAN_SCHEMA and plan["run_id"] == RUN_ID and plan["source_commit"] == COMMIT,
            "fixed plan identity")
    require(plan["source_identity"] == SOURCE and plan["run_directory"] == str(RUN), "fixed source and one run directory")
    require(plan["limits"] == LIMITS and plan["budget"] == BUDGET, "fixed finite budget")
    require(plan["python"]["path"] == PYTHON and plan["torch_python"] == TORCH_PYTHON and
            plan["torch_version"] == TORCH_VERSION, "fixed runtime entries")
    for role, (size, expected) in FIXED.items():
        require(plan[role]["bytes"] == size and plan[role]["sha256"] == expected, "fixed " + role)
    require(plan["packet"]["path"] == str(ROOT / "FROZEN_PACKET.bin"), "fixed packet path")
    require(plan["reference"]["path"] == str(ROOT / "independent_reference.py"), "fixed reference path")
    require(plan["checker"]["path"] == str(ROOT / "check_laya_scorer3.py"), "fixed checker path")
    require(len(plan["runtime_files"]) == 16 and len({x["path"] for x in plan["runtime_files"]}) == 16,
            "fixed explicit runtime-file census")
    require({row["id"] for row in plan["ci"]} == {46239393572, 46239506406, 46239506378}, "original three CI runs")
    require(plan["requires_final_root_review"] is True, "external final review gate must remain explicit")
    require(plan["automatic_retry"] is False, "no automatic retry")


def admit(plan, window):
    authenticated = []
    for role in ("runner", "protocol", "python", "packet", "native", "reference", "checker"):
        window.require_live()
        authenticated.append({"role": role, **read_pin(plan[role])})
    for entry in plan["runtime_files"]:
        window.require_live()
        authenticated.append({"role": "runtime_file", **read_pin(entry)})
    require(Path(TORCH_PYTHON).resolve() == Path(PYTHON), "venv interpreter target changed")
    authenticated.extend([{"role": "ordinary_native_executable", **ordinary_executable(plan["native"])},
                          {"role": "ordinary_python_executable", **ordinary_executable(plan["python"])}])
    evidence = {}
    for name, entry in plan["evidence_inputs"].items():
        window.require_live()
        evidence[name] = decode(read_pin(entry, retain=True, cap=262144))
    export = evidence["packet_export"]
    require(export["status"] == "PASS_BYTE_DERIVATION_ONLY_NO_MODEL_CALLS" and export["packet"] == plan["packet"],
            "original byte-export binding")
    require(export["source_sha256"] == "b78dd0df6820482456b6bee113a33f8580f475bfff6d585820ceb83e808d9720",
            "reviewed byte exporter")
    env = evidence["environment"]
    require(env["status"] == "PASS_ENVIRONMENT_ONLY_ZERO_SUFFIX_CALLS" and
            all(type(v) is int and v == 0 for v in env["counts"].values()), "zero-suffix preflight")
    require(env["source_sha256"] == plan["reference"]["sha256"] and env["python_sha256"] == plan["python"]["sha256"],
            "preflight source identities")
    require(env["environment"]["torch"] == TORCH_VERSION and env["environment"]["dtype"] == "float32" and
            env["environment"]["device"] == "cpu" and env["environment"]["threads"] == 2 and
            env["environment"]["interop_threads"] == 1, "actual preflight environment")
    build = evidence["build"]
    require(build["status"] == "PASS_SOURCE_ONLY_GITHUB_BUILD" and build["source_commit"] == COMMIT and
            build["github"]["GITHUB_RUN_ID"] == "46239393572" and build["github"]["GITHUB_RUN_ATTEMPT"] == "1",
            "original source build")
    require(build["binary"]["bytes"] == plan["native"]["bytes"] and
            build["binary"]["sha256"] == plan["native"]["sha256"], "CI binary identity")
    for row in plan["ci"]:
        run = decode(read_pin(row["run_receipt"], retain=True, cap=262144))
        jobs = decode(read_pin(row["jobs_receipt"], retain=True, cap=262144))
        require(run["id"] == row["id"] and run["head_sha"] == COMMIT and run["run_attempt"] == 1 and
                run["status"] == "completed" and run["conclusion"] == "success", "original exact CI outcome")
        actual = jobs["jobs"]
        require({j["name"] for j in actual} == set(row["required_job_names"]) and
                len(actual) == len(row["required_job_names"]), "complete original CI job census")
        for job in actual:
            require(job["run_id"] == row["id"] and job["status"] == "completed", "original job binding")
            skip = row["id"] == 46239393572 and job["name"] == "Prospective-merge pure source controls and native binary"
            require(job["conclusion"] == ("skipped" if skip else "success"), "unchanged mandatory CI gate")
    window.require_live()
    return authenticated


def run_child(role, argv, result, window, executable_pin, allow_failure=False):
    require(role in ("native", "reference", "checker"), "closed child role")
    require(role not in result["children_reserved"], "no child replay")
    window.require_live()
    limits = LIMITS[role]
    charge = {"role": role, "plan_sha256": result["plan_sha256"], "run_id": RUN_ID,
              "original_window": window.snapshot(), "attempt": 1,
              "refundable": False, "logical_work_upper_reserved_before_launch": (
                  {"cohort_phases": 2, "row_suffixes": 1024, "linear_calls": 3072,
                   "scalar_products": 11017216} if role != "checker" else {"neural_calls": 0})}
    result["charges"].append(write_new(RUN / ("CHARGE_" + role + ".json"), charge))
    result["children_reserved"].append(role)
    stdout, stderr = RUN / (role + ".stdout.log"), RUN / (role + ".stderr.log")
    started_boot = time.clock_gettime(time.CLOCK_BOOTTIME)
    started_mono = time.monotonic()
    started_wall = time.time()
    sampled_rss = 0
    kill_reason = None
    kill_sent_boot = None
    usage = None
    proc = None
    code = None
    executable_privilege_proof = None
    expected_parent_pid = os.getpid()
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int

    def child_limits():
        if os.getppid() != expected_parent_pid:
            os._exit(125)
        if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
            os._exit(126)
        if os.getppid() != expected_parent_pid:
            os._exit(125)
        resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"], limits["cpu_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["child_file_bytes"], LIMITS["child_file_bytes"]))
        resource.setrlimit(resource.RLIMIT_NOFILE, (LIMITS["child_open_files"], LIMITS["child_open_files"]))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    env = os.environ.copy()
    env.update({"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "CUDA_VISIBLE_DEVICES": "",
                "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1"})
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            require(Path(argv[0]).resolve() == Path(executable_pin["path"]), "dispatch executable differs")
            executable_privilege_proof = ordinary_executable(executable_pin)
            window.require_live()
            proc = subprocess.Popen(argv, cwd=RUN, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    start_new_session=True, preexec_fn=child_limits, env=env)
            result["children_started"].append(role)
            write_new(RUN / ("START_" + role + ".json"),
                      {"pid": proc.pid, "argv": argv, "role": role, "plan_sha256": result["plan_sha256"],
                       "original_window": window.snapshot(), "boottime_start": started_boot,
                       "ordinary_executable": executable_privilege_proof})
            while True:
                pid, status, child_usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    code = os.waitstatus_to_exitcode(status)
                    proc.returncode = code
                    usage = child_usage
                    break
                try:
                    for line in Path("/proc/" + str(proc.pid) + "/status").read_text().splitlines():
                        if line.startswith("VmRSS:"):
                            sampled_rss = max(sampled_rss, int(line.split()[1]) * 1024)
                except FileNotFoundError:
                    pass
                if kill_reason is None:
                    try:
                        require(window.remaining() > 0, "whole original window")
                        require(time.clock_gettime(time.CLOCK_BOOTTIME) - started_boot <= limits["wall_seconds"],
                                "child boottime wall")
                        require(sampled_rss <= limits["rss_bytes"], "child RSS")
                    except ValueError as error:
                        kill_reason = str(error)
                        os.killpg(proc.pid, signal.SIGKILL)
                        kill_sent_boot = time.clock_gettime(time.CLOCK_BOOTTIME)
                if kill_sent_boot is not None and time.clock_gettime(time.CLOCK_BOOTTIME) - kill_sent_boot > LIMITS["kill_reap_grace_seconds"]:
                    break
                time.sleep(LIMITS["poll_seconds"])
            out.flush()
            err.flush()
            os.fsync(out.fileno())
            os.fsync(err.fileno())
    except BaseException:
        if proc is not None and usage is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            cleanup_start = time.clock_gettime(time.CLOCK_BOOTTIME)
            while time.clock_gettime(time.CLOCK_BOOTTIME) - cleanup_start <= LIMITS["kill_reap_grace_seconds"]:
                pid, status, child_usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    usage = child_usage
                    code = os.waitstatus_to_exitcode(status)
                    proc.returncode = code
                    break
                time.sleep(LIMITS["poll_seconds"])
            kill_reason = kill_reason or "supervisor_exception"
        raise
    finally:
        receipt = {"role": role, "argv": argv, "pid": None if proc is None else proc.pid,
                   "returncode": code, "reaped": usage is not None, "kill_reason": kill_reason,
                   "external_wall_seconds": time.monotonic() - started_mono,
                   "external_boottime_seconds": time.clock_gettime(time.CLOCK_BOOTTIME) - started_boot,
                   "external_realtime_seconds": time.time() - started_wall,
                   "cpu_user_seconds": None if usage is None else usage.ru_utime,
                   "cpu_system_seconds": None if usage is None else usage.ru_stime,
                   "rusage_peak_rss_bytes": None if usage is None else usage.ru_maxrss * 1024,
                   "sampled_peak_rss_bytes": sampled_rss, "limits": limits,
                   "plan_sha256": result["plan_sha256"], "run_id": RUN_ID,
                   "parent_death_signal": "SIGKILL", "parent_pid_checked_before_and_after_prctl": expected_parent_pid,
                   "unknown_child_termination": proc is not None and usage is None,
                   "ordinary_executable": executable_privilege_proof}
        for label, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                try:
                    receipt[label] = observed(path)[0]
                except BaseException as error:
                    receipt[label + "_capture_error"] = type(error).__name__ + ": " + str(error)
        result["processes"].append(receipt)
        write_new(RUN / ("PROCESS_" + role + ".json"), receipt)
    require(usage is not None and kill_reason is None and usage.ru_maxrss * 1024 <= limits["rss_bytes"],
            role + " incomplete process or resource bound")
    require(receipt["external_boottime_seconds"] <= limits["wall_seconds"] and
            usage.ru_utime + usage.ru_stime <= limits["cpu_seconds"], role + " elapsed resource bound")
    require(code == 0 or allow_failure, role + " worker failed")
    window.require_live()
    return receipt


def success_counts(value, scalar_key):
    counts = value["counts"]
    expected = {"cohort_attempts": 2, "cohort_completed": 2, "row_attempts": 1024,
                "row_completed": 1024, "linear_attempts": 3072, "linear_completed": 3072,
                scalar_key: 11017216, "encoder_forwards": 0, "gradient_steps": 0,
                "calibrator_fits": 0, "label_decodes": 0}
    require(all(type(counts.get(key)) is int and counts[key] == wanted for key, wanted in expected.items()),
            "closed full successful scientific counts")
    return counts


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    plan_path = Path(args.plan)
    require(plan_path.is_absolute() and plan_path.resolve() == plan_path and valid_sha(args.plan_sha256),
            "externally frozen plan pin")
    size = plan_path.stat(follow_symlinks=False).st_size
    plan = decode(read_pin({"path": str(plan_path), "bytes": size, "sha256": args.plan_sha256},
                           retain=True, cap=131072))
    validate_plan(plan)
    require(Path(sys.executable).resolve() == Path(PYTHON), "actual supervisor interpreter")
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 17179869184))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    self_path = str(Path(__file__).resolve())
    require(plan["runner"]["path"] == self_path, "actual runner path")
    read_pin(plan["runner"])
    RUN.mkdir(mode=0o700, exist_ok=False)
    sync_directory(ROOT)
    window = OriginalWindow()
    result = {"schema": SCHEMA, "status": "INCOMPLETE", "passed": False, "run_id": RUN_ID,
              "plan_sha256": args.plan_sha256, "source_commit": COMMIT, "source_identity": SOURCE,
              "children_reserved": [], "children_started": [], "charges": [], "processes": [], "budget": BUDGET,
              "automatic_retry": False, "new_quality_improvement_claim": False,
              "production_eligible": False, "full_encoder_reimplementation": False,
              "prefix_scope": "Only the fixed 671-word A3 candidate over the original same-forward scorer3 cache."}
    write_new(RUN / "RUN_ONCE_CLAIM.json",
              {"run_id": RUN_ID, "plan_sha256": args.plan_sha256, "runner_sha256": plan["runner"]["sha256"],
               "original_window": window.snapshot(), "budget": BUDGET, "retry_allowed": False})
    exit_code = 1
    try:
        result["admission"] = admit(plan, window)
        write_new(RUN / "ADMISSION.json", {"authenticated": result["admission"],
                  "original_window": window.snapshot(), "plan_sha256": args.plan_sha256})
        native_out, reference_out = RUN / "NATIVE_OUTPUT.bin", RUN / "TORCH_OUTPUT.bin"
        native = plan["native"]
        argv = [native["path"], "run", plan["packet"]["path"], plan["packet"]["sha256"],
                SOURCE, native["sha256"], str(native_out)]
        process = run_child("native", argv, result, window, plan["native"])
        lines = read_pin(process["stdout"], retain=True, cap=2097152).decode().splitlines()
        require(len(lines) == 1, "one complete native outcome")
        outcome = decode(lines[0])
        require(outcome["schema"] == "hepta.laya.scorer3-split-worker.v1" and
                outcome["status"] == "COMPLETED_NATIVE_SPLIT_FOR_EXTERNAL_COMPARISON", "native complete outcome")
        require(outcome["source_sha256"] == SOURCE and outcome["executable_sha256"] == native["sha256"] and
                outcome["packet_sha256"] == plan["packet"]["sha256"], "native execution provenance")
        result["native_counts"] = success_counts(outcome, "scalar_products")
        native_pin = {"path": str(native_out), "bytes": outcome["output_bytes"], "sha256": outcome["output_sha256"]}
        require(native_pin["bytes"] == 143384, "native complete output length")
        read_pin(native_pin)
        result["native_outcome"] = outcome
        result["native_output"] = native_pin
        read_pin(native)
        ref_receipt = RUN / "TORCH_REFERENCE_RESULT.json"
        argv = [TORCH_PYTHON, "-I", "-B", plan["reference"]["path"], "run",
                "--expected-self-sha256", plan["reference"]["sha256"],
                "--expected-python-sha256", plan["python"]["sha256"],
                "--expected-torch-version", TORCH_VERSION, "--packet", plan["packet"]["path"],
                "--packet-sha256", plan["packet"]["sha256"], "--output", str(reference_out),
                "--receipt", str(ref_receipt)]
        run_child("reference", argv, result, window, plan["python"])
        reference_receipt_pin, raw = observed(ref_receipt, cap=65536)
        outcome = decode(raw)
        require(outcome["status"] == "COMPLETED_TORCH_SPLIT_FOR_EXTERNAL_COMPARISON" and
                outcome["source_sha256"] == plan["reference"]["sha256"] and
                outcome["python_sha256"] == plan["python"]["sha256"] and
                outcome["packet_sha256"] == plan["packet"]["sha256"], "reference execution provenance")
        require(outcome["environment"]["torch"] == TORCH_VERSION and outcome["environment"]["device"] == "cpu" and
                outcome["environment"]["dtype"] == "float32" and outcome["environment"]["threads"] == 2 and
                outcome["environment"]["interop_threads"] == 1, "actual reference backend")
        result["reference_counts"] = success_counts(outcome, "scalar_products_upper_charged")
        require(outcome["counts"]["full_four_layer_scorer_forwards"] == 0, "only final suffix")
        reference_pin = outcome["output"]
        require(reference_pin["path"] == str(reference_out) and reference_pin["bytes"] == 143384,
                "reference complete output path and length")
        read_pin(reference_pin)
        result["reference_output"] = reference_pin
        result["reference_receipt"] = reference_receipt_pin
        for entry in plan["runtime_files"]:
            window.require_live()
            read_pin(entry)
        for role in ("runner", "protocol", "packet", "reference", "checker"):
            read_pin(plan[role])
        checker_out = RUN / "INDEPENDENT_NUMERIC_RESULT.json"
        argv = [PYTHON, "-I", "-B", plan["checker"]["path"], "--packet", plan["packet"]["path"],
                "--packet-sha256", plan["packet"]["sha256"], "--native-output", str(native_out),
                "--native-sha256", native_pin["sha256"], "--reference-output", str(reference_out),
                "--reference-sha256", reference_pin["sha256"], "--output", str(checker_out)]
        process = run_child("checker", argv, result, window, plan["python"], allow_failure=True)
        checker_pin, raw = observed(checker_out, cap=262144)
        checked = decode(raw)
        require(checked["schema"] == "hepta.laya.scorer3-independent-numeric-check.v1", "independent checker schema")
        for role, expected in (("packet", plan["packet"]), ("native", native_pin), ("reference", reference_pin)):
            require(checked["inputs"][role]["sha256"] == expected["sha256"] and
                    checked["inputs"][role]["bytes"] == expected["bytes"], "numeric input linkage")
        result["independent_check"] = checker_pin
        result["numeric_status"] = checked["status"]
        if checked["passed"] is True:
            require(process["returncode"] == 0 and checked["status"] == "PASS", "numeric pass exit contract")
            require(checked["accounting"]["total_actual_scalar_error_comparisons"] == 43008 and
                    checked["accounting"]["argmax_equality_pairs"] == 2048 and
                    checked["accounting"]["additional_neural_evaluations"] == 0, "complete numeric comparison census")
            result["status"] = "PASS_FIXED_CACHED_PREFIX_SPLIT_QUALIFICATION"
            result["passed"] = True
            exit_code = 0
        else:
            require(process["returncode"] == 1, "numeric failure exit contract")
            result["status"] = "FAIL_FIXED_NUMERICAL_GATE_NO_RETRY"
        result["all_original_inputs_unchanged"] = all(read_pin(plan[role]) for role in ("packet", "native", "reference", "checker"))
        window.require_live()
    except BaseException as error:
        result["status"] = "FAIL_OR_INCOMPLETE_NO_RETRY"
        result["passed"] = False
        result["error"] = {"type": type(error).__name__, "message": str(error)}
        exit_code = 1
    finally:
        result["all_started_children_reaped"] = (
            sum(x["pid"] is not None for x in result["processes"]) == len(result["children_started"]) and
            all(x["reaped"] for x in result["processes"] if x["pid"] is not None))
        supervisor_usage = resource.getrusage(resource.RUSAGE_SELF)
        result["supervisor_cpu_user_seconds"] = supervisor_usage.ru_utime
        result["supervisor_cpu_system_seconds"] = supervisor_usage.ru_stime
        result["supervisor_peak_rss_bytes"] = supervisor_usage.ru_maxrss * 1024
        result["wall_and_rss_monitor_scope"] = "BOOTTIME and original wall/monotonic are checked before each dispatch and by cooperative 20ms parent polling; OS scheduling/suspension may delay enforcement. Kernel CPU/address-space/file limits apply independently."
        result["file_census_before_result"] = []
        result["file_census_errors"] = []
        for path in sorted(RUN.iterdir()):
            try:
                result["file_census_before_result"].append(observed(path)[0])
            except BaseException as error:
                result["file_census_errors"].append({"path": str(path), "error": type(error).__name__ + ": " + str(error)})
        if result["file_census_errors"] or not result["all_started_children_reaped"]:
            result["status"] = "FAIL_OR_INCOMPLETE_NO_RETRY"
            result["passed"] = False
            exit_code = 1
        try:
            window.require_live()
        except ValueError as error:
            result["final_original_window_error"] = str(error)
            result["status"] = "FAIL_OR_INCOMPLETE_NO_RETRY"
            result["passed"] = False
            exit_code = 1
        result["elapsed_through_census_before_result_publication_monotonic_seconds"] = time.monotonic() - window.monotonic
        result["elapsed_through_census_before_result_publication_boottime_seconds"] = time.clock_gettime(time.CLOCK_BOOTTIME) - window.boot
        result["elapsed_through_census_before_result_publication_realtime_seconds"] = time.time() - window.wall
        result["complete_runner_process_wall_scope"] = "The outer supervisor receipt includes interpreter startup, RESULT publication, process exit and reap; the three internal elapsed fields end immediately before RESULT publication."
        receipt = write_new(RUN / "RESULT.json", result)
        print(json.dumps({"status": result["status"], "passed": result["passed"], "result": receipt,
                          "scientific_children_started": sum(x != "checker" for x in result["children_started"]),
                          "automatic_retry": False}, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
