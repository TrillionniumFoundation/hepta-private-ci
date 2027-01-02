"""Run the unchanged six groups once in a fresh, bounded worker; no automatic retry."""
import time
ENTRY = (time.perf_counter_ns(), time.process_time_ns())
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import traceback
import types
import unittest

STDLIB_IMPORT_NS = dict(wall_ns=time.perf_counter_ns()-ENTRY[0],
                       cpu_ns=time.process_time_ns()-ENTRY[1])
HERE = Path(__file__).resolve().parent
BASE_SHA = "1e7945fd66c0f3e7ab0bba68f7779c30b7498b7e83fef8e60786cbafb692c203"
BASE_NAMES = {"README.md", "SPEC.md", "STATIC_PARSE.json", "STATIC_REVIEW.md",
              "waterfill_exact.py", "verify_waterfill_exact.py",
              "test_waterfill_exact.py", "SOURCE_FREEZE.json"}
ADDED_NAMES = {"run_waterfill_once.py", "waterfill_run_audit.py", "RUNNER_SPEC.md",
               "RUNNER_STATIC_REVIEW.md", "RUNNER_STATIC_PARSE.json"}
TEST_METHODS = [
    "test_01_unconstrained_zero_floor_and_tie", "test_02_active_floors",
    "test_03_probability_scaled_counts_and_zero_row",
    "test_04_retention_after_floor_redistribution",
    "test_05_invalid_domains_and_budget_refusals", "test_06_independent_certificate_controls",
]
LIMITS = dict(wall_seconds=180, cpu_seconds=120, address_space_bytes=512*1024*1024,
              per_file_bytes=16*1024*1024, managed_bytes=32*1024*1024,
              single_capture_bytes=8*1024*1024, audited_calls=20000,
              emergency_bytes=64*1024, minimum_output_free_bytes=64*1024*1024)


def interval(start):
    return dict(wall_ns=time.perf_counter_ns()-start[0], cpu_ns=time.process_time_ns()-start[1])


def measured(phases, name, invoke):
    start = (time.perf_counter_ns(), time.process_time_ns())
    returned = False
    try:
        value = invoke()
        returned = True
        return value
    finally:
        phases[name] = dict(**interval(start), returned=returned)


def json_unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def no_constant(value):
    raise ValueError("nonfinite_json_constant")


def parse(raw):
    return json.loads(raw, object_pairs_hook=json_unique, parse_constant=no_constant)


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("short_output_write")
        stream.flush()
        os.fsync(stream.fileno())


def verify_sources(expected):
    if re.fullmatch("[0-9a-f]{64}", expected) is None:
        raise ValueError("expected_freeze_sha256_required")
    path = HERE/"RUNNER_SOURCE_FREEZE.json"
    if not 0 < path.stat().st_size <= 131072:
        raise ValueError("runner_freeze_byte_budget")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("runner_freeze_pin_mismatch")
    freeze = parse(raw)
    expected_keys = {"schema", "original_freeze_sha256", "files", "test_methods", "runtime_limits",
                     "authoring_status", "theory_source", "original_files_unchanged"}
    if type(freeze) is not dict or set(freeze) != expected_keys:
        raise ValueError("runner_freeze_fields")
    if (freeze["schema"] != "hepta.waterfill-once-runner-freeze.v1"
            or freeze["original_freeze_sha256"] != BASE_SHA
            or freeze["test_methods"] != TEST_METHODS or freeze["runtime_limits"] != LIMITS
            or freeze["original_files_unchanged"] is not True):
        raise ValueError("runner_freeze_identity")
    entries = freeze["files"]
    if type(entries) is not list or len(entries) != len(BASE_NAMES | ADDED_NAMES):
        raise ValueError("runner_file_coverage")
    sources = {}
    for item in entries:
        if type(item) is not dict or set(item) != {"path", "bytes", "lines", "sha256", "git_blob_sha1"}:
            raise ValueError("runner_file_identity_fields")
        name = item["path"]
        if type(name) is not str or name not in BASE_NAMES | ADDED_NAMES or name in sources:
            raise ValueError("runner_file_identity_path")
        if type(item["bytes"]) is not int or not 0 < item["bytes"] <= 1048576:
            raise ValueError("runner_source_byte_budget")
        file = HERE/name
        if file.stat().st_size != item["bytes"]:
            raise ValueError("runner_source_size_mismatch:"+name)
        content = file.read_bytes()
        if (hashlib.sha256(content).hexdigest() != item["sha256"]
                or len(content.decode("utf-8").splitlines()) != item["lines"]
                or hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest() != item["git_blob_sha1"]):
            raise ValueError("runner_source_bytes_mismatch:"+name)
        if name.endswith(".py") and item["lines"] >= 500:
            raise ValueError("runner_python_line_budget")
        sources[name] = content
    if set(sources) != BASE_NAMES | ADDED_NAMES or hashlib.sha256(sources["SOURCE_FREEZE.json"]).hexdigest() != BASE_SHA:
        raise ValueError("original_freeze_pin_mismatch")
    original = parse(sources["SOURCE_FREEZE.json"])
    if {x["path"] for x in original["files"]} != BASE_NAMES-{"SOURCE_FREEZE.json"}:
        raise ValueError("original_file_coverage")
    for item in original["files"]:
        content = sources[item["path"]]
        if len(content) != item["bytes"] or hashlib.sha256(content).hexdigest() != item["sha256"]:
            raise ValueError("original_file_bytes_mismatch")
    return freeze, sources


