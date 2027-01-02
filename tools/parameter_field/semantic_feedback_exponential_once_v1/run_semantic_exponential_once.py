"""One root-authorized, frozen seven-group run; cooperative one-shot guards."""
import argparse
import builtins
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import types
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
SCHEMA = "semantic-exponential-once-v1"
SOURCE_FREEZE_SHA = "564b9e5f4dc1c709b9b062225e8833db0d2b02cdc083170e4b9cdd09ed872740"
LIMITS = {"wall_seconds": 180, "cpu_soft_seconds": 120, "cpu_hard_seconds": 125,
          "address_space_bytes": 805306368, "single_file_bytes": 134217728,
          "minimum_free_bytes": 268435456, "maximum_archive_input_bytes": 100663296}
MODULES = {
    "reference": ("gaussian_dyadic_reference", "frozen_dependencies/gaussian_dyadic_reference.py"),
    "profile": ("semantic_exponential_profile", "semantic_exponential_profile.py"),
    "storage": ("semantic_exponential_storage", "semantic_exponential_storage.py"),
    "fixtures": ("semantic_exponential_fixtures", "semantic_exponential_fixtures.py"),
    "tests": ("test_semantic_exponential_profile", "test_semantic_exponential_profile.py"),
}
SCIENCE_PINS = {
    "frozen_dependencies/gaussian_dyadic_reference.py": "8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c",
    "semantic_exponential_profile.py": "167a48862a6c8b4b943b090d936fe85b65157b1d83a26c65240eec5585f5cd8a",
    "semantic_exponential_storage.py": "39d487e7f991bc8179541db8b76a23ed275e214afe7620f5eede179d40ff3bca",
    "semantic_exponential_fixtures.py": "911583676c9cb9bd9e7b14668d91074f7a0740528695cc6538c937e91771844e",
    "test_semantic_exponential_profile.py": "d0520f005e4200a0a562ebe15af67103fd8bb951bc5375ff12b12e0d38253f19",
}
SOURCE_EXTRA = {"SEMANTIC_EXPONENTIAL_PROFILE_PROOF_ZH.md",
                "SEMANTIC_EXPONENTIAL_PROFILE_SPEC_V1_ZH.md", "STATIC_PARSE.json",
                "PREPARATION_RECEIPT.json"}
RUN_FILES = {"semantic_once_audit.py", "run_semantic_exponential_once.py",
             "check_semantic_once_metadata.py", "SEMANTIC_EXPONENTIAL_ONCE_SPEC_V1_ZH.md",
             "RUNNER_STATIC_PARSE.json", "RUNNER_PREPARATION_RECEIPT.json"}
TESTS = (
    "test_01_exact_semantic_feedback", "test_02_time_and_shared_gradient",
    "test_03_accepted_saved_candidate", "test_04_merit_and_retention_rejections",
    "test_05_zero_weight_noop", "test_06_profile_and_budget_refusals",
    "test_07_strict_storage_roundtrip_and_refusals",
)


def clock():
    return time.perf_counter_ns(), time.process_time_ns()


def timing(start):
    return {"wall_ns": time.perf_counter_ns()-start[0], "cpu_ns": time.process_time_ns()-start[1]}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded_read(path, limit=262144):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit:
        raise ValueError("bounded file read exceeded: "+str(path))
    return raw


def write_new(path, value, raw=False, sync=True):
    data = value if raw else (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(data) > LIMITS["single_file_bytes"]:
        raise ValueError("evidence single-file limit")
    with Path(path).open("xb") as stream:
        if stream.write(data) != len(data):
            raise OSError("short evidence write")
        stream.flush()
        if sync:
            os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}


