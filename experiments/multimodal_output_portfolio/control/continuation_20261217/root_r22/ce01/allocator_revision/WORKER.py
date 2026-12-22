"""Run only the frozen CE01 Python tests against actual adjacent modules."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import unittest

START = time.monotonic()
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v3")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read_bounded(path, limit):
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    need(len(value) <= limit, "bounded complete worker input")
    return value


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


need(len(sys.argv) == 3, "worker label and input identity")
label, input_sha = sys.argv[1:]
need(label in ("old_positive", "old_negative", "after"), "fixed worker phase")
raw = read_bounded(ROOT / "INPUT.json", 1024 * 1024)
need(pin(raw)["sha256"] == input_sha, "whole input binding")
cfg = json.loads(raw)
arm = "after" if label == "after" else "control"
plan = cfg["python_plans"][label]
for row in cfg["expected_sources"][arm]:
    path = ROOT / arm / row["path"]
    need(path.is_file() and not path.is_symlink(), "ordinary actual source")
    need(pin(read_bounded(path, 2 * 1024 * 1024)) ==
         {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "exact source identity")
origins = {}
for name, relative in cfg["python_modules"].items():
    directory = ROOT / arm / str(Path(relative).parent)
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    module = importlib.import_module(name)
    source = Path(module.__file__).resolve()
    need(source == ROOT / arm / relative, "actual adjacent module " + name)
    origins[name] = {"path": str(source), **pin(read_bounded(source, 2 * 1024 * 1024))}
audit_tests = sys.modules["test_audit_cross_entropy"]
feedback_tests = sys.modules["test_feedback_saved_metrics"]
need(audit_tests.Audit is sys.modules["audit_direct_common"].Audit, "actual Audit class")
need(feedback_tests._saved_metrics is sys.modules["feedback_parent"]._saved_metrics,
     "actual saved-metric function")
import numpy as np
need(np.dtype("float64").itemsize == 8 and np.finfo(np.float64).eps == 2.0**-52,
     "binary64 NumPy")
collected = sorted(test.id() for name in ("test_audit_cross_entropy", "test_feedback_saved_metrics")
                   for test in flatten(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[name])))
need(collected == cfg["python_all_ids"], "exact five Python test methods")
requested = plan["tests"]
suite = unittest.defaultTestLoader.loadTestsFromNames(requested)
need([test.id() for test in flatten(suite)] == requested, "exact requested Python tests")
events = []


class RecordingResult(unittest.TextTestResult):
    def startTest(self, test):
        events.append({"event": "start", "id": test.id()})
        super().startTest(test)

    def stopTest(self, test):
        events.append({"event": "stop", "id": test.id()})
        super().stopTest(test)

    def addSuccess(self, test):
        events.append({"event": "success", "id": test.id()})
        super().addSuccess(test)

    def addFailure(self, test, error):
        events.append({"event": "failure", "id": test.id(),
                       "exception_type": error[0].__name__, "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addFailure(test, error)

    def addError(self, test, error):
        events.append({"event": "error", "id": test.id(),
                       "exception_type": error[0].__name__, "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addError(test, error)

    def addSkip(self, test, reason):
        events.append({"event": "skip", "id": test.id(), "reason": reason})
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, error):
        events.append({"event": "expected_failure", "id": test.id()})
        super().addExpectedFailure(test, error)

    def addUnexpectedSuccess(self, test):
        events.append({"event": "unexpected_success", "id": test.id()})
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, error):
        row = {"event": "subtest", "id": test.id(), "subtest_id": subtest.id(),
               "parameters": dict(subtest.params), "successful": error is None}
        if error is not None:
            row.update(exception_type=error[0].__name__, exception_message=str(error[1]),
                       traceback="".join(traceback.format_exception(*error)))
        events.append(row)
        super().addSubTest(test, subtest, error)


run = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=RecordingResult).run(suite)
report = {
    "schema": "hepta.R21.CE01.python-worker.v1", "phase": label, "arm": arm,
    "input_sha256": input_sha, "python_version": sys.version,
    "numpy_version": np.__version__, "numpy_module": str(Path(np.__file__).resolve()),
    "module_origins": origins, "collected_ids": collected, "requested_ids": requested,
    "testsRun": run.testsRun, "successes": sum(row["event"] == "success" for row in events),
    "failures": len(run.failures), "errors": len(run.errors), "skips": len(run.skipped),
    "expected_failures": len(run.expectedFailures), "unexpected_successes": len(run.unexpectedSuccesses),
    "wasSuccessful": run.wasSuccessful(), "worker_exit_code": 0 if run.wasSuccessful() else 1,
    "events": events, "wall_seconds": time.monotonic() - START,
    "scope": "Unmodified real test calls; no function monkeypatch, archive, model, or data-set execution.",
}
body = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
need(len(body) <= 2 * 1024 * 1024, "bounded complete worker report")
path = ROOT / ("python_" + label + ".RESULT.json")
with path.open("xb") as stream:
    stream.write(body)
    stream.flush()
    os.fsync(stream.fileno())
need(read_bounded(path, 2 * 1024 * 1024) == body, "whole worker report readback")
print(json.dumps({"phase": label, "report": pin(body), "testsRun": run.testsRun,
                  "wasSuccessful": run.wasSuccessful()}, sort_keys=True), flush=True)
raise SystemExit(report["worker_exit_code"])
