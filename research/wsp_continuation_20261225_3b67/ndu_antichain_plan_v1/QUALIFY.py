"""Bounded qualification entry for artificial exact-measure records only."""
import argparse
import hashlib
import types
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import unittest
from fractions import Fraction

ROOT = Path(__file__).resolve().parent


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("regular frozen file required: " + str(path))
    value = path.read_bytes()
    return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}


def encode(value):
    if type(value) is Fraction:
        return {"numerator": value.numerator, "denominator": value.denominator}
    if type(value) is dict:
        return {str(key): encode(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [encode(item) for item in value]
    if value is None or type(value) in (bool, int, float, str):
        return value
    raise TypeError(type(value).__name__)


def write_json(path, value):
    with path.open("x") as stream:
        json.dump(encode(value), stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    os.chmod(path, 0o600)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    protocol_path = ROOT / "PROTOCOL.json"
    if protocol_path.is_symlink() or not protocol_path.is_file():
        raise RuntimeError("regular protocol file required")
    protocol_raw = protocol_path.read_bytes()
    protocol_identity = {"bytes": len(protocol_raw), "sha256": hashlib.sha256(protocol_raw).hexdigest()}
    if protocol_identity["sha256"] != args.protocol_sha256:
        raise RuntimeError("protocol digest mismatch")
    protocol = json.loads(protocol_raw)
    if protocol["operation_key"] != "wsp-3b67-ndu-antichain-exact-record-v1-q1":
        raise RuntimeError("operation identity")
    if list(sys.version_info[:3]) != protocol["python_version"]:
        raise RuntimeError("Python version mismatch")
    if identity(Path(sys.executable).resolve()) != protocol["python_executable_identity"]:
        raise RuntimeError("Python executable mismatch")
    frozen_source = {}
    for relative, expected in protocol["inputs"].items():
        path = ROOT / relative
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("regular source file required: " + relative)
        raw = path.read_bytes()
        actual = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if actual != expected:
            raise RuntimeError("frozen input mismatch: " + relative)
        frozen_source[relative] = raw
    output = ROOT / protocol["output_directory"]
    output.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 10))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def alarm(signum, frame):
        raise TimeoutError("qualification wall alarm")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(15)
    begin_cpu = time.process_time()
    begin_wall = time.monotonic()
    result = {
        "schema": "hepta.ndu-antichain.synthetic-qualification.v1",
        "operation_key": protocol["operation_key"], "passed": False,
        "protocol": protocol_identity, "scientific_scope": "artificial finite joint measures",
        "new_model_calls": 0, "new_real_TRAIN_or_TEST_evaluations": 0,
        "new_parameter_edits": 0, "Core_calls": 0, "native_calls": 0,
        "synthetic_measure_arithmetic_executed": False,
        "model_quality_qualified": False, "production_qualified": False,
        "adoption": None, "decision": None,
    }
    status = 1
    capture = io.StringIO()
    tests_module = None
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        for module_name, relative in (("conditional_plan", "conditional_plan.py"),
                                      ("test_conditional_plan", "test_conditional_plan.py")):
            if module_name in sys.modules:
                raise RuntimeError("unexpected existing module: " + module_name)
            module = types.ModuleType(module_name)
            module.__file__ = str(ROOT / relative)
            sys.modules[module_name] = module
            exec(compile(frozen_source[relative], str(ROOT / relative), "exec"), module.__dict__)
        tests_module = sys.modules["test_conditional_plan"]
        if Path(tests_module.__file__).resolve() != ROOT / "test_conditional_plan.py":
            raise RuntimeError("test import origin")
        if Path(sys.modules["conditional_plan"].__file__).resolve() != ROOT / "conditional_plan.py":
            raise RuntimeError("checker import origin")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(tests_module.AntichainQualification)
        result["synthetic_measure_arithmetic_executed"] = True
        outcome = unittest.TextTestRunner(stream=capture, verbosity=2).run(suite)
        calls = tests_module.CALLS
        returned = sum(item["outcome"] == "returned" for item in calls)
        refused = sum(item["outcome"] == "contract_refusal" for item in calls)
        result.update({"tests_run": outcome.testsRun, "failures": len(outcome.failures),
                       "errors": len(outcome.errors), "checker_calls": len(calls),
                       "returned": returned, "contract_refusals": refused})
        write_json(output / "CHECKER_CALL_RECORDS.json", calls)
        if not outcome.wasSuccessful():
            raise RuntimeError("unittest failure")
        if (outcome.testsRun, len(calls), returned, refused) != (10, 71, 22, 49):
            raise RuntimeError("frozen execution count mismatch")
        result["passed"] = True
        status = 0
    except BaseException as error:
        result["passed"] = False
        result["error_type"] = type(error).__name__
        result["error"] = str(error)
        result["traceback"] = traceback.format_exc()
        if tests_module is not None and not (output / "CHECKER_CALL_RECORDS.json").exists():
            write_json(output / "CHECKER_CALL_RECORDS.json", tests_module.CALLS)
    finally:
        after = {}
        try:
            for relative, expected in protocol["inputs"].items():
                after[relative] = identity(ROOT / relative)
                if after[relative] != expected:
                    raise RuntimeError("source changed: " + relative)
            if identity(protocol_path) != protocol_identity:
                raise RuntimeError("protocol changed")
            result["all_inputs_after_match"] = True
        except BaseException as error:
            result["all_inputs_after_match"] = False
            result["postcheck_error"] = str(error)
            result["passed"] = False
            status = 1
        result["CPU_seconds"] = time.process_time() - begin_cpu
        result["wall_seconds_before_final_writes"] = time.monotonic() - begin_wall
        result["ru_maxrss_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result["limits"] = {"address_space_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
                            "CPU_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
                            "file_size_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
                            "wall_alarm_seconds": 15}
        write_json(output / "INPUTS_AFTER.json", after)
        with (output / "UNITTEST.txt").open("x") as stream:
            stream.write(capture.getvalue())
        os.chmod(output / "UNITTEST.txt", 0o600)
        write_json(output / "RESULT.json", result)
        signal.alarm(0)
    print(json.dumps({"passed": result["passed"], "output": str(output),
                      "result": identity(output / "RESULT.json")}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
