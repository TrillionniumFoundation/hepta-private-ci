"""Single-use launcher for the archived, read-only coverage diagnostic.

The parent performs metadata/file-byte gates only. A single bounded child checks
actual package/threadpool versions before running the frozen diagnostic once.
No network, model, optimizer, retries, or mutation of archived input files.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import runpy
import signal
import subprocess
import sys
import time
import traceback

FREEZE_SCHEMA = "pft.functional-kl.coverage-diagnostic-source-freeze.v1"
PROTOCOL_SCHEMA = "pft.functional-kl.exposed-coverage-diagnostic-protocol.v1"
REQUIRED = {"analyze_archived_transfer.py", "execute_registered.py", "PROTOCOL.json"}
REGISTERED_PYTHON = "/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python"
ORIGINAL_RESULTS_SHA256 = "a24e332bf221a736ffb75d79a77c27380c94d3946d990aa13597cc63da4f1c84"
ORIGINAL_SOURCE_COMMIT = "d7fb3b6e42feeb627d45b7c5c96c590ca4bcd1d6"
THREAD_ENV = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def require_hex(value, length, name):
    require(isinstance(value, str) and len(value) == length
            and all(c in "0123456789abcdef" for c in value), name + ": invalid identity")


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, value):
    raw = json_bytes(value)
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def hash_file(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def scoped_path(root, relative):
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts, "unsafe relative frozen path")
    result = (root / path).resolve()
    require(result.is_relative_to(root.resolve()), "frozen file escapes its root")
    return result


def verify_record(root, entry):
    path = scoped_path(root, entry["path"])
    size, sha = hash_file(path)
    require(size == entry["bytes"] and sha == entry["sha256"],
            "frozen bytes differ: " + entry["path"] + "; expected "
            + str(entry["bytes"]) + "/" + entry["sha256"] + "; observed " + str(size) + "/" + sha)
    return {"path": str(path), "relative_path": entry["path"], "bytes": size, "sha256": sha}


def safe_recheck(records):
    observed = []
    for record in records:
        item = {"path": record["path"], "expected_bytes": record["bytes"],
                "expected_sha256": record["sha256"], "passed": False}
        try:
            size, sha = hash_file(record["path"])
            item.update(bytes=size, sha256=sha, passed=size == record["bytes"] and sha == record["sha256"])
        except BaseException as error:
            item.update(error_type=type(error).__name__, error=str(error))
        observed.append(item)
    return observed


def verify_freeze(directory, expected_sha):
    require_hex(expected_sha, 64, "source-freeze SHA256")
    root = Path(directory).resolve()
    path = root / "SOURCE_FREEZE.json"
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_sha, "authoritative source freeze differs")
    freeze = json.loads(raw)
    require(freeze["schema"] == FREEZE_SCHEMA, "source-freeze schema differs")
    names = [entry["path"] for entry in freeze["files"]]
    require(len(names) == len(set(names)) and REQUIRED.issubset(names), "source-freeze file set incomplete")
    require("SOURCE_FREEZE.json" not in names, "source freeze cannot contain itself")
    records = [verify_record(root, entry) for entry in freeze["files"]]
    records.append({"path": str(path), "relative_path": "SOURCE_FREEZE.json", "bytes": len(raw),
                    "sha256": expected_sha})
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    require(protocol["schema"] == PROTOCOL_SCHEMA, "protocol schema differs")
    require(protocol["source_original_commit"] == ORIGINAL_SOURCE_COMMIT, "original source identity differs")
    require(protocol["results"]["sha256"] == ORIGINAL_RESULTS_SHA256, "original RESULTS identity differs")
    fixed = {"fixed_arms": [0, .1, 1, 10], "primary_original_kappa": 10,
             "original_quality_guard": .01, "original_probability_floor": .95,
             "original_probability_tolerance": 0, "svd_relative_rank_threshold": 1e-10,
             "metric_absolute_tolerance_for_reconstruction_only": 1e-10}
    require(all(protocol[name] == value for name, value in fixed.items()), "original quality/rank/arm contract changed")
    settings = protocol["execution"]
    expected = {"host": "rog", "python": REGISTERED_PYTHON, "python_version": "3.12.3",
                "numpy_version": "2.3.5", "threadpoolctl_version": "3.6.0",
                "blas_threads": 1, "timeout_seconds": 120, "cpu_quota_percent": 100,
                "memory_max_bytes": 1024**3, "nice": 15, "output_budget_bytes": 2 * 1024**2,
                "cpu_affinity_count": 1, "cpu_seconds": 120}
    require(all(settings[name] == value for name, value in expected.items()), "registered execution limits differ")
    return protocol, records


def verify_inputs(inputs, protocol):
    root = Path(inputs).resolve()
    entries = protocol["inputs"]
    require(len(entries) == 10 and len({r["path"] for r in entries}) == 10, "exact ten NPZ inputs required")
    require(all(row["path"].endswith(".npz") for row in entries), "registered NPZ input set differs")
    result_record = verify_record(root, protocol["results"])
    result = json.loads(Path(result_record["path"]).read_text())
    require(result["source_commit"] == ORIGINAL_SOURCE_COMMIT and result["complete"]
            and not result["scientific_success"], "original complete failed study identity differs")
    require([arm["kappa"] for arm in result["arms"]] == [0, .1, 1, 10] and result["primary_kappa"] == 10,
            "original four-arm registration differs")
    original = ([result["design_evidence"], result["shared_parent_evidence"]]
                + [row["candidate"] for row in result["numerical_records"]]
                + [row["evidence"] for row in result["arms"]])
    require(len(original) == 10 and len({row["path"] for row in original}) == 10, "original input registry differs")
    by_path = {row["path"]: row for row in original}
    require(set(by_path) == {row["path"] for row in entries}, "protocol/original input paths differ")
    for row in entries:
        expected = by_path[row["path"]]
        require(all(row[key] == expected[key] for key in ("path", "bytes", "sha256", "arrays")),
                "protocol/original member identities differ: " + row["path"])
    # No np.load here: the diagnostic checks bound member identities before using values.
    return [result_record] + [verify_record(root, entry) for entry in entries]


def environment_gate(protocol):
    execution = protocol["execution"]
    require(Path(sys.executable).is_absolute()
            and os.path.abspath(sys.executable) == execution["python"],
            "exact absolute registered venv Python path differs")
    expected_prefix = str(Path(execution["python"]).parent.parent)
    require(os.path.abspath(sys.prefix) == expected_prefix
            and os.path.abspath(sys.base_prefix) != expected_prefix,
            "registered venv prefix differs; same resolved base binary is insufficient")
    require(platform.python_version() == execution["python_version"], "registered Python version differs")
    versions = {name: importlib.metadata.version(name) for name in ("numpy", "threadpoolctl")}
    require(versions["numpy"] == execution["numpy_version"]
            and versions["threadpoolctl"] == execution["threadpoolctl_version"], "registered package metadata differs")
    affinity = sorted(os.sched_getaffinity(0))
    require(bool(affinity), "no allowed logical CPU")
    return {"python_executable": sys.executable, "resolved_executable": str(Path(sys.executable).resolve()),
            "python_version": platform.python_version(), "venv_prefix": sys.prefix,
            "base_prefix": sys.base_prefix, "expected_venv_prefix": expected_prefix,
            "package_metadata": versions,
            "allowed_affinity": affinity, "platform": platform.platform(),
            "NPZ_array_values_read": 0}


def worker(registration_path, registration_sha):
    path = Path(registration_path).resolve()
    raw = path.read_bytes()
    require_hex(registration_sha, 64, "registration")
    require(hashlib.sha256(raw).hexdigest() == registration_sha, "worker registration differs")
    registration = json.loads(raw)
    output, source = Path(registration["output_directory"]).resolve(), Path(__file__).resolve().parent
    require(path == output / "RUN_REGISTRATION.json" and source == Path(registration["source_directory"]).resolve(),
            "worker source/output registration differs")
    started, cpu = time.monotonic(), time.process_time()
    terminal = {"schema": "pft.functional-kl.coverage-bootstrap-terminal.v1",
                "complete": False, "diagnostic_exit_code": None, "diagnostic_dispatch_attempts": 0,
                "registration_sha256": registration_sha, "new_model_calls": 0,
                "new_solver_calls": 0, "new_parameter_fits": 0, "automatic_retries": 0}
    write_new(output / "WORKER_STARTED.json", {**terminal, "pid": os.getpid(),
              "unix_time": time.time(), "python_executable": sys.executable})
    try:
        protocol, sources = verify_freeze(source, registration["source_freeze_sha256"])
        require(sources == registration["sources_before"], "worker source identities differ from launch")
        inputs = verify_inputs(Path(registration["input_root"]), protocol)
        require(inputs == registration["inputs_before"], "worker input identities differ from launch")
        metadata = environment_gate(protocol)
        settings = protocol["execution"]
        require(os.sched_getaffinity(0) == {registration["selected_cpu"]}, "worker CPU affinity differs")
        require(resource.getrlimit(resource.RLIMIT_AS) == (settings["memory_max_bytes"], settings["memory_max_bytes"]),
                "worker address-space limit differs")
        require(resource.getrlimit(resource.RLIMIT_CPU) == (settings["cpu_seconds"], settings["cpu_seconds"]),
                "worker CPU-seconds limit differs")
        require(os.getpriority(os.PRIO_PROCESS, 0) == settings["nice"], "worker nice differs")
        require(all(os.environ.get(name) == "1" for name in THREAD_ENV), "thread environment differs")
        import numpy as np
        import threadpoolctl
        require(np.__version__ == settings["numpy_version"]
                and threadpoolctl.__version__ == settings["threadpoolctl_version"],
                "loaded package versions differ from registration")
        with threadpoolctl.threadpool_limits(limits=1):
            pools = threadpoolctl.threadpool_info()
            require(bool(pools) and all(pool["num_threads"] == 1 for pool in pools),
                    "actual BLAS threadpool limits not confirmed")
            write_new(output / "WORKER_ENVIRONMENT.json", {
                **metadata, "loaded_numpy_version": np.__version__,
                "loaded_threadpoolctl_version": threadpoolctl.__version__,
                "threadpools": pools, "selected_cpu": registration["selected_cpu"],
                "RLIMIT_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                "RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                "nice": os.getpriority(os.PRIO_PROCESS, 0),
                "preflight_NPZ_array_values_read": 0})
            argv = [str(source / "analyze_archived_transfer.py"), "--inputs", registration["input_root"],
                    "--output", str(output / "diagnostic")]
            write_new(output / "DIAGNOSTIC_DISPATCH.json",
                      {"argv": argv, "registration_sha256": registration_sha,
                       "dispatch_attempt": 1, "new_model_calls": 0, "new_solver_calls": 0})
            terminal["diagnostic_dispatch_attempts"] = 1
            previous_argv = sys.argv
            sys.argv = argv
            try:
                runpy.run_path(argv[0], run_name="__main__")
                code = 0
            except SystemExit as error:
                code = 0 if error.code is None else error.code
                require(type(code) is int, "diagnostic exited with a non-integer status")
            finally:
                sys.argv = previous_argv
            terminal["diagnostic_exit_code"] = code
            terminal["complete"] = True
            terminal["threadpools_after"] = threadpoolctl.threadpool_info()
            terminal["threadpools_stayed_single"] = all(
                pool["num_threads"] == 1 for pool in terminal["threadpools_after"])
            terminal["status"] = "returned" if terminal["threadpools_stayed_single"] else "threadpool_rejected"
    except BaseException as error:
        terminal.update(status="bootstrap_or_diagnostic_error", error_type=type(error).__name__,
                        error=str(error), traceback=traceback.format_exc())
    finally:
        terminal["cold_worker_body_wall_seconds"] = time.monotonic() - started
        terminal["worker_body_CPU_seconds"] = time.process_time() - cpu
        terminal["timing_excludes_initial_stdlib_import_and_registration_parse"] = True
        write_new(output / "WORKER_TERMINAL.json", terminal)
    return 0 if (terminal["complete"] and terminal["diagnostic_exit_code"] == 0
                 and terminal.get("threadpools_stayed_single")) else 2


def stop_owned_child(child):
    if child is not None and child.poll() is None:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            child.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()


def controller(args):
    source = Path(__file__).resolve().parent
    inputs, output = Path(args.inputs), Path(args.output)
    require(inputs.is_absolute() and output.is_absolute(), "absolute input/output paths required")
    inputs, output = inputs.resolve(), output.resolve()
    require(inputs.is_dir(), "archived input root missing")
    require(not output.is_relative_to(inputs) and not inputs.is_relative_to(output),
            "new output must be separate from archived input tree")
    require(not output.is_relative_to(source) and not source.is_relative_to(output),
            "new output must be separate from frozen source tree")
    require(args.run_id and len(args.run_id) <= 128
            and all(c in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in args.run_id), "stable run id required")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    report = {"schema": "pft.functional-kl.coverage-controller-terminal.v1",
              "run_id": args.run_id, "source_commit": args.source_commit,
              "source_freeze_sha256": args.source_freeze_sha256,
              "operator_launches": 1, "worker_launch_attempts": 0, "worker_launches": 0,
              "diagnostic_dispatch_attempts": 0, "unknown_dispatch_not_assumed_zero": True,
              "automatic_retries": 0,
              "diagnostic_checks_passed": False, "original_scientific_success": False,
              "new_model_calls": 0, "new_solver_calls": 0, "new_parameter_fits": 0,
              "new_holdout_evaluation": False, "complete": False}
    write_new(output / "CONTROLLER_STARTED.json", {**report, "unix_time": time.time(),
              "argv": sys.argv, "input_root": str(inputs), "output_directory": str(output)})
    child, sources_before, inputs_before, protocol = None, [], [], None
    previous_handlers = {}

    def interrupted(signum, frame):
        raise InterruptedError("controller received signal " + str(signum))

    for signum in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[signum] = signal.signal(signum, interrupted)
    try:
        require_hex(args.source_commit, 40, "published source commit")
        protocol, sources_before = verify_freeze(source, args.source_freeze_sha256)
        environment = environment_gate(protocol)
        inputs_before = verify_inputs(inputs, protocol)
        chosen_cpu = environment["allowed_affinity"][0]
        settings = protocol["execution"]
        registration = {"schema": "pft.functional-kl.coverage-run-registration.v1",
                        "run_id": args.run_id, "source_commit": args.source_commit,
                        "source_freeze_sha256": args.source_freeze_sha256,
                        "source_directory": str(source), "input_root": str(inputs),
                        "output_directory": str(output), "selected_cpu": chosen_cpu,
                        "sources_before": sources_before, "inputs_before": inputs_before,
                        "environment": environment, "execution": settings,
                        "preflight_NPZ_array_values_read": 0}
        registration_sha = write_new(output / "RUN_REGISTRATION.json", registration)
        write_new(output / "PREFLIGHT.json", {"passed": True, "source_files": len(sources_before),
                  "bound_original_results_plus_NPZ_files": len(inputs_before), "NPZ_array_values_read": 0,
                  "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu})
        for name in ("PROTOCOL.json", "SOURCE_FREEZE.json"):
            with (output / (name[:-5] + "_USED.json")).open("xb") as stream:
                stream.write((source / name).read_bytes())
        env = os.environ.copy()
        env.update({name: "1" for name in THREAD_ENV})
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", PYTHONHASHSEED="0")
        argv = [settings["python"], "-B", str(source / "execute_registered.py"), "--worker-registration",
                str(output / "RUN_REGISTRATION.json"), "--worker-registration-sha256", registration_sha]

        def child_limits():
            resource.setrlimit(resource.RLIMIT_AS, (settings["memory_max_bytes"], settings["memory_max_bytes"]))
            resource.setrlimit(resource.RLIMIT_CPU, (settings["cpu_seconds"], settings["cpu_seconds"]))
            os.sched_setaffinity(0, {chosen_cpu})
            os.setpriority(os.PRIO_PROCESS, 0, settings["nice"])

        write_new(output / "WORKER_LAUNCH.json", {"argv": argv, "selected_cpu": chosen_cpu,
                  "registration_sha256": registration_sha, "execution": settings,
                  "environment_overrides": {name: env[name] for name in
                    THREAD_ENV + ("PYTHONDONTWRITEBYTECODE", "PYTHONNOUSERSITE", "PYTHONHASHSEED")},
                  "single_CPU_enforcement": "one logical CPU affinity; no claim of independent CFS-controller installation",
                  "memory_enforcement": "child RLIMIT_AS; not an aggregate cgroup MemoryMax measurement"})
        usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        cold_start = time.monotonic()
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            report["worker_launch_attempts"] = 1
            report["diagnostic_dispatch_attempts"] = None
            child = subprocess.Popen(argv, cwd=source, env=env, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, start_new_session=True, preexec_fn=child_limits)
            report.update(worker_launches=1, worker_pid=child.pid)
            try:
                code = child.wait(timeout=settings["timeout_seconds"])
                report["timed_out"] = False
            except subprocess.TimeoutExpired:
                report["timed_out"] = True
                stop_owned_child(child)
                code = child.returncode
        report["worker_exit_code"] = code
        report["worker_cold_wall_seconds"] = time.monotonic() - cold_start
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report["worker_CPU_seconds"] = (usage.ru_utime + usage.ru_stime -
                                        usage_before.ru_utime - usage_before.ru_stime)
        report["worker_max_RSS_KiB_linux"] = usage.ru_maxrss
        paths = {"worker": output / "WORKER_TERMINAL.json",
                 "diagnostic": output / "diagnostic" / "RESULTS.json",
                 "finished": output / "diagnostic" / "FINISHED.json"}
        returned = {}
        for key, path in paths.items():
            if path.is_file():
                returned[key] = json.loads(path.read_text())
                size, sha = hash_file(path)
                report[key + "_terminal_identity"] = {"path": str(path.relative_to(output)), "bytes": size, "sha256": sha}
            else:
                report[key + "_terminal_missing"] = True
        report["derived_output_identity_passed"] = False
        if "diagnostic" in returned and "derived_arrays" in returned["diagnostic"]:
            try:
                derived = returned["diagnostic"]["derived_arrays"]
                observed_derived = verify_record(output / "diagnostic", derived)
                report["derived_output_identity"] = observed_derived
                report["derived_output_identity_passed"] = True
            except BaseException as error:
                report["derived_output_identity_error"] = repr(error)
        report["finished_binds_results"] = bool(
            "finished" in returned and "diagnostic" in returned
            and returned["finished"].get("results_sha256") ==
                report["diagnostic_terminal_identity"]["sha256"])
        report["diagnostic_returned"] = bool(
            "worker" in returned and returned["worker"].get("complete")
            and returned["worker"].get("diagnostic_exit_code") == 0)
        report["diagnostic_dispatch_attempts"] = (
            returned["worker"].get("diagnostic_dispatch_attempts") if "worker" in returned else None)
        report["unknown_dispatch_not_assumed_zero"] = True
        report["diagnostic_checks_passed"] = bool(
            code == 0 and not report["timed_out"] and report["diagnostic_returned"]
            and "diagnostic" in returned and returned["diagnostic"].get("complete")
            and returned["diagnostic"].get("all_checks_passed")
            and "finished" in returned and returned["finished"].get("all_checks_passed")
            and returned["finished"].get("output_budget_passed")
            and report["finished_binds_results"] and report["derived_output_identity_passed"])
        report["complete"] = True
        report["status"] = "worker_returned"
    except BaseException as error:
        stop_owned_child(child)
        report.update(status="controller_or_worker_error", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
        if child is not None:
            report["worker_exit_code"] = child.returncode
    finally:
        report["source_identities_after"] = safe_recheck(sources_before)
        report["input_identities_after"] = safe_recheck(inputs_before)
        report["sources_unchanged"] = bool(sources_before) and all(x["passed"] for x in report["source_identities_after"])
        report["inputs_unchanged"] = bool(inputs_before) and all(x["passed"] for x in report["input_identities_after"])
        report["diagnostic_checks_passed"] = bool(report["diagnostic_checks_passed"]
                                                   and report["sources_unchanged"] and report["inputs_unchanged"])
        report["controller_wall_seconds"] = time.monotonic() - started
        report["controller_CPU_seconds"] = time.process_time() - cpu
        report["preflight_and_postcheck_outside_worker_timeout"] = True
        report["timeout_termination_grace_seconds"] = 2
        try:
            used = sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
            limit = 2 * 1024**2 if protocol is None else protocol["execution"]["output_budget_bytes"]
            before_budget_passed = report["diagnostic_checks_passed"]
            report.update(output_bytes_before_terminal=used, output_budget_bytes=limit,
                          output_budget_passed=True, output_bytes_including_terminal=0)
            for _ in range(16):
                prospective = used + len(json_bytes(report))
                passed = prospective <= limit
                combined = bool(before_budget_passed and passed)
                if (report["output_bytes_including_terminal"] == prospective
                        and report["output_budget_passed"] == passed
                        and report["diagnostic_checks_passed"] == combined):
                    break
                report["output_bytes_including_terminal"] = prospective
                report["output_budget_passed"] = passed
                report["diagnostic_checks_passed"] = combined
            else:
                raise ValueError("terminal output-byte accounting did not stabilize")
        except BaseException as error:
            report.update(output_budget_passed=False, diagnostic_checks_passed=False,
                          output_accounting_error=repr(error))
        write_new(output / "CONTROLLER_TERMINAL.json", report)
        for signum, previous in previous_handlers.items():
            signal.signal(signum, previous)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0 if report["diagnostic_checks_passed"] else 2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit")
    parser.add_argument("--source-freeze-sha256")
    parser.add_argument("--run-id")
    parser.add_argument("--inputs")
    parser.add_argument("--output")
    parser.add_argument("--worker-registration")
    parser.add_argument("--worker-registration-sha256")
    args = parser.parse_args()
    if args.worker_registration is not None:
        require(args.worker_registration_sha256 is not None
                and all(getattr(args, name) is None for name in
                        ("source_commit", "source_freeze_sha256", "run_id", "inputs", "output")),
                "worker-only registration arguments required")
        return worker(args.worker_registration, args.worker_registration_sha256)
    require(args.worker_registration_sha256 is None
            and all(getattr(args, name) is not None for name in
                    ("source_commit", "source_freeze_sha256", "run_id", "inputs", "output")),
            "registered controller arguments required")
    return controller(args)


if __name__ == "__main__":
    raise SystemExit(main())
