"""Separate one-shot tiny fixture entry. No saved world is opened."""
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types
import unittest


def read_boot(path, expected, cap):
    if path.resolve(strict=True) != path or path.is_symlink():
        raise ValueError("BOOT_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("BOOT_REGULAR_SOURCE")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    if before.st_nlink != 1 or before.st_size > cap or len(raw) > cap:
        raise ValueError("BOOT_EXTENT")
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("BOOT_CHANGED")
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("BOOT_SHA")
    return raw


def main():
    if len(sys.argv) != 4 or sys.argv[1] != "--run" or not sys.flags.isolated or not sys.flags.no_site:
        raise ValueError("Approved isolated command required")
    here = Path(__file__).resolve().parent
    req_raw = read_boot(here / "TINY_REQUEST.json", sys.argv[2], 16384)
    req = json.loads(req_raw)
    approval_raw = read_boot(here / "ROOT_TINY_EXECUTION_APPROVAL.json", sys.argv[3], 65536)
    approval = json.loads(approval_raw)
    if not (req["operation_key"] == "wsp-3b67-e6-saved-train-antichain-tiny-v1-q1"
            and req["mode"] == "tiny_fixtures" and approval["approved"] is True
            and approval["operation_key"] == req["operation_key"]
            and approval["request_sha256"] == sys.argv[2] and approval["freeze"] == req["freeze"]):
        raise ValueError("SEPARATE_TINY_ROOT_APPROVAL")
    helper_raw = read_boot(here / "evidence_io.py", req["helper"]["sha256"], 2 << 20)
    helper = types.ModuleType("evidence_io"); helper.__file__ = str(here / "evidence_io.py")
    if helper.__name__ in sys.modules:
        raise ValueError("FRESH_MODULE")
    sys.modules[helper.__name__] = helper
    exec(compile(helper_raw, helper.__file__, "exec"), helper.__dict__)
    require, pin = helper.require, helper.pin
    freeze_raw = helper.checked_file(here / "FREEZE.json", req["freeze"])
    freeze = json.loads(freeze_raw)
    protocol_raw = helper.checked_file(here / "PROTOCOL.json", req["protocol"])
    protocol = json.loads(protocol_raw)
    limits = protocol["synthetic_resources"]
    resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu_seconds"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["per_file_bytes"],) * 2)
    affinity = sorted(os.sched_getaffinity(0)); require(affinity, "CPU_AFFINITY")
    os.sched_setaffinity(0, {affinity[0]})
    current_nice = os.getpriority(os.PRIO_PROCESS, 0)
    if current_nice < 19:
        os.nice(19 - current_nice)
    os.umask(0o077)
    def expired(_signal, _frame):
        raise TimeoutError("TINY_FIXTURE_FROZEN_BUDGET")
    signal.signal(signal.SIGALRM, expired); signal.alarm(limits["alarm_seconds"])
    output = here / "tiny_q1"; output.mkdir(mode=0o700, exist_ok=False)
    artifacts = helper.Artifacts(output, limits["total_output_bytes"], limits["per_file_bytes"])
    before = None
    start, cpu = time.monotonic(), time.process_time()
    counts, log, methods = {}, io.StringIO(), []
    result = {"schema": "hepta.e6.saved-train-antichain.tiny-result.v1", "passed": False,
              "operation_key": req["operation_key"], "decision": None, "model_calls": 0,
              "request": pin(req_raw), "freeze": req["freeze"], "protocol": req["protocol"],
              "actual_TRAIN_worlds_read": 0, "TEST_reads": 0, "fit_calls": 0,
              "parameter_writes": 0, "Core_calls": 0, "native_calls": 0,
              "production_eligible": False, "source_after_complete": False}
    try:
        before, raw = helper.checked_tree(here, freeze, keep=True)
        helper.verify_python(protocol["python_environment"])
        group = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                 if line.startswith("0::")]
        require(len(group) == 1 and ".." not in Path(group[0]).parts, "CGROUP_V2")
        cgroup = Path("/sys/fs/cgroup") / group[0].lstrip("/")
        memory_max = (cgroup / "memory.max").read_text().strip()
        cpu_max = (cgroup / "cpu.max").read_text().strip()
        quota, period = cpu_max.split()
        require(memory_max == str(limits["memory_max_bytes"]) and quota != "max"
                and int(quota) == int(period), "ACTUAL_TINY_CGROUP_LIMITS")
        artifacts.put_json("CGROUP.json", {"path": group[0], "memory_max": memory_max, "cpu_max": cpu_max})
        require(pin(raw["evidence_io.py"]) == req["helper"], "HELPER_FREEZE_BINDING")
        sg = helper.load_checked_module("source_graph", raw["source_graph.py"], here / "source_graph.py")
        ae = helper.load_checked_module("antichain_exact", raw["antichain_exact.py"], here / "antichain_exact.py")
        expected = json.loads(raw["EXPECTED_TINY_COUNTS.json"])
        def install(module, name):
            original = getattr(module, name)
            entry = {"entries": 0, "returned": 0, "exceptions": Counter()}
            counts[name] = entry
            def counted(*args, **kwargs):
                entry["entries"] += 1
                try:
                    answer = original(*args, **kwargs)
                except BaseException as error:
                    entry["exceptions"][type(error).__name__] += 1
                    raise
                entry["returned"] += 1
                return answer
            setattr(module, name, counted)
        for name in expected["source_graph"]:
            install(sg, name)
        for name in expected["antichain_exact"]:
            install(ae, name)
        tests = helper.load_checked_module("tiny_saved_train_tests", raw["test_tiny.py"], here / "test_tiny.py")
        class Results(unittest.TextTestResult):
            def stopTest(self, test):
                methods.append({"method": test._testMethodName, "work": dict(test.c)})
                super().stopTest(test)
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests.TinyFixtures)
        observed = unittest.TextTestRunner(stream=log, verbosity=2, failfast=True, resultclass=Results).run(suite)
        result.update(test_methods=observed.testsRun, failures=len(observed.failures), errors=len(observed.errors))
        wanted = {**expected["source_graph"], **expected["antichain_exact"]}
        require(observed.wasSuccessful() and observed.testsRun == expected["test_methods"], "TINY_METHOD_RESULT")
        require(helper.wire(counts) == wanted, "EXACT_PREDECLARED_TINY_API_COUNTS")
        require("numpy" not in sys.modules and "torch" not in sys.modules, "NO_FRAMEWORK_IMPORT")
        result["tests_and_counts_passed"] = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error))
        artifacts.put("FAILURE.txt", traceback.format_exc().encode())
    finally:
        signal.alarm(0)
        artifacts.put("UNITTEST.raw.txt", log.getvalue().encode())
        artifacts.put_json("API_COUNTS.json", counts)
        artifacts.put_json("METHOD_WORK.json", methods)
        try:
            after, _raw = helper.checked_tree(here, freeze)
            require(after == before and helper.checked_file(here / "FREEZE.json", req["freeze"]) == freeze_raw,
                    "SOURCE_AFTER")
            helper.verify_python(protocol["python_environment"])
            require(read_boot(here / "TINY_REQUEST.json", sys.argv[2], 16384) == req_raw
                    and read_boot(here / "ROOT_TINY_EXECUTION_APPROVAL.json", sys.argv[3], 65536) == approval_raw,
                    "REQUEST_APPROVAL_AFTER")
            artifacts.put_json("SOURCE_BEFORE.json", before)
            artifacts.put_json("SOURCE_AFTER.json", after)
            result["source_after_complete"] = True
        except BaseException as error:
            result["after_error"] = {"type": type(error).__name__, "message": str(error)}
        result.update(cpu_before_finalization_seconds=time.process_time() - cpu,
                      wall_before_finalization_seconds=time.monotonic() - start,
                      maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      actual_affinity=sorted(os.sched_getaffinity(0)),
                      process_limits={"AS": resource.getrlimit(resource.RLIMIT_AS),
                                      "CPU": resource.getrlimit(resource.RLIMIT_CPU)})
        result["passed"] = bool(result.get("tests_and_counts_passed") and result["source_after_complete"]
                                and "after_error" not in result)
        artifacts.put_json("ENVIRONMENT.json", {"python": sys.version, "executable": sys.executable,
            "executable_sha256": hashlib.sha256(Path(sys.executable).resolve().read_bytes()).hexdigest(),
            "nice": os.getpriority(os.PRIO_PROCESS, 0)})
        manifest = artifacts.finish()
        final_raw, manifest_raw = helper.json_bytes(result), helper.json_bytes({"files": manifest})
        require(sum(x["bytes"] for x in manifest.values()) + len(final_raw) + len(manifest_raw)
                <= limits["total_output_bytes"], "FINAL_TINY_OUTPUT_CAP")
        for name, data in (("RESULT.json", final_raw), ("MANIFEST.json", manifest_raw)):
            with (output / name).open("xb") as stream:
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "result": pin(final_raw)}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
