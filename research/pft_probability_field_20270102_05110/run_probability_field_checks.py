"""Run frozen synthetic checks in one flat source directory; emit one JSON."""
import argparse
import functools
import hashlib
import types
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import unittest
import warnings

BASE_SHA256 = "a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad"
SOURCE_FILES = ("gaussian_decoupling_field.py", "gaussian_probability_field.py",
                "test_gaussian_probability_field.py", "run_probability_field_checks.py",
                "PROBABILITY_FIELD_SPEC_V1.md")
PUBLIC_CALLS = ("responsibility_counts", "merge_counts", "update_from_counts",
                "fit_probability_readout", "probability_outputs", "exact_coefficient_retention_bound")
THREAD_KEYS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
WALL_BUDGET_SECONDS = 60.0


def source_preflight(directory):
    manifest_path = directory / "SOURCE_PIN.json"
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if manifest.get("schema") != "hepta.probability-field-source-pin.v1":
        raise ValueError("unsupported source pin")
    pins = manifest.get("sources", {})
    if set(pins) != set(SOURCE_FILES):
        raise ValueError("source pin must bind every frozen source file")
    sources = {}
    for name in SOURCE_FILES:
        content = (directory / name).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        digest = hashlib.sha256(content).hexdigest()
        if pins[name].get("git_blob_sha") != blob or pins[name].get("bytes") != len(content):
            raise ValueError("source pin mismatch: " + name)
        sources[name] = {"sha256": digest, "git_blob_sha": blob, "bytes": len(content)}
    if sources["gaussian_decoupling_field.py"]["sha256"] != BASE_SHA256:
        raise ValueError("base source SHA256 mismatch")
    if sum(item["bytes"] for item in sources.values()) + len(raw) >= 262144:
        raise ValueError("source bundle exceeds frozen byte budget")
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "files": sources,
            "total_bytes_including_manifest": sum(item["bytes"] for item in sources.values()) + len(raw),
            "byte_identity_checked": True, "source_authenticity_proof": False}


