"""One approved local stdlib qualification; no model or scientific data inputs."""

import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import types
import unittest


HERE = Path(__file__).resolve().parent
INPUT_NAMES = frozenset({
    "QUALIFY.py", "test_certificate_algebra.py", "CASES.json",
    "module/certificate_algebra.py", "reference/PROOF_AND_DESIGN.zh.md",
    "reference/DESIGN_FREEZE.json", "reference/DESIGN_PROTOCOL.json",
})
MAX_ARTIFACT_BYTES = 1 << 20


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_small(path):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    need(len(raw) <= 65536, "CONTROL_INPUT_EXTENT")
    return raw


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(folder, name, value):
    raw = encoded(value)
    need(len(raw) <= MAX_ARTIFACT_BYTES, "OUTPUT_EXTENT")
    with (folder / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def limited(signum, frame):
    raise TimeoutError("declared qualification resource limit")


def module_from_bytes(name, filename, raw):
    module = types.ModuleType(name)
    module.__file__ = str(filename)
    sys.modules[name] = module
    exec(compile(raw, str(filename), "exec"), module.__dict__)
    return module


def run(expected_protocol):
    start_wall, start_cpu = time.monotonic(), time.process_time()
    sys.dont_write_bytecode = True
    protocol_raw = read_small(HERE / "PROTOCOL.json")
    need(hashlib.sha256(protocol_raw).hexdigest() == expected_protocol, "EXPECTED_PROTOCOL_PIN")
    protocol = json.loads(protocol_raw)
    need(set(protocol["inputs"]) == INPUT_NAMES, "ONLY_PREDECLARED_CONTROL_INPUTS")
    need(protocol["operation_key"] == "wsp-3b67-e6-zero-preserving-algebra-v1-q1", "OPERATION_KEY")
    freeze_raw = read_small(HERE / "FREEZE.json")
    freeze = json.loads(freeze_raw)
    approval_raw = read_small(HERE / "ROOT_EXECUTION_APPROVAL.json")
    approval = json.loads(approval_raw)
    need(approval.get("approved") is True
         and approval.get("schema") == "hepta.e6-algebra.execution-approval.v1"
         and approval.get("operation_key") == protocol["operation_key"]
         and approval.get("protocol_sha256") == expected_protocol
         and approval.get("freeze_sha256") == identity(freeze_raw)["sha256"]
         and type(approval.get("test_methods")) is int and approval["test_methods"] == 9
         and type(approval.get("model_calls")) is int and approval["model_calls"] == 0,
         "EXPLICIT_ROOT_APPROVAL_REQUIRED")
    out = HERE / "results_q1"
    out.mkdir(exist_ok=False)
    write_new(out, "BEGIN.json", {"operation_key": protocol["operation_key"],
        "protocol": identity(protocol_raw), "freeze": identity(freeze_raw),
        "approval": identity(approval_raw), "completed": False, "decision": None})
    phase = "environment"
    failure = None
    after_failures = []
    before = {}
    after = {}
    input_bytes = {}
    tests_module = None
    suite_result = None
    captured = io.StringIO()
    resources = None
    environment = None
    try:
        environment = {"version": sys.version, "version_info": list(sys.version_info),
            "executable": sys.executable, "implementation": platform.python_implementation(),
            "platform": sys.platform, "machine": platform.machine()}
        need(environment == protocol["python_environment"], "FROZEN_PYTHON_ENVIRONMENT")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.flags.optimize == 0,
             "ISOLATED_NO_SITE_UNOPTIMIZED")
        memory = protocol["resources"]["address_space_bytes"]
        soft, hard = protocol["resources"]["cpu_seconds_soft_hard"]
        need(type(memory) is int and memory == 134217728 and (soft, hard) == (8, 10), "RESOURCE_PROFILE")
        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (soft, hard))
        signal.signal(signal.SIGALRM, limited)
        signal.signal(signal.SIGXCPU, limited)
        signal.alarm(15)
        resources = {"RLIMIT_AS": list(resource.getrlimit(resource.RLIMIT_AS)),
            "RLIMIT_CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "alarm_seconds": 15, "scope": "this local Python process; no cgroup or whole-host bound claimed"}
        phase = "input_identity"
        for name, pin in freeze["files"].items():
            part = Path(name)
            need(not part.is_absolute() and ".." not in part.parts, "RELATIVE_CONTROL_PATH")
            raw = read_small(HERE / part)
            need(identity(raw) == pin, "FROZEN_FILE:" + name)
            before[name] = identity(raw)
            input_bytes[name] = raw
        for name, pin in protocol["inputs"].items():
            need(before.get(name) == pin, "PROTOCOL_INPUT_PIN:" + name)
        spec = json.loads(input_bytes["CASES.json"])
        phase = "import_pinned_stdlib_algebra_and_tests"
        alg = module_from_bytes("_e6_algebra_qualified", HERE / "module/certificate_algebra.py",
                                input_bytes["module/certificate_algebra.py"])
        tests_module = module_from_bytes("_e6_algebra_tests", HERE / "test_certificate_algebra.py",
                                         input_bytes["test_certificate_algebra.py"])
        tests_module.ALG, tests_module.SPEC = alg, spec
        loader = unittest.TestLoader()
        names = loader.getTestCaseNames(tests_module.CertificateAlgebraTests)
        need(names == spec["method_names"] and len(names) == 9, "EXACT_NINE_METHODS")
        suite = loader.loadTestsFromTestCase(tests_module.CertificateAlgebraTests)
        phase = "synthetic_tests"
        suite_result = unittest.TextTestRunner(stream=captured, verbosity=2, failfast=True).run(suite)
        need(suite_result.testsRun == 9 and suite_result.wasSuccessful()
             and not suite_result.skipped and not suite_result.expectedFailures
             and not suite_result.unexpectedSuccesses, "ALL_FROZEN_SYNTHETIC_CASES_PASS")
        need(len(tests_module.CALLS) == 60, "EXACT_PUBLIC_API_CALL_COUNT")
        need(dict(Counter(x["outcome"] for x in tests_module.CALLS)) == {"returned": 23, "raised": 37},
             "EXACT_POSITIVE_AND_REJECTION_COUNTS")
        forbidden = [name for name in sys.modules if name.split(".")[0] in
                     {"numpy", "torch", "scipy", "jax", "tensorflow", "hepta", "weight_runtime"}]
        need(not forbidden, "NO_MODEL_OR_RUNTIME_IMPORTS")
        phase = "after_identity"
    except BaseException as exc:
        failure = {"phase": phase, "type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc()}
    finally:
        signal.alarm(0)
        for name, pin in before.items():
            try:
                actual = identity(read_small(HERE / name))
                after[name] = actual
                need(actual == pin, "AFTER_INPUT_PIN:" + name)
            except BaseException as exc:
                after_failures.append({"path": name, "type": type(exc).__name__, "message": str(exc)})
        for name, raw in (("PROTOCOL.json", protocol_raw), ("FREEZE.json", freeze_raw),
                          ("ROOT_EXECUTION_APPROVAL.json", approval_raw)):
            try:
                need(read_small(HERE / name) == raw, "AFTER_CONTROL_PIN:" + name)
            except BaseException as exc:
                after_failures.append({"path": name, "type": type(exc).__name__, "message": str(exc)})
    calls = tests_module.CALLS if tests_module is not None else []
    write_new(out, "INPUTS_BEFORE.json", before)
    write_new(out, "INPUTS_AFTER.json", after)
    write_new(out, "PUBLIC_API_CALLS.json", calls)
    write_new(out, "UNITTEST_OUTPUT.json", {"text": captured.getvalue()})
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "hepta.e6-algebra.qualification.v1", "completed": failure is None and not after_failures,
        "decision": None, "operation_key": protocol["operation_key"], "environment": environment,
        "resources": resources, "failure": failure, "after_failures": after_failures,
        "tests_run": suite_result.testsRun if suite_result is not None else 0,
        "failures": len(suite_result.failures) if suite_result is not None else None,
        "errors": len(suite_result.errors) if suite_result is not None else None,
        "public_api_calls": len(calls), "public_api_outcomes": dict(Counter(x["outcome"] for x in calls)),
        "public_api_functions": dict(Counter(x["function"] for x in calls)),
        "new_model_calls": 0, "new_Core_calls": 0, "new_native_calls": 0,
        "new_DP_PMF_fit_BP_TEST_calls": 0, "new_parameters": 0,
        "wall_seconds_before_final_writes": time.monotonic()-start_wall,
        "CPU_seconds_before_final_writes": time.process_time()-start_cpu,
        "max_rss_KiB": usage.ru_maxrss,
        "scope": "synthetic recorded fields and exact algebra only; no actual Actor or quality/adoption qualification"}
    write_new(out, "RESULT.json", result)
    payloads = {p.name: identity(p.read_bytes()) for p in out.iterdir() if p.is_file()}
    manifest = {"files": payloads, "completed": result["completed"]}
    need(sum(x["bytes"] for x in payloads.values()) + len(encoded(manifest)) <= MAX_ARTIFACT_BYTES,
         "TOTAL_OUTPUT_BYTE_CAP_INCLUDING_MANIFEST")
    write_new(out, "MANIFEST.json", manifest)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true", required=True)
    parser.add_argument("--expected-protocol-sha256", required=True)
    args = parser.parse_args()
    need(len(args.expected_protocol_sha256) == 64
         and all(x in "0123456789abcdef" for x in args.expected_protocol_sha256), "PROTOCOL_HASH_WORD")
    raise SystemExit(run(args.expected_protocol_sha256))
