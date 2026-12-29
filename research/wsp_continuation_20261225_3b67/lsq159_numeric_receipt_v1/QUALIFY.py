"""One bounded synthetic qualification; consumes only frozen local source files."""
from pathlib import Path
import collections
import hashlib
import importlib.util
import io
import json
import os
import platform
import resource
import signal
import stat
import sys
import time
import traceback
import unittest

ROOT = Path(__file__).resolve().parent
OPERATION_KEY = "wsp-3b67-lsq159-numeric-receipt-synthetic-v1-q1"
OUTPUT_LIMIT = 32 << 20
FILE_LIMIT = 8 << 20
sys.dont_write_bytecode = True
if hasattr(sys, "set_int_max_str_digits"):
    sys.set_int_max_str_digits(100000)


def require(value, reason):
    if not value:
        raise ValueError(reason)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def read(path, expected=None):
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= FILE_LIMIT, "REGULAR_SINGLE_LINK_BOUNDED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(FILE_LIMIT+1)
        after = os.fstat(fd)
        observed = lambda v: (v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
        require(observed(before) == observed(after) and len(raw) == before.st_size,
                "READ_STABLE")
    finally:
        os.close(fd)
    if expected is not None:
        require(pin(raw) == expected, "FILE_PIN:"+Path(path).name)
    return raw


def safe_path(name):
    p = Path(name)
    require(type(name) is str and not p.is_absolute() and p.parts
            and all(part not in (".","..","") for part in p.parts), "LOCAL_SOURCE_PATH")
    full = ROOT/p
    require(full.resolve().is_relative_to(ROOT), "SOURCE_ROOT")
    return full


def write_new(path, raw):
    require(type(raw) is bytes, "OUTPUT_BYTES")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    require(Path(module.__file__).resolve() == path.resolve(), "EXACT_MODULE_PATH")
    return module


def cgroup_observation():
    with Path("/proc/self/cgroup").open("rb") as stream:
        proc_raw = stream.read(8193)
    require(len(proc_raw) <= 8192, "PROC_CGROUP_EXTENT")
    rows = proc_raw.decode().splitlines()
    entry = next((line.split("::",1)[1] for line in rows if line.startswith("0::")), None)
    result = {"proc_self_cgroup":rows,"unified_path":entry}
    if entry is not None:
        group = Path("/sys/fs/cgroup")/entry.lstrip("/")
        for name in ("memory.max","memory.current","memory.events","cpu.max"):
            try:
                # Virtual cgroup files report size zero; bounded reads are explicit.
                with (group/name).open("rb") as stream:
                    raw = stream.read(8193)
                require(len(raw) <= 8192, "CGROUP_EXTENT")
                result[name] = raw.decode().strip()
            except OSError as exc:
                result[name] = {"error":type(exc).__name__,"errno":exc.errno}
    return result


def alarm(_signum, _frame):
    raise TimeoutError("SYNTHETIC_INNER_WALL_LIMIT")


def main():
    require(len(sys.argv) == 1, "NO_CALLER_PARAMETERS")
    out = ROOT/"run_q1"
    out.mkdir(exist_ok=False)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    result = {"schema":"hepta.lsq159.numeric-receipt-synthetic-result.v1",
              "operation_key":OPERATION_KEY, "completed":False, "passed":False,
              "scope":"synthetic content and exact-certificate qualification only",
              "decision":None,"production_eligible":False,
              "model_calls":0,"teacher_calls":0,"TEST_reads":0,"native_calls":0,
              "Core_calls":0,"owned_calls":0,"backward_calls":0,"kernel_runs":0}
    before, fixtures, log, output_used = {}, None, io.StringIO(), 0
    def put(name, raw, final=False):
        nonlocal output_used
        require(output_used+len(raw) <= OUTPUT_LIMIT if final else
                output_used+len(raw) <= OUTPUT_LIMIT-(1<<20), "OUTPUT_BUDGET")
        write_new(out/name, raw)
        output_used += len(raw)
        return pin(raw)

    try:
        require(sys.flags.isolated == 1 and sys.flags.no_site == 1, "ISOLATED_NO_SITE")
        resource.setrlimit(resource.RLIMIT_AS, (256<<20,256<<20))
        resource.setrlimit(resource.RLIMIT_CPU, (45,50))
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(50)
        before["FREEZE.json"] = read(ROOT/"FREEZE.json")
        freeze = json.loads(before["FREEZE.json"])
        require(freeze["schema"] == "hepta.lsq159.numeric-receipt-prepared-freeze.v1"
                and freeze["execution_state"] == "prepared_not_run", "FREEZE_SCHEMA")
        require(type(freeze["files"]) is dict and "PROTOCOL.json" in freeze["files"]
                and all(name not in ("FREEZE.json","ROOT_EXECUTION_APPROVAL.json")
                        for name in freeze["files"]), "FREEZE_FILES")
        for name, expected in sorted(freeze["files"].items()):
            before[name] = read(safe_path(name), expected)
        require(set(freeze["files"]) == {
            "numeric_receipt.py","test_numeric_receipt.py","QUALIFY.py",
            "PROTOCOL.json","PROOF_AND_SCOPE.zh.md","CONTRACT_DESIGN.json",
            "SOURCE_ORIGINS.json","README.md",
            "reference/solve.py","reference/gram.py","reference/common.py",
            "reference/exact.py","reference/fit_worker.py",
            "reference/LAMBDA_AND_CERTIFICATE.zh.md",
            "reference/NATIVE_KERNEL_CONTRACT.zh.md","reference/PROTOCOL_DESIGN.json"},
            "EXACT_FROZEN_FILE_SET")
        protocol = json.loads(before["PROTOCOL.json"])
        require(protocol["schema"] == "hepta.lsq159.numeric-receipt-synthetic-protocol.v1"
                and protocol["operation_key"] == OPERATION_KEY
                and protocol["expected"]["unittest_methods"] == 14
                and protocol["expected"]["receipt_reviews"] == 17, "FROZEN_PROTOCOL")
        before["ROOT_EXECUTION_APPROVAL.json"] = read(ROOT/"ROOT_EXECUTION_APPROVAL.json")
        approval = json.loads(before["ROOT_EXECUTION_APPROVAL.json"])
        require(set(approval) == {"schema","approved","operation_key","protocol","freeze"}
                and approval["schema"] == "hepta.lsq159.numeric-receipt-synthetic-approval.v1"
                and approval["approved"] is True and approval["operation_key"] == OPERATION_KEY
                and approval["protocol"] == pin(before["PROTOCOL.json"])
                and approval["freeze"] == pin(before["FREEZE.json"]), "EXACT_ROOT_APPROVAL")
        cgroup = cgroup_observation()
        require(type(cgroup.get("memory.max")) is str and cgroup["memory.max"].isdigit()
                and int(cgroup["memory.max"]) <= 256<<20, "CGROUP_MEMORY_CAP")
        cpu = cgroup.get("cpu.max","").split()
        require(len(cpu) == 2 and all(x.isdigit() for x in cpu)
                and 0 < int(cpu[0]) <= int(cpu[1]), "CGROUP_CPU_CAP")
        require(os.getpriority(os.PRIO_PROCESS,0) == 19, "PROCESS_NICE")
        result["environment"] = {
            "python":sys.version, "executable":sys.executable,
            "executable_realpath":os.path.realpath(sys.executable),
            "executable_pin":pin(read(Path(os.path.realpath(sys.executable)))),
            "isolated":sys.flags.isolated,"no_site":sys.flags.no_site,
            "bytecode_writes":False,"platform":platform.platform(),
            "cgroup_before":cgroup,"address_space_limit":list(resource.getrlimit(resource.RLIMIT_AS)),
            "cpu_limit":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "nice":os.getpriority(os.PRIO_PROCESS,0)}
        result["sources_before"] = {name:pin(raw) for name,raw in before.items()}
        module = load_module("numeric_receipt", ROOT/"numeric_receipt.py")
        fixtures = load_module("numeric_receipt_fixtures", ROOT/"test_numeric_receipt.py")
        require(fixtures.nr is module and fixtures.REVIEWS == [], "EXACT_FIXTURE_IMPORT")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(fixtures.NumericReceiptTests)
        require(suite.countTestCases() == 14, "FIXTURE_METHOD_COUNT")
        tested = unittest.TextTestRunner(stream=log,verbosity=2,failfast=True).run(suite)
        result["unittest"] = {
            "tests_run":tested.testsRun, "failures":len(tested.failures),
            "errors":len(tested.errors), "skipped":len(tested.skipped),
            "expected_failures":len(tested.expectedFailures),
            "unexpected_successes":len(tested.unexpectedSuccesses)}
        result["receipt_review_attempts"] = len(fixtures.REVIEWS)
        result["receipt_reviews_completed"] = sum(row["completed"] for row in fixtures.REVIEWS)
        result["numeric_result_statuses"] = dict(collections.Counter(
            row.get("status","EXCEPTION") for row in fixtures.REVIEWS))
        result["fixture_store_reads"] = sum(row.get("fixture_store_reads",0) for row in fixtures.REVIEWS)
        result["imported_new_module_sources"] = {
            "numeric_receipt":pin(read(Path(module.__file__))),
            "numeric_receipt_fixtures":pin(read(Path(fixtures.__file__)))}
        require(tested.wasSuccessful() and tested.testsRun == 14
                and len(fixtures.REVIEWS) == 17
                and all(row["completed"] for row in fixtures.REVIEWS), "SYNTHETIC_SUITE_PASSED")
        require([row["name"] for row in fixtures.REVIEWS] == protocol["expected"]["review_order"],
                "EXACT_REVIEW_ORDER")
        require(not any(name == "numpy" or name.startswith(("numpy.","torch","hepta"))
                        for name in sys.modules), "NO_SCIENTIFIC_OR_SERVICE_IMPORT")
        result["completed"] = True
        result["passed"] = True
    except BaseException as exc:
        result["error"] = {"type":type(exc).__name__,"message":str(exc),
                           "traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        if fixtures is not None:
            result["review_records"] = put("REVIEW_RECORDS.json", wire(fixtures.REVIEWS))
        result["unittest_log"] = put("unittest.txt", log.getvalue().encode())
        try:
            after = {name:pin(read(safe_path(name))) for name in before}
            require(after == {name:pin(raw) for name,raw in before.items()}, "SOURCES_AFTER_EQUAL")
            result["sources_after"] = after
            result["all_sources_unchanged"] = True
        except BaseException as exc:
            result["prior_completed"],result["prior_passed"] = result["completed"],result["passed"]
            result["completed"],result["passed"] = False,False
            result["all_sources_unchanged"] = False
            result["after_error"] = {"type":type(exc).__name__,"message":str(exc)}
        result["wall_seconds"] = time.monotonic()-started_wall
        result["process_cpu_seconds"] = time.process_time()-started_cpu
        result["max_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        try:
            result["cgroup_after"] = cgroup_observation()
        except BaseException as exc:
            result["cgroup_after"] = {"error":type(exc).__name__}
        result["output_bytes_before_result"] = output_used
        put("RESULT.json", wire(result), final=True)
    print(json.dumps({"completed":result["completed"],"passed":result["passed"],
                      "result":str(out/"RESULT.json"),"result_pin":pin(read(out/"RESULT.json")),
                      "native_calls":0,"model_calls":0,"Core_calls":0},sort_keys=True))
    return 0 if result["completed"] and result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