class Recorder(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.outcomes = []
        self.current_test = None

    def startTest(self, test):
        self.current_test = test.id()
        super().startTest(test)

    def addSuccess(self, test):
        self.outcomes.append({"test": test.id(), "status": "passed"})
        super().addSuccess(test)

    def addFailure(self, test, error):
        self.outcomes.append({"test": test.id(), "status": "failed", "traceback": self._exc_info_to_string(error, test)})
        super().addFailure(test, error)

    def addError(self, test, error):
        self.outcomes.append({"test": test.id(), "status": "error", "traceback": self._exc_info_to_string(error, test)})
        super().addError(test, error)

    def addSubTest(self, test, subtest, error):
        if error is not None:
            self.outcomes.append({"test": test.id(), "subtest": str(subtest), "status": "failed",
                                  "traceback": self._exc_info_to_string(error, test)})
        super().addSubTest(test, subtest, error)


def result_summary(name, result, args):
    if name == "ProbabilityCounts.__post_init__":
        packet = args[0]
        return {"parent_sha256": packet.parent_sha256, "shape": list(packet.values.shape),
                "raw_weight_total": packet.total_weight, "sample_rows": packet.sample_rows}
    if name == "probability_outputs":
        return result["diagnostics"]
    if isinstance(result, tuple):
        return result[1]
    return result


def run_checks(directory, report, started):
    requested_before = {key: os.environ.get(key) for key in THREAD_KEYS}
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(directory))
    report["source_preflight"] = source_preflight(directory)
    import numpy as np
    import scipy
    import scipy.linalg
    report["versions"].update(numpy=np.__version__, scipy=scipy.__version__)
    binary64 = np.finfo(np.float64)
    if np.dtype(np.float64).itemsize != 8 or binary64.nmant != 52:
        raise ValueError("NumPy binary64 profile unavailable")
    report["runtime"]["numeric_profile"] = {
        "name": "numpy-binary64-fixed-parent-probability-update-v1",
        "itemsize": np.dtype(np.float64).itemsize, "mantissa_bits_excluding_hidden_bit": binary64.nmant,
        "epsilon": float(binary64.eps), "smallest_normal": float(binary64.tiny)}
    report["runtime"]["threads"] = {
        "before": requested_before, "requested": {key: os.environ[key] for key in THREAD_KEYS},
        "environment_request_is_not_thread_count_proof": True}
    try:
        import threadpoolctl
        report["runtime"]["threads"]["observed_pools"] = threadpoolctl.threadpool_info()
        report["versions"]["optional_threadpoolctl"] = threadpoolctl.__version__
    except ImportError:
        report["runtime"]["threads"]["observed_pools"] = None
    modules = {}
    for name in ("gaussian_decoupling_field", "gaussian_probability_field", "test_gaussian_probability_field"):
        if name in sys.modules:
            raise ValueError("frozen check requires a fresh module namespace: " + name)
        path = directory / (name + ".py")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != report["source_preflight"]["files"][path.name]["sha256"]:
            raise ValueError("source bytes changed after preflight: " + name)
        module = types.ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        exec(compile(content, str(path), "exec"), module.__dict__)
        modules[name] = module
    base, pf, checks = (modules[name] for name in
                       ("gaussian_decoupling_field", "gaussian_probability_field", "test_gaussian_probability_field"))
    events, counters, restore = report["operation_events"], report["operation_counters"], []
    result, depth = Recorder(), [0]

    def instrument(name, original):
        counters[name] = {"attempted": 0, "completed": 0, "rejected": 0}
        @functools.wraps(original)
        def wrapped(*args, **kwargs):
            counters[name]["attempted"] += 1
            event = {"id": len(events) + 1, "operation": name, "test": result.current_test, "depth": depth[0]}
            events.append(event)
            depth[0] += 1
            wall, cpu = time.perf_counter(), time.process_time()
            try:
                if wall - started > WALL_BUDGET_SECONDS:
                    raise TimeoutError("frozen runner wall budget exceeded")
                value = original(*args, **kwargs)
            except Exception as error:
                counters[name]["rejected"] += 1
                event.update(status="rejected", error_type=type(error).__name__, error=str(error))
                raise
            else:
                counters[name]["completed"] += 1
                event["status"] = "completed"
                event["result"] = result_summary(name, value, args)
                return value
            finally:
                event["wall_seconds"] = time.perf_counter() - wall
                event["process_cpu_seconds"] = time.process_time() - cpu
                depth[0] -= 1
        return wrapped

    for name in PUBLIC_CALLS:
        original = getattr(pf, name)
        restore.append((pf, name, original))
        setattr(pf, name, instrument(name, original))
    original = pf.ProbabilityCounts.__post_init__
    restore.append((pf.ProbabilityCounts, "__post_init__", original))
    pf.ProbabilityCounts.__post_init__ = instrument("ProbabilityCounts.__post_init__", original)

    def forbidden(name):
        report["forbidden_operation_attempts"][name] = 0
        def refuse(*args, **kwargs):
            report["forbidden_operation_attempts"][name] += 1
            raise RuntimeError("forbidden operation attempted: " + name)
        return refuse

    for owner, name, label in ((np.linalg, "svd", "numpy.linalg.svd"), (np.linalg, "qr", "numpy.linalg.qr"),
                                (scipy.linalg, "svd", "scipy.linalg.svd"), (scipy.linalg, "qr", "scipy.linalg.qr"),
                                (base, "fit_readout", "base_ridge_fit")):
        restore.append((owner, name, getattr(owner, name)))
        setattr(owner, name, forbidden(label))
    try:
        checks.suite().run(result)
    finally:
        for owner, name, original in reversed(restore):
            setattr(owner, name, original)
    report["tests"] = {"groups_run": result.testsRun, "groups_expected": 5, "outcomes": result.outcomes,
                       "failures": [{"test": str(test), "traceback": trace} for test, trace in result.failures],
                       "errors": [{"test": str(test), "traceback": trace} for test, trace in result.errors]}
    report["numerical_evidence"] = checks.DETAILS
    report["status"] = ("passed" if result.wasSuccessful() and result.testsRun == 5
                        and not any(report["forbidden_operation_attempts"].values()) else "failed")


class StrictParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main(argv=None):
    started, cpu_started = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.gaussian-probability-field-functional-result.v1", "status": "not-run",
        "scope": "five frozen synthetic functional groups; no digits or model-quality evaluation",
        "versions": {"python": sys.version, "implementation": platform.python_implementation()},
        "runtime": {"platform": platform.platform(), "machine": platform.machine(),
                    "logical_cpu_count": os.cpu_count(), "requested_wall_budget_seconds": WALL_BUDGET_SECONDS},
        "operation_events": [], "operation_counters": {}, "forbidden_operation_attempts": {},
        "tests": {"groups_run": 0, "groups_expected": 5, "outcomes": [], "failures": [], "errors": []},
        "numerical_evidence": {}, "fatal_errors": [],
        "claims": {"real_data_quality_evaluated": False, "digits_labels_accessed": 0,
                   "neural_backward_calls": 0, "gradient_optimizer_steps": 0,
                   "one_step_global_mle": False, "native_consensus_credit": False,
                   "source_authenticated_counts": False, "all_input_libm_proof": False,
                   "normalized_decoder_preserves_same_bsde": False,
                   "accounting_scope": "instrumented public APIs and guarded SVD/QR/base-fit entrypoints",
                   "guard_window": "synthetic fixture execution after dependency and source import"},
    }
    output_handle, previous_alarm, alarm_armed = None, None, False
    caught_warnings = []
    try:
        parser = StrictParser(description=__doc__)
        parser.add_argument("--output", default=None, help="create a new JSON file; never overwrite")
        args = parser.parse_args(argv)
        if args.output is not None:
            output_handle = Path(args.output).open("x", encoding="utf-8")
        directory = Path(__file__).resolve().parent
        def timeout(_signum, _frame):
            raise TimeoutError("frozen runner wall-clock deadline")
        try:
            previous_alarm = signal.signal(signal.SIGALRM, timeout)
            signal.setitimer(signal.ITIMER_REAL, WALL_BUDGET_SECONDS)
            alarm_armed = True
        except (AttributeError, ValueError):
            report["runtime"]["alarm_unavailable"] = True
        report["runtime"]["alarm_armed"] = alarm_armed
        with warnings.catch_warnings(record=True) as caught_warnings:
            warnings.simplefilter("always")
            run_checks(directory, report, started)
    except Exception as error:
        report["status"] = "failed"
        report["fatal_errors"].append({"type": type(error).__name__, "message": str(error),
                                        "traceback": traceback.format_exc()})
    finally:
        if alarm_armed:
            signal.setitimer(signal.ITIMER_REAL, 0.0)
            signal.signal(signal.SIGALRM, previous_alarm)
    report["warnings"] = [{"category": warning.category.__name__, "message": str(warning.message),
                           "filename": Path(warning.filename).name, "line": warning.lineno}
                          for warning in caught_warnings]
    report["cost"] = {
        "total_wall_seconds_before_json_serialization": time.perf_counter() - started,
        "total_process_cpu_seconds_before_json_serialization": time.process_time() - cpu_started,
        "maximum_resident_set_size_native": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "resident_set_units": "KiB on Linux; bytes on macOS",
        "nested_operation_timings_are_inclusive_and_must_not_be_summed": True,
        "imports_source_validation_and_test_overhead_included_in_total": True,
    }
    serialized = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if output_handle is not None:
        try:
            output_handle.write(serialized + "\n")
            output_handle.flush()
        finally:
            output_handle.close()
    print(serialized)
    return report


if __name__ == "__main__":
    RESULT = main(globals().get("PFT_RUNNER_ARGUMENTS"))
