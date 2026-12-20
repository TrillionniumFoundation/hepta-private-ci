"""One ROOT-owned execution of the frozen running-reward functional menu."""
import argparse
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import unittest

MENU_SHA256 = "7537b0a6e5eac59a8aae6abecb8664ce188b2ce0c2a9abcaad11ca4f51953ce7"
CORE_SHA256 = "25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71"
OLD_BRIDGE_SHA256 = "d4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6"
OUTPUT_FILE_CAP = 1048576
OUTPUT_TOTAL_CAP = 2097152
SEALING = False


class WorkLimit(KeyboardInterrupt):
    pass


def expired(signum, frame):
    if SEALING:
        raise SystemExit(124)
    which = "CPU" if signum == signal.SIGXCPU else "wall"
    raise WorkLimit("fixed running-reward work " + which + " budget")


def bounded(which, soft, hard):
    old_soft, old_hard = resource.getrlimit(which)
    new_hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
    new_soft = soft if old_soft == resource.RLIM_INFINITY else min(soft, old_soft)
    resource.setrlimit(which, (min(new_soft, new_hard), new_hard))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")


def write_raw(out, name, raw, outputs):
    require(len(raw) <= OUTPUT_FILE_CAP, "single output cap")
    require(sum(item["bytes"] for item in outputs) + len(raw) <= OUTPUT_TOTAL_CAP, "total output cap")
    with (out / name).open("xb") as stream:
        stream.write(raw)
    outputs.append({"name": name, **identity(raw)})


def write_json(out, name, value, outputs):
    write_raw(out, name, encoded(value), outputs)


def pin_bytes(row, retained):
    path = Path(row["path"])
    require(path.is_absolute() and not path.is_symlink(), "absolute nonsymlink pinned file required")
    raw = path.read_bytes()
    observed = identity(raw)
    require(all(observed[key] == row[key] for key in ("bytes", "sha256", "git_blob")), "frozen input pin mismatch: " + str(path))
    retained[str(path)] = raw
    return raw


def runtime_matches(row):
    executable = Path(sys.executable)
    raw = executable.read_bytes()
    require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"], "runtime executable identity")
    require(sys.version == row["version"], "runtime version")
    require(sorted(os.sched_getaffinity(0)) == [row["cpu_id"]], "one frozen allowed CPU required")
    return {"executable": str(executable), "bytes": len(raw), "sha256": row["sha256"], "version": sys.version, "allowed_cpus": sorted(os.sched_getaffinity(0))}


def no_torch_loaded():
    return not any(name == "torch" or name.startswith("torch.") for name in sys.modules)


