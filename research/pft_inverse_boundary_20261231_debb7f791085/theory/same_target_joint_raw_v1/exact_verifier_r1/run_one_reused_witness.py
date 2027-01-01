"""One reused rational dual witness; original six-checkpoint runner is separate."""
import argparse
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import types

MAX_REPORT = 1024 * 1024
PROFILES = {
    "generic": {"cpu": (20, 25), "wall_seconds": 40},
    "actual": {"cpu": (90, 100), "wall_seconds": 120},
}

class WallOrCpuLimit(Exception):
    pass

def fail_signal(number, _frame):
    raise WallOrCpuLimit("SIGNAL_" + str(number))

def parent_fd(path):
    if not os.path.isabs(path) or os.path.normpath(path) != path or path == "/":
        raise ValueError("ABSOLUTE_NORMALIZED_FILE_PATH_REQUIRED")
    parts = path.split("/")[1:]
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                          | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = nxt
            s = os.fstat(fd)
            if s.st_uid not in (0, os.getuid()) or not stat.S_ISDIR(s.st_mode):
                raise ValueError("DIRECTORY_OWNER_OR_TYPE")
        return fd, parts[-1]
    except BaseException:
        os.close(fd)
        raise

def file_identity(s):
    return {"device": s.st_dev, "inode": s.st_ino, "bytes": s.st_size,
            "mtime_ns": s.st_mtime_ns, "ctime_ns": s.st_ctime_ns,
            "uid": s.st_uid, "mode": stat.S_IMODE(s.st_mode), "nlink": s.st_nlink}

def read_pinned(path, expected_sha, cap):
    if (type(expected_sha) is not str or len(expected_sha) != 64
            or any(c not in "0123456789abcdef" for c in expected_sha)):
        raise ValueError("EXPECTED_SHA_FORMAT")
    parent, leaf = parent_fd(path)
    try:
        fd = os.open(leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_uid not in (0, os.getuid())
                or stat.S_IMODE(before.st_mode) & 0o022
                or not 0 < before.st_size <= cap):
            raise ValueError("PINNED_FILE_SHAPE_OR_PERMISSIONS")
        chunks, count = [], 0
        while True:
            block = os.read(fd, min(65536, cap + 1 - count))
            if not block:
                break
            chunks.append(block)
            count += len(block)
            if count > cap:
                raise ValueError("READ_BYTE_CAP")
        raw = b"".join(chunks)
        after = os.fstat(fd)
        if file_identity(before) != file_identity(after) or len(raw) != before.st_size:
            raise ValueError("PINNED_FILE_CHANGED_DURING_READ")
        observed_sha = hashlib.sha256(raw).hexdigest()
        if observed_sha != expected_sha:
            raise ValueError("PINNED_FILE_SHA_MISMATCH")
        return raw, dict(file_identity(after), sha256=observed_sha)
    finally:
        os.close(fd)

def encode(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
    if len(raw) > MAX_REPORT:
        raise ValueError("REPORT_BYTE_LIMIT")
    return raw

def write_all(fd, raw):
    offset = 0
    while offset < len(raw):
        size = os.write(fd, raw[offset:])
        if size <= 0:
            raise OSError("SHORT_WRITE")
        offset += size

def put_once(directory_fd, name, raw, cap=MAX_REPORT):
    if "/" in name or not 0 < len(raw) <= cap:
        raise ValueError("OUTPUT_NAME_OR_SIZE")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
                 | os.O_CLOEXEC, 0o600, dir_fd=directory_fd)
    try:
        write_all(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.fsync(directory_fd)

def make_output(path, run_id):
    parent, leaf = parent_fd(path)
    try:
        s = os.fstat(parent)
        if (s.st_uid != os.getuid() or stat.S_IMODE(s.st_mode) != 0o700
                or leaf != run_id):
            raise ValueError("OWNED_PRIVATE_OUTPUT_PARENT_AND_RUN_ID_REQUIRED")
        fs = os.fstatvfs(parent)
        if fs.f_bavail * fs.f_frsize < 16 * 1024 * 1024:
            raise OSError("OUTPUT_SPACE_BELOW_16_MIB")
        os.mkdir(leaf, 0o700, dir_fd=parent)
        fd = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
                     | os.O_CLOEXEC, dir_fd=parent)
        try:
            made = os.fstat(fd)
            if made.st_uid != os.getuid() or stat.S_IMODE(made.st_mode) != 0o700:
                raise ValueError("OUTPUT_DIRECTORY_PERMISSION")
            os.fsync(parent)
            return fd
        except BaseException:
            os.close(fd)
            raise
    finally:
        os.close(parent)