def verify_sources(args):
    freeze_raw = bounded_read(HERE/"EXECUTION_FREEZE.json")
    if digest(freeze_raw) != args.freeze_sha256:
        raise ValueError("execution freeze SHA differs")
    freeze = json.loads(freeze_raw)
    if (freeze["schema"] != "semantic-exponential-once-source-v1" or freeze["limits"] != LIMITS
            or freeze["scientific_source_freeze_sha256"] != SOURCE_FREEZE_SHA
            or set(freeze["files"]) != RUN_FILES):
        raise ValueError("execution contract differs")
    source_root = Path(args.source_root).resolve()
    source_freeze_raw = bounded_read(source_root/"SOURCE_FREEZE.json")
    if digest(source_freeze_raw) != SOURCE_FREEZE_SHA:
        raise ValueError("scientific SOURCE_FREEZE differs")
    source_freeze = json.loads(source_freeze_raw)
    entries = {x["path"]: x for x in source_freeze["files"]}
    if len(entries) != len(source_freeze["files"]) or set(entries) != set(SCIENCE_PINS)|SOURCE_EXTRA:
        raise ValueError("scientific file coverage differs")
    contents, identities = {}, {}
    for name, entry in freeze["files"].items():
        raw = bounded_read(HERE/name)
        if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
            raise ValueError("runner source differs: "+name)
        contents["once/"+name], identities["once/"+name] = raw, digest(raw)
    for name, entry in entries.items():
        raw = bounded_read(source_root/name)
        if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
            raise ValueError("scientific source differs: "+name)
        if name in SCIENCE_PINS and digest(raw) != SCIENCE_PINS[name]:
            raise ValueError("fixed scientific pin differs: "+name)
        contents["science/"+name], identities["science/"+name] = raw, digest(raw)
    for name, raw in (("once/EXECUTION_FREEZE.json", freeze_raw),
                      ("science/SOURCE_FREEZE.json", source_freeze_raw)):
        contents[name], identities[name] = raw, digest(raw)
    return identities, contents


def load_private(contents):
    modules, public = {}, {}
    original_import = builtins.__import__
    names = {x[0] for x in MODULES.values()}
    def private_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and name in public:
            return public[name]
        if name in names or name.split(".")[0] in ("numpy", "scipy", "torch", "jax", "tensorflow"):
            raise ImportError("unverified scientific import: "+name)
        return original_import(name, globals, locals, fromlist, level)
    order = [("audit", "semantic_once_audit", "once/semantic_once_audit.py")]
    order += [(key, name, "science/"+path) for key, (name, path) in MODULES.items()]
    for key, name, path in order:
        alias = "_pft_semantic_once_"+key
        if alias in sys.modules:
            raise RuntimeError("fresh worker required")
        module = types.ModuleType(alias)
        module.__file__, module.__package__ = path, ""
        module.__builtins__ = dict(vars(builtins), __import__=private_import)
        sys.modules[alias] = module
        exec(compile(contents[path], path, "exec"), module.__dict__)
        modules[key], public[name] = module, module
    return modules


class TextStream:
    def __init__(self, stream):
        self.stream = stream
    def write(self, text):
        return self.stream.write(text)
    def flush(self):
        self.stream.flush()
    def writeln(self, text=""):
        self.stream.write(text+"\n")


class TraceResult(unittest.TextTestResult):
    def __init__(self, stream, descriptions, verbosity, journal):
        super().__init__(stream, descriptions, verbosity)
        self.journal, self.rows, self.started = journal, [], None
        self.subtests_passed = self.subtests_failed = 0

    def startTest(self, test):
        super().startTest(test)
        self.started = clock()
        self.journal.test_id = test._testMethodName
        self.rows.append({"name": test._testMethodName, "status": "running"})
        self.journal.event("test_started", name=test._testMethodName)

    def addSuccess(self, test):
        self.rows[-1]["status"] = "passed"
        self.journal.event("test_passed", name=test._testMethodName)
        super().addSuccess(test)

    def _exception(self, kind, test, error):
        self.rows[-1]["status"] = kind
        value = {"type": type(error[1]).__name__, "message": str(error[1]),
                 "args": error[1].args, "attributes": vars(error[1]),
                 "traceback": "".join(traceback.format_exception(*error))}
        reference = self.journal.capture(0, "unittest_"+kind, value)
        self.rows[-1]["exception_capture"] = reference
        self.journal.event("test_"+kind, name=test._testMethodName, exception_capture=reference)
        if self.journal.faults:
            self.stop()

    def addFailure(self, test, err):
        self._exception("failed_assertion", test, err)
        super().addFailure(test, err)

    def addError(self, test, err):
        self._exception("raised_error", test, err)
        super().addError(test, err)

    def addSubTest(self, test, subtest, err):
        if err is None:
            self.subtests_passed += 1
        else:
            self.subtests_failed += 1
            self._exception("failed_subtest", test, err)
        self.journal.event("subtest_completed", description=str(subtest), success=err is None)
        super().addSubTest(test, subtest, err)

    def stopTest(self, test):
        self.rows[-1]["inclusive_cost"] = timing(self.started)
        self.journal.event("test_finished", name=test._testMethodName, status=self.rows[-1]["status"])
        if test._testMethodName == TESTS[2]:
            self.journal.checkpoint("MIDPOINT")
        self.journal.test_id = None
        super().stopTest(test)