def main():
    global SEALING
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    bounded(resource.RLIMIT_CPU, 10, 12)
    bounded(resource.RLIMIT_AS, 134217728, 134217728)
    bounded(resource.RLIMIT_FSIZE, OUTPUT_FILE_CAP, OUTPUT_FILE_CAP)
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.alarm(20)
    base = Path(__file__).resolve().parent
    out = base / "actual_one"
    out.mkdir(exist_ok=False)
    outputs, retained = [], {}
    state, test_result, specification = None, None, None
    log_stream = io.StringIO()
    work_error, runtime_record = None, None
    postimage_records = []
    try:
        input_path = Path(args.input)
        input_raw = input_path.read_bytes()
        require(hashlib.sha256(input_raw).hexdigest() == args.input_sha256, "INPUT SHA256 mismatch")
        retained[str(input_path.resolve())] = input_raw
        specification = json.loads(input_raw)
        require(specification["schema"] == "ndu_running_reward_adjoint_impl_v1_input", "input schema")
        require(specification["fixed_requests"] == {"accepted": 8, "rejected": 5, "probes": 2, "total": 15}, "fixed graph request counts")
        require(specification["work_budget"] == {"CPU_seconds": 10, "wall_seconds": 20, "memory_bytes": 134217728, "single_output_bytes": OUTPUT_FILE_CAP, "total_output_bytes": OUTPUT_TOTAL_CAP}, "original work budget")
        by_role = {}
        for row in specification["file_pins"]:
            require(row["role"] not in by_role, "duplicate input role")
            raw = pin_bytes(row, retained)
            by_role[row["role"]] = (row, raw)
        required = {"core_copy", "old_bridge_copy", "module", "tests", "runner", "menu", "budget", "original_core", "original_old_bridge"}
        require(required.issubset(by_role), "missing frozen input role")
        require(by_role["core_copy"][0]["sha256"] == by_role["original_core"][0]["sha256"] == CORE_SHA256, "original core bytes changed")
        require(by_role["old_bridge_copy"][0]["sha256"] == by_role["original_old_bridge"][0]["sha256"] == OLD_BRIDGE_SHA256, "original two-input bridge bytes changed")
        require(by_role["menu"][0]["sha256"] == MENU_SHA256, "original design menu changed")
        require(Path(by_role["runner"][0]["path"]).resolve() == Path(__file__).resolve(), "wrong runner subject")
        module_files = {
            "recursive_ndu_adjoint": "core_copy", "neural_ndu_bridge": "old_bridge_copy",
            "running_reward_bridge": "module", "test_running_reward_bridge": "tests",
        }
        for name, role in module_files.items():
            require(Path(by_role[role][0]["path"]).resolve() == base / (name + ".py"), "module must be local pinned copy")
        runtime_record = runtime_matches(specification["runtime"])
        require(no_torch_loaded(), "Torch must not be loaded")
        menu = json.loads(by_role["menu"][1])
        write_json(out, "ADMISSION.json", {
            "schema": "ndu_running_reward_adjoint_impl_v1_admission",
            "input": identity(input_raw), "file_pins": specification["file_pins"],
            "runtime": runtime_record, "fixed_requests": specification["fixed_requests"],
            "original_core_and_two_input_bridge_exactly_preserved": True,
            "Torch_loaded": False,
        }, outputs)
        sys.path.insert(0, str(base))
        cases = importlib.import_module("test_running_reward_bridge")
        for name, role in module_files.items():
            module = sys.modules[name]
            require(Path(module.__file__).resolve() == Path(by_role[role][0]["path"]).resolve(), "unexpected loaded module path")
        require(no_torch_loaded(), "candidate unexpectedly imported Torch")
        suite, state = cases.build_suite(menu)
        require(suite.countTestCases() == 14, "13 primary test objects plus one two-probe object")
        test_result = unittest.TextTestRunner(stream=log_stream, verbosity=2, failfast=False).run(suite)
        require(no_torch_loaded(), "Torch unexpectedly loaded during fixed menu")
    except BaseException as error:
        work_error = {"type": type(error).__name__, "message": str(error)}
    work_wall, work_cpu = time.monotonic_ns() - start_wall, time.process_time_ns() - start_cpu
    SEALING = True
    # No new graph requests are made during this bounded publication phase.
    signal.alarm(4)
    for path, raw in retained.items():
        try:
            current = Path(path).read_bytes()
            matches = current == raw
            postimage_records.append({"path": path, **identity(current), "same_bytes": matches})
            if not matches and work_error is None:
                work_error = {"type": "PostimageMismatch", "message": path}
        except BaseException as error:
            if isinstance(error, (SystemExit, KeyboardInterrupt)):
                raise
            postimage_records.append({"path": path, "same_bytes": False, "error": type(error).__name__ + ": " + str(error)})
            if work_error is None:
                work_error = {"type": "PostimageReadFailure", "message": path}
    events = [] if state is None else state.events
    records = [] if state is None else state.case_records
    counts = None if state is None else {
        "graph_requests": state.graph_requests, "graph_returns": state.graph_returns,
        "graph_errors": state.graph_errors, "expected_rejections": state.expected_rejections,
        "accepted_primary_passes": state.primary_passes, "probe_returns": state.probe_returns,
        "shared_three_Jacobian_contractions": state.shared_contractions,
    }
    expected_counts = {
        "graph_requests": 15, "graph_returns": 10, "graph_errors": 5,
        "expected_rejections": 5, "accepted_primary_passes": 8,
        "probe_returns": 2, "shared_three_Jacobian_contractions": 1,
    }
    tests_ok = (
        test_result is not None and test_result.wasSuccessful()
        and test_result.testsRun == 14 and not test_result.skipped
        and not test_result.expectedFailures and not test_result.unexpectedSuccesses
    )
    work_within_budget = work_cpu <= 10000000000 and work_wall <= 20000000000
    complete = work_error is None and tests_ok and counts == expected_counts and work_within_budget
    status = "COMPLETE_FIXED_RUNNING_REWARD_MENU" if complete else "INCOMPLETE_OR_FAILED_FIXED_RUNNING_REWARD_MENU"
    write_json(out, "CASE_RECORDS.json", {"schema": "ndu_running_reward_case_records_v1", "records": records}, outputs)
    write_json(out, "REQUEST_TRACE.json", {"schema": "ndu_running_reward_request_trace_v1", "events": events, "counts": counts, "expected_counts": expected_counts}, outputs)
    write_raw(out, "TEST_LOG.txt", log_stream.getvalue().encode("utf-8"), outputs)
    result = {
        "schema": "ndu_running_reward_adjoint_impl_v1_result", "status": status,
        "tests_run": 0 if test_result is None else test_result.testsRun,
        "failures": [] if test_result is None else [{"test": test.id(), "trace": trace} for test, trace in test_result.failures],
        "errors": [] if test_result is None else [{"test": test.id(), "trace": trace} for test, trace in test_result.errors],
        "skipped": [] if test_result is None else [{"test": test.id(), "reason": reason} for test, reason in test_result.skipped],
        "counts": counts, "expected_counts": expected_counts, "work_error": work_error,
        "work_CPU_nanoseconds": work_cpu, "work_wall_nanoseconds": work_wall,
        "work_within_original_budget": work_within_budget,
        "maximum_resident_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "max_analytic_absolute_error": None if state is None else state.max_analytic_error,
        "max_implicit_residual": None if state is None else state.max_residual,
        "shared_parameter_gradient": None if state is None else state.shared_baseline,
        "central_difference": None if state is None else state.central_difference,
        "profiles_fixed": True, "random_edge_rewards_supported": False,
        "training_steps": 0, "Torch_loaded": not no_torch_loaded(),
        "H_or_native_calls": 0, "strict_real_certificate": False,
        "all_original_quality_constraints_or_global_optimum_claim": False,
    }
    write_json(out, "RESULT.json", result, outputs)
    write_json(out, "READBACK.json", {"schema": "ndu_running_reward_readback_v1", "postimages": postimage_records, "all_same_bytes": all(row["same_bytes"] for row in postimage_records)}, outputs)
    manifest = {
        "schema": "ndu_running_reward_manifest_v1", "status": status,
        "payloads": list(outputs), "payload_count": len(outputs),
        "payload_bytes": sum(item["bytes"] for item in outputs),
    }
    write_json(out, "MANIFEST.json", manifest, outputs)
    signal.alarm(0)
    print(json.dumps({"status": status, "counts": counts, "outputs": outputs}))
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