def enforce_limits(mode):
    if os.uname().sysname != "Linux":
        raise ValueError("LINUX_REQUIRED")
    profile = PROFILES[mode]
    requested = {
        resource.RLIMIT_CPU: profile["cpu"],
        resource.RLIMIT_AS: (256 * 1024 * 1024,) * 2,
        resource.RLIMIT_FSIZE: (4 * 1024 * 1024,) * 2,
        resource.RLIMIT_NOFILE: (64, 64),
        resource.RLIMIT_CORE: (0, 0),
    }
    names = {resource.RLIMIT_CPU: "RLIMIT_CPU", resource.RLIMIT_AS: "RLIMIT_AS",
             resource.RLIMIT_FSIZE: "RLIMIT_FSIZE", resource.RLIMIT_NOFILE: "RLIMIT_NOFILE",
             resource.RLIMIT_CORE: "RLIMIT_CORE"}
    observed = {}
    for key, wanted in requested.items():
        old = resource.getrlimit(key)
        target = tuple(cap if value == resource.RLIM_INFINITY else min(cap, value)
                       for cap, value in zip(wanted, old, strict=True))
        resource.setrlimit(key, target)
        actual = resource.getrlimit(key)
        if actual != target:
            raise ValueError("RLIMIT_READBACK")
        observed[names[key]] = list(actual)
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity:
        raise ValueError("EMPTY_AFFINITY")
    os.sched_setaffinity(0, {affinity[0]})
    actual_affinity = sorted(os.sched_getaffinity(0))
    if len(actual_affinity) != 1:
        raise ValueError("AFFINITY_NOT_ONE")
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 15:
        os.nice(15 - current_nice)
    actual_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if actual_nice < 15:
        raise ValueError("NICE_TOO_LOW")
    signal.signal(signal.SIGALRM, fail_signal)
    signal.signal(signal.SIGXCPU, fail_signal)
    signal.alarm(profile["wall_seconds"])
    return {"rlimits": observed, "affinity": actual_affinity, "nice": actual_nice,
            "wall_seconds": profile["wall_seconds"],
            "no_preexisting_limit_increased": True}

def load_module(name, raw, path):
    module = types.ModuleType(name)
    module.__file__ = path
    sys.modules[name] = module
    exec(compile(raw, path, "exec"), module.__dict__)
    return module


def read_one_bundle(raw, core, binding):
    value = core.parse_json(raw, core.LIMITS["witness_bytes"])
    core.exact_keys(value, {
        "schema", "source_input_sha256", "capsule_sha256", "row_ids",
        "teacher_call_ids", "protect_call_ids", "parent_new32_call_ids",
        "candidate"}, "ONE_CANDIDATE_BUNDLE_FIELDS")
    binding.require(value["schema"] == "pft.same-target-one-reused-dual.v1",
                    core, "ONE_CANDIDATE_BUNDLE_SCHEMA")
    binding.require(value["source_input_sha256"] == binding.INPUT_SHA256
                    and value["capsule_sha256"] == binding.CAPSULE_SHA256,
                    core, "ONE_CANDIDATE_SOURCE_BINDING")
    for key, expected in (("row_ids", binding.ROW_IDS),
                          ("teacher_call_ids", binding.TEACHER_IDS),
                          ("protect_call_ids", binding.PROTECTION_IDS),
                          ("parent_new32_call_ids", binding.EXPOSED_IDS)):
        binding.require(type(value[key]) is list
                        and all(type(x) is int for x in value[key])
                        and value[key] == expected, core, "ONE_CANDIDATE_ORDER_" + key)
    candidate = value["candidate"]
    core.exact_keys(candidate, {"candidate_id", "kind", "Lambda", "Z"},
                    "ONE_CANDIDATE_FIELDS")
    binding.require(candidate["candidate_id"] == "reused-joint76-v1"
                    and candidate["kind"] == "DUAL_LOWER", core,
                    "ONE_CANDIDATE_IDENTITY")
    return [candidate]