def worker(args):
    output, started = Path(args.output), clock()
    state = {"schema": SCHEMA, "status": "initializing", "automatic_retry": False,
             "tests": [], "scientific_scope": "seven frozen synthetic functionality groups"}
    journal = result = None
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (LIMITS["cpu_soft_seconds"], LIMITS["cpu_hard_seconds"]))
        resource.setrlimit(resource.RLIMIT_AS, (LIMITS["address_space_bytes"],)*2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS["single_file_bytes"],)*2)
        start_record = json.loads(bounded_read(output/"RUN_START.json"))
        if (start_record["controller_pid"] != os.getppid()
                or start_record["freeze_sha256"] != args.freeze_sha256
                or start_record["once_lock"] != str(Path(args.once_lock).resolve())):
            raise RuntimeError("worker requires the matching live controller")
        write_new(output/"WORKER_STARTED.json", {"pid": os.getpid(), "parent_pid": os.getppid()})
        if sys.platform != "linux" or sys.float_info.radix != 2 or sys.float_info.mant_dig != 53:
            raise RuntimeError("frozen Linux/binary64 runtime contract")
        state["source_before"], contents = verify_sources(args)
        modules = load_private(contents)
        journal = modules["audit"].Journal(output)
        targets = {"profile": ("field_row", "parent_statistics", "retention_bound", "verify_candidate"),
                   "storage": ("write_field_bytes", "read_field_bytes"),
                   "reference": ("exp_negative_bounds",)}
        for key, names in targets.items():
            for name in names:
                journal.install(modules[key], name, key+"."+name)
        test_class = modules["tests"].SemanticExponentialTests
        if tuple(unittest.defaultTestLoader.getTestCaseNames(test_class)) != TESTS:
            raise RuntimeError("frozen seven-group test plan differs")
        journal.event("sources_verified", identities=state["source_before"])
        journal.checkpoint("READY")
        result = TraceResult(TextStream(sys.stderr), True, 2, journal)
        suite_started = clock()
        unittest.TestSuite(test_class(name) for name in TESTS).run(result)
        state["suite_inclusive_cost"] = timing(suite_started)
        state["tests"] = result.rows
        state["tests_run"] = result.testsRun
        state["subtests"] = {"passed": result.subtests_passed, "failed": result.subtests_failed}
        state["status"] = "functional_plan_passed" if (
            result.wasSuccessful() and result.testsRun == 7
            and [x["name"] for x in result.rows] == list(TESTS)
            and all(x["status"] == "passed" for x in result.rows)) else "tests_not_passed"
    except BaseException as error:
        state.update(status="failed", failure={"type": type(error).__name__,
                     "message": str(error), "traceback": traceback.format_exc()})
        if result is not None:
            state["tests"], state["tests_run"] = result.rows, result.testsRun
        if journal is not None:
            journal.fault("worker_control", error)
    finally:
        if journal is not None:
            journal.restore()
            try:
                journal.close()
            except BaseException as error:
                state.update(status="evidence_finalization_failed", evidence_error={
                    "type": type(error).__name__, "message": str(error),
                    "traceback": traceback.format_exc()})
            state["audit"] = journal.snapshot()
            if journal.faults or journal.active or not all(
                    all(x.values()) for x in state["audit"]["balance"].values()):
                state["status"] = "evidence_incomplete"
        try:
            state["source_after"], _unused = verify_sources(args)
            state["source_unchanged"] = state.get("source_before") == state["source_after"]
            if not state["source_unchanged"]:
                state["status"] = "source_mismatch"
        except BaseException as error:
            state.update(status="source_mismatch", source_after_error=str(error), source_unchanged=False)
        state["worker_cost_before_final_receipt"] = timing(started)
        state["worker_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        state["runtime"] = {"python": sys.version, "platform": sys.platform,
                            "float_radix": sys.float_info.radix, "float_mant_dig": sys.float_info.mant_dig}
        state["nested_timings_must_not_be_added"] = True
        state["native_or_data_origin_authenticated"] = False
        write_new(output/"WORKER_RESULT.json", state)
    return 0 if state["status"] == "functional_plan_passed" else 1