def load_checked(name, filename, sources):
    if name in sys.modules:
        raise RuntimeError("unexpected_preloaded_module:"+name)
    module = types.ModuleType(name)
    module.__file__ = str(HERE/filename)
    module.__package__ = ""
    sys.modules[name] = module
    try:
        exec(compile(sources[filename], module.__file__, "exec"), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def leaf_tests(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from leaf_tests(test)
        else:
            yield test


def worker(args):
    output = Path(args.output)
    marker = parse((output/"SUPERVISOR_START.json").read_bytes())
    if marker["freeze_sha256"] != args.freeze_sha256:
        raise ValueError("worker_launch_binding")
    write_new(output/"WORKER_START.json", dict(pid=os.getpid(), parent_pid=os.getppid(),
              freeze_sha256=args.freeze_sha256, status="started-not-yet-source-verified",
              wall_clock_ns=time.time_ns()))
    journal = None
    held_result = []
    phases = {"stdlib_imports": STDLIB_IMPORT_NS}
    report = dict(schema="hepta.waterfill-once-run-result.v1", status="failed",
                  scope="original-six-synthetic-groups-only", global_convergence_verified=False,
                  model_quality_evaluated=False, neural_backward_calls=0,
                  model_training_runs=0, new_labels_read=0, additional_consensus_credit=0,
                  actual_consumer_use="not-observed", native_payment="not-observed",
                  authorizes_native_adoption=False, authorizes_consensus_weight=False,
                  automatic_retry=False, numerical_profile_changed=False)
    try:
        if sys.platform != "linux":
            raise RuntimeError("linux_resource_accounting_required")
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_seconds"], LIMITS["cpu_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"], LIMITS["address_space_bytes"]))
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["per_file_bytes"], LIMITS["per_file_bytes"]))
        freeze, sources = measured(phases, "source_validation", lambda: verify_sources(args.freeze_sha256))
        write_new(output/"SOURCE_CHECK.json", dict(freeze_sha256=args.freeze_sha256,
                  files=freeze["files"], original_freeze_sha256=BASE_SHA, status="verified"))
        audit = measured(phases, "audit_import", lambda: load_checked("_waterfill_once_audit", "waterfill_run_audit.py", sources))
        journal = audit.Journal(output)
        journal.event("source_bytes_verified", original_freeze_sha256=BASE_SHA,
                      appended_freeze_sha256=args.freeze_sha256, files=len(sources))
        producer = measured(phases, "producer_import", lambda: load_checked("waterfill_exact", "waterfill_exact.py", sources))
        verifier = measured(phases, "verifier_import", lambda: load_checked("verify_waterfill_exact", "verify_waterfill_exact.py", sources))
        journal.install_all(producer, verifier)
        tests = measured(phases, "test_import", lambda: load_checked("_waterfill_once_tests", "test_waterfill_exact.py", sources))
        suite = unittest.defaultTestLoader.loadTestsFromModule(tests)
        actual_names = [test.id().rsplit(".", 1)[1] for test in leaf_tests(suite)]
        if actual_names != TEST_METHODS or suite.countTestCases() != 6:
            raise ValueError("original_six_test_groups_changed")
        fractions_module = sys.modules["fractions"]
        fraction_path = Path(fractions_module.__file__)
        report["runtime"] = dict(python=sys.version, platform=sys.platform,
            uname=list(os.uname()), fraction_module_path=str(fraction_path),
            fraction_source_sha256=hashlib.sha256(fraction_path.read_bytes()).hexdigest(),
            shared_fraction_infrastructure=True, source_modules_loaded_from_verified_bytes=True)
        report["test_methods"] = actual_names

        class AuditedResult(unittest.TextTestResult):
            def startTest(self, test):
                super().startTest(test)
                journal.test_id = test.id()
                self.case_start = audit.clock_pair()
                journal.event("test_begin", name=test.id())

            def addSuccess(self, test):
                super().addSuccess(test)
                journal.event("test_success", name=test.id())

            def addError(self, test, error):
                super().addError(test, error)
                journal.event("test_error", name=test.id(), error_type=error[0].__name__)
                if journal.faults:
                    self.stop()

            def addFailure(self, test, error):
                super().addFailure(test, error)
                journal.event("test_failure", name=test.id(), error_type=error[0].__name__)
                if journal.faults:
                    self.stop()

            def addSubTest(self, test, subtest, error):
                super().addSubTest(test, subtest, error)
                journal.event("subtest_end", name=str(subtest), successful=error is None)
                if journal.faults:
                    self.stop()

            def stopTest(self, test):
                journal.event("test_end", name=test.id(), timing=interval(self.case_start))
                self.stream.flush()
                super().stopTest(test)
                journal.test_id = None

        def result_factory(*values):
            result = AuditedResult(*values)
            held_result.append(result)
            return result

        with (output/"UNITTEST.log").open("x", encoding="utf-8") as log:
            start = audit.clock_pair()
            try:
                result = unittest.TextTestRunner(stream=log, verbosity=2, failfast=False,
                                                 resultclass=result_factory).run(suite)
            finally:
                phases["suite_including_audit_overhead"] = interval(start)
                log.flush()
                os.fsync(log.fileno())
        if (result.wasSuccessful() and result.testsRun == 6 and not result.skipped
                and not result.expectedFailures and not journal.faults and not journal.active):
            report["status"] = "passed"
    except BaseException as error:
        report["runner_error"] = dict(type=type(error).__name__, message=str(error),
                                      traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))
    finally:
        if held_result:
            result = held_result[-1]
            report["unittest"] = dict(tests_run=result.testsRun, errors=[(str(t), s) for t, s in result.errors],
                failures=[(str(t), s) for t, s in result.failures],
                skipped=[(str(t), s) for t, s in result.skipped],
                expected_failures=[(str(t), s) for t, s in result.expectedFailures],
                unexpected_successes=[str(t) for t in result.unexpectedSuccesses])
        else:
            report["unittest"] = dict(tests_run=0)
        if journal is not None:
            try:
                journal.restore()
                report["audit"] = journal.snapshot()
                journal.close()
            except BaseException as error:
                report["status"] = "failed"
                report["audit_finalization_error"] = dict(type=type(error).__name__, message=str(error))
        report["phases"] = phases
        report["worker_before_final_receipt"] = interval(ENTRY)
        report["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["worker_totals_exclude_own_final_receipt_persistence"] = True
    try:
        write_new(output/"WORKER_RESULT.json", report)
    except BaseException as error:
        print(json.dumps(dict(kind="worker_result_persistence_failed", report=report,
                              error_type=type(error).__name__, message=str(error)),
                         sort_keys=True, allow_nan=False), file=sys.stderr, flush=True)
        return 2
    print(json.dumps(dict(status=report["status"], tests_run=report["unittest"]["tests_run"],
                         output=str(output)), sort_keys=True), flush=True)
    return 0 if report["status"] == "passed" else 1


def supervisor(args):
    requested = Path(args.output)
    if not requested.is_absolute():
        raise ValueError("fresh_absolute_output_outside_sources_required")
    output = requested.resolve()
    if output == HERE or HERE in output.parents:
        raise ValueError("fresh_absolute_output_outside_sources_required")
    output.mkdir(exist_ok=False)
    write_new(output/"SUPERVISOR_START.json", dict(schema="hepta.waterfill-once-launch.v1",
        freeze_sha256=args.freeze_sha256, pid=os.getpid(), output=str(output),
        wall_clock_ns=time.time_ns(), automatic_retry=False, runtime_limits=LIMITS))
    report = dict(schema="hepta.waterfill-once-supervisor.v1", status="failed",
                  worker_started=False, timed_out=False, automatic_retry=False,
                  freeze_sha256=args.freeze_sha256, output=str(output), source_directory=str(HERE),
                  limits=LIMITS, stdlib_imports=STDLIB_IMPORT_NS)
    process = None
    try:
        if sys.platform != "linux":
            raise RuntimeError("linux_resource_accounting_required")
        start = (time.perf_counter_ns(), time.process_time_ns())
        try:
            verify_sources(args.freeze_sha256)
        finally:
            report["source_validation"] = interval(start)
        free = shutil.disk_usage(output).free
        report["output_available_bytes_before_worker"] = free
        if free < LIMITS["minimum_output_free_bytes"]:
            raise RuntimeError("output_filesystem_free_space_budget")
        command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                   "--worker", "--output", str(output), "--freeze-sha256", args.freeze_sha256]
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with (output/"WORKER_STDOUT.log").open("xb") as stdout, (output/"WORKER_STDERR.log").open("xb") as stderr:
            start = (time.perf_counter_ns(), time.process_time_ns())
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            report["worker_started"] = True
            report["worker_pid"] = process.pid
            try:
                returncode = process.wait(timeout=LIMITS["wall_seconds"])
            except subprocess.TimeoutExpired:
                report["timed_out"] = True
                process.kill()
                returncode = process.wait(timeout=10)
            finally:
                report["complete_child_observation"] = interval(start)
                report["complete_child_observation"]["launcher_cpu_ns_during_child"] = report["complete_child_observation"].pop("cpu_ns")
                after = resource.getrusage(resource.RUSAGE_CHILDREN)
                report["child_user_cpu_seconds"] = after.ru_utime-before.ru_utime
                report["child_system_cpu_seconds"] = after.ru_stime-before.ru_stime
                report["child_peak_rss_kib"] = after.ru_maxrss
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        report["returncode"] = returncode
        result_path = output/"WORKER_RESULT.json"
        if result_path.exists() and 0 < result_path.stat().st_size <= 2*1024*1024:
            outcome = parse(result_path.read_bytes())
            report["worker_report_status"] = outcome.get("status")
            report["tests_run"] = outcome.get("unittest", {}).get("tests_run")
            report["worker_report_sha256"] = hashlib.sha256(result_path.read_bytes()).hexdigest()
            if returncode == 0 and not report["timed_out"] and outcome.get("status") == "passed" and report["tests_run"] == 6:
                report["status"] = "passed"
        else:
            report["worker_report_status"] = "missing-or-incomplete"
    except BaseException as error:
        if process is not None and process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=10)
            except BaseException:
                report["worker_termination_unconfirmed"] = True
        report["error"] = dict(type=type(error).__name__, message=str(error),
                              traceback="".join(traceback.format_exception(type(error), error, error.__traceback__)))
    report["launcher_before_final_receipt"] = interval(ENTRY)
    report["launcher_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["launcher_totals_exclude_own_final_receipt_and_interpreter_startup"] = True
    try:
        write_new(output/"SUPERVISOR_RESULT.json", report)
    except BaseException as error:
        print(json.dumps(dict(kind="supervisor_result_persistence_failed", report=report,
                              error_type=type(error).__name__, message=str(error)),
                         sort_keys=True, allow_nan=False), file=sys.stderr, flush=True)
        return 2
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    return 0 if report["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        return worker(args) if args.worker else supervisor(args)
    except BaseException as error:
        print(json.dumps(dict(status="refused-before-worker-or-at-worker-start",
                              error_type=type(error).__name__, message=str(error)),
                         sort_keys=True, allow_nan=False), file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())