def main():
    entry_time = time.monotonic()
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=tuple(PROFILES), required=True)
    for name in ("input", "input-sha256", "witness", "witness-sha256",
                 "core", "core-sha256", "runner-sha256", "output", "run-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--binding")
    parser.add_argument("--binding-sha256")
    args = parser.parse_args()
    if (not 1 <= len(args.run_id) <= 128
            or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789._-"
                   for c in args.run_id)):
        raise ValueError("RUN_ID_FORMAT")
    directory = make_output(args.output, args.run_id)
    events = os.open("EVENTS.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                     | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=directory)
    event_count = 0
    files = {}
    result = {"schema": "pft.one-reused-exact-witness-run.v1", "run_id": args.run_id,
              "mode": args.mode, "pid": os.getpid(), "ppid": os.getppid(),
              "status": "STARTED", "cases": [], "source_bookends_verified": False}
    current_case = None
    core = budget = None

    def event(phase, extra=None):
        nonlocal event_count
        event_count += 1
        if event_count > 100:
            raise ValueError("EVENT_COUNT_LIMIT")
        payload = {"sequence": event_count, "phase": phase,
                   "elapsed_seconds": time.monotonic() - entry_time}
        if extra is not None:
            payload["detail"] = extra
        raw = encode(payload)
        if len(raw) > 32768:
            raise ValueError("EVENT_LINE_LIMIT")
        write_all(events, raw)
        os.fsync(events)

    def take(label, path, sha, cap):
        raw, identity = read_pinned(path, sha, cap)
        files[label] = {"path": path, "sha256": sha, "cap": cap, "identity": identity}
        return raw

    try:
        put_once(directory, "STARTED.json", encode(result))
        event("create_only_attempt_started")
        result["resources"] = enforce_limits(args.mode)
        event("process_limits_enforced", result["resources"])
        runner_path = os.path.abspath(__file__)
        take("runner", runner_path, args.runner_sha256, 65536)
        core_raw = take("core", args.core, args.core_sha256, 65536)
        core = load_module("pft_exact_witness_frozen_core", core_raw, args.core)
        input_cap = 64865 if args.mode == "actual" else core.LIMITS["problem_bytes"]
        input_raw = take("input", args.input, args.input_sha256, input_cap)
        witness_raw = take("witness", args.witness, args.witness_sha256,
                           core.LIMITS["witness_bytes"])
        event("source_and_input_bytes_pinned")
        if args.mode == "generic":
            budget = core.Budget()
            result["generic_result"] = core.verify(
                input_raw, witness_raw, args.input_sha256, args.witness_sha256,
                budget, event)
            result["status"] = "COMPLETED_GENERIC_WITNESS_CHECK"
        else:
            if not args.binding or not args.binding_sha256:
                raise ValueError("ACTUAL_BINDING_SOURCE_REQUIRED")
            binding_raw = take("binding", args.binding, args.binding_sha256, 65536)
            binding = load_module("pft_exact_witness_frozen_binding",
                                  binding_raw, args.binding)
            if args.input_sha256 != binding.INPUT_SHA256:
                raise ValueError("ACTUAL_ORIGINAL_INPUT_PIN")
            candidates = read_one_bundle(witness_raw, core, binding)
            binding_budget = core.Budget()
            problem_raw, receipt = binding.bind_actual(
                input_raw, core, binding_budget, event)
            result["actual_binding"] = receipt
            put_once(directory, "ACTUAL_BINDING.json", encode(receipt))
            put_once(directory, "DERIVED_PROBLEM.private.json", problem_raw,
                     core.LIMITS["problem_bytes"])
            p_sha = receipt["derived_problem"]["sha256"]
            event("independent_actual_problem_frozen", receipt["derived_problem"])

            for candidate in candidates:
                current_case = candidate["candidate_id"]
                event("witness_started", {"candidate_id": current_case})
                budget = core.Budget()
                case = {"candidate_id": current_case, "state": "STARTED"}
                try:
                    normalized = binding.generic_witness(candidate, p_sha, core, budget)
                    w_sha = hashlib.sha256(normalized).hexdigest()
                    put_once(directory, "WITNESS_" + str(current_case) + ".json",
                             normalized, core.LIMITS["witness_bytes"])
                    case["canonical_witness_sha256"] = w_sha
                    case["result"] = core.verify(
                        problem_raw, normalized, p_sha, w_sha, budget, event)
                    case["state"] = "COMPLETED"
                except (core.Rejected, core.LimitExceeded) as error:
                    case["state"] = "NOT_VERIFIED"
                    case["error"] = {"type": type(error).__name__, "code": str(error)}
                case["arithmetic_including_grid_precheck"] = budget.snapshot()
                put_once(directory, "CASE_" + str(current_case) + ".json", encode(case))
                result["cases"].append(case)
                event("witness_finished", {"candidate_id": current_case, "state": case["state"]})
                current_case = None
            result["status"] = ("COMPLETED_ACTUAL_ONE_REUSED_WITNESS_CHECK"
                                if all(c["state"] == "COMPLETED" for c in result["cases"])
                                else "COMPLETED_WITH_UNVERIFIED_CASES")
    except Exception as error:
        result["status"] = "NOT_VERIFIED"
        result["error"] = {"type": type(error).__name__, "code": str(error)[:1000]}
        if budget is not None:
            result["interrupted_arithmetic"] = budget.snapshot()
        if current_case is not None:
            result["interrupted_candidate_id"] = current_case

    finally:
        # No children exist. An external timeout of 60s / 140s is required.
        signal.signal(signal.SIGALRM, fail_signal)
        signal.alarm(10)
        try:
            for label, item in files.items():
                _raw, identity = read_pinned(item["path"], item["sha256"], item["cap"])
                if identity != item["identity"]:
                    raise ValueError("BOOKEND_IDENTITY_CHANGED_" + label)
            result["source_bookends_verified"] = bool(files)
            event("source_and_input_bookends_checked")
        except Exception as error:
            result["status"] = "NOT_VERIFIED"
            result["bookend_error"] = {"type": type(error).__name__,
                                      "code": str(error)[:1000]}
        result["input_and_source_files"] = files
        result["event_count_before_terminal"] = event_count
        usage = resource.getrusage(resource.RUSAGE_SELF)
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        result["cost"] = {
            "self_user_cpu_seconds_to_result_assembly": usage.ru_utime,
            "self_system_cpu_seconds_to_result_assembly": usage.ru_stime,
            "self_peak_rss_bytes": usage.ru_maxrss * 1024,
            "child_user_cpu_seconds": children.ru_utime,
            "child_system_cpu_seconds": children.ru_stime,
            "wall_entry_to_result_assembly_seconds": time.monotonic() - entry_time,
            "final_result_write_and_process_exit_excluded": True,
        }
        if args.mode == "actual":
            completed = {case["candidate_id"] for case in result["cases"]}
            result["uncompleted_candidate_ids"] = [
                name for name in ("reused-joint76-v1",) if name not in completed]
        try:
            put_once(directory, "RESULT.json", encode(result))
            event("terminal_result_fsynced", {"status": result["status"]})
            os.fsync(directory)
        finally:
            os.close(events)
            os.close(directory)
            signal.alarm(0)
    success = (result["source_bookends_verified"] and result["status"] in
               ("COMPLETED_GENERIC_WITNESS_CHECK", "COMPLETED_ACTUAL_ONE_REUSED_WITNESS_CHECK"))
    print(json.dumps({"run_id": args.run_id, "status": result["status"],
                      "source_bookends_verified": result["source_bookends_verified"]},
                     sort_keys=True))
    return 0 if success else 2

if __name__ == "__main__":
    raise SystemExit(main())