def bundle_evidence(output, result, contents, args, started):
    excluded = {"EVIDENCE_MANIFEST.json", "METADATA_CHECK.json", "EVIDENCE.zip",
                "DELIVERY_RECEIPT.json"}
    records, total = [], 0
    for path in sorted(output.rglob("*")):
        if path.is_symlink():
            raise RuntimeError("evidence symlink rejected")
        if not path.is_file() or path.name in excluded:
            continue
        raw = bounded_read(path, LIMITS["single_file_bytes"])
        total += len(raw)
        if total > LIMITS["maximum_archive_input_bytes"] or len(records) >= 128:
            raise RuntimeError("evidence manifest budget")
        records.append({"path": str(path.relative_to(output)), "bytes": len(raw), "sha256": digest(raw)})
    manifest = {"schema": "semantic-exponential-evidence-manifest-v1", "files": records,
                "self_and_delivery_excluded": True, "scientific_reexecution": False}
    manifest_receipt = write_new(output/"EVIDENCE_MANIFEST.json", manifest)
    check_started = clock()
    if contents is None:
        checked = {"metadata_valid": False, "reason": "no verified checker bytes", "scientific_reexecution": False}
    else:
        checker = types.ModuleType("_pft_semantic_metadata_check")
        checker.__file__ = "once/check_semantic_once_metadata.py"
        exec(compile(contents["once/check_semantic_once_metadata.py"], checker.__file__, "exec"), checker.__dict__)
        checked = checker.check_metadata(output, args.freeze_sha256, SOURCE_FREEZE_SHA)
    check_cost = timing(check_started)
    check_receipt = write_new(output/"METADATA_CHECK.json", checked)
    archive_started = clock()
    zip_records = records+[{"path": "EVIDENCE_MANIFEST.json", **{
        k: manifest_receipt[k] for k in ("bytes", "sha256")}},
        {"path": "METADATA_CHECK.json", **{k: check_receipt[k] for k in ("bytes", "sha256")}}]
    with zipfile.ZipFile(output/"EVIDENCE.zip", "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for entry in zip_records:
            raw = bounded_read(output/entry["path"], LIMITS["single_file_bytes"])
            if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
                raise RuntimeError("evidence changed while packaging")
            archive.writestr(entry["path"], raw)
    archive_raw = bounded_read(output/"EVIDENCE.zip", LIMITS["single_file_bytes"])
    with (output/"EVIDENCE.zip").open("r+b") as stream:
        os.fsync(stream.fileno())
    archive_cost = timing(archive_started)
    delivery = {"schema": SCHEMA, "qualified": result["status"] == "functional_plan_passed"
                and checked.get("metadata_valid") is True,
                "execution_freeze_sha256": args.freeze_sha256,
                "scientific_source_freeze_sha256": SOURCE_FREEZE_SHA,
                "evidence_zip": {"path": "EVIDENCE.zip", "bytes": len(archive_raw), "sha256": digest(archive_raw)},
                "manifest": manifest_receipt, "metadata_check": check_receipt,
                "archive_members": zip_records, "metadata_check_cost": check_cost,
                "archive_cost": archive_cost, "outer_cost_before_delivery_receipt": timing(started),
                "automatic_retry": False, "native_or_origin_authentication": False,
                "metadata_checker_does_not_reexecute_science": True}
    write_new(output/"DELIVERY_RECEIPT.json", delivery)
    return delivery


def controller(args):
    output, started = Path(args.output).resolve(), clock()
    source_root, lock = Path(args.source_root).resolve(), Path(args.once_lock).resolve()
    if (output == HERE or output.is_relative_to(HERE) or output.is_relative_to(source_root)
            or lock.is_relative_to(output) or lock.is_relative_to(HERE) or lock.is_relative_to(source_root)):
        raise ValueError("fresh output and persistent once-lock must be outside source directories")
    output.mkdir(parents=True, exist_ok=False)
    process = contents = None
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {"schema": SCHEMA, "status": "starting", "automatic_retry": False,
              "worker_process_starts": 0, "once_lock": str(lock)}
    try:
        lock.parent.mkdir(parents=True, exist_ok=True)
        write_new(lock, {"schema": SCHEMA, "output": str(output), "controller_pid": os.getpid(),
                         "freeze_sha256": args.freeze_sha256, "never_auto_removed": True})
        result["source_before"], contents = verify_sources(args)
        stat = os.statvfs(output)
        if stat.f_bavail*stat.f_frsize < LIMITS["minimum_free_bytes"]:
            raise RuntimeError("insufficient evidence reserve; worker not started")
        for name, raw in contents.items():
            destination = output/"source"/name
            destination.parent.mkdir(parents=True, exist_ok=True)
            write_new(destination, raw, raw=True, sync=False)
        command = [sys.executable, "-I", "-B", str(HERE/"run_semantic_exponential_once.py"),
                   "--source-root", str(source_root), "--output", str(output),
                   "--once-lock", str(lock), "--freeze-sha256", args.freeze_sha256, "--worker"]
        result["command"] = command
        write_new(output/"RUN_START.json", {"schema": SCHEMA, "controller_pid": os.getpid(),
            "freeze_sha256": args.freeze_sha256, "once_lock": str(lock), "command": command,
            "source_before": result["source_before"], "limits": LIMITS})
        with (output/"WORKER_STDOUT.log").open("xb") as stdout, (output/"WORKER_STDERR.log").open("xb") as stderr:
            child_started = clock()
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, start_new_session=True)
            result["worker_process_starts"] = 1
            process.wait(timeout=LIMITS["wall_seconds"])
            result["child_interval_inclusive"] = timing(child_started)
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc()}
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        result["returncode"] = process.returncode if process else None
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(os_child_user_cpu_seconds=usage.ru_utime-before_usage.ru_utime,
                      os_child_system_cpu_seconds=usage.ru_stime-before_usage.ru_stime,
                      os_child_peak_rss_kib=usage.ru_maxrss)
        if (output/"WORKER_RESULT.json").is_file():
            try:
                raw = bounded_read(output/"WORKER_RESULT.json", LIMITS["single_file_bytes"])
                result["worker"], result["worker_result_sha256"] = json.loads(raw), digest(raw)
            except BaseException as error:
                result["worker_result_read_error"] = {"type": type(error).__name__, "message": str(error)}
        try:
            result["source_after"], _unused = verify_sources(args)
            result["source_unchanged"] = result.get("source_before") == result["source_after"]
        except BaseException as error:
            result.update(source_unchanged=False, source_after_error=str(error))
        result["status"] = "functional_plan_passed" if (
            result["returncode"] == 0 and not result.get("failure") and result["source_unchanged"]
            and result.get("worker", {}).get("status") == "functional_plan_passed") else "not_passed_or_interrupted"
        result["uncheckpointed_suffix_if_incomplete"] = "unknown" if result["status"] != "functional_plan_passed" else None
        result["controller_cost_before_result"] = timing(started)
        write_new(output/"RUN_RESULT.json", result)
    try:
        delivered = bundle_evidence(output, result, contents, args, started)
    except BaseException as error:
        delivered = {"schema": SCHEMA, "qualified": False, "packaging_failure": {
            "type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()},
            "partial_files_preserved": True, "automatic_retry": False,
            "outer_cost_before_delivery_receipt": timing(started)}
        write_new(output/"DELIVERY_RECEIPT.json", delivered)
    print(json.dumps({"qualified": delivered["qualified"], "output": str(output),
                      "delivery": str(output/"DELIVERY_RECEIPT.json")}, sort_keys=True))
    return 0 if delivered["qualified"] else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--once-lock", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        return worker(args) if args.worker else controller(args)
    except BaseException as error:
        print(json.dumps({"schema": SCHEMA, "qualified": False, "bootstrap_failure": {
            "type": type(error).__name__, "message": str(error)}, "automatic_retry": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
