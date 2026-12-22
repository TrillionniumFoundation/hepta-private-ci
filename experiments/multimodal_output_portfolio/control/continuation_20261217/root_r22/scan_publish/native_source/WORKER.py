"""Bounded SCAN-PUBLISH-01 actual-function test worker; no model entrypoint."""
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
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-r22-scan-publish-native-v1")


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
need(cfg["schema"] == "hepta.R22.SCAN_PUBLISH_01.native-input.v1" and
     cfg["root"] == str(ROOT), "fixed worker input")
arm = "after" if label == "after" else "control"
plan = cfg["python_plans"][label]
for row in cfg["expected_sources"][arm]:
    path = ROOT / arm / row["path"]
    need(path.is_file() and not path.is_symlink(), "ordinary actual source")
    need(pin(read_bounded(path, 2 * 1024 * 1024)) ==
         {key: row[key] for key in ("bytes", "sha256", "git_blob")}, "exact source identity")
manifest_row = cfg["test_inputs"][label]
manifest_path = ROOT / manifest_row["path"]
need(pin(read_bounded(manifest_path, 2 * 1024 * 1024)) ==
     {key: manifest_row[key] for key in ("bytes", "sha256", "git_blob")}, "exact test manifest")
fixture_path = ROOT / "fixtures" / label
receipt_path = ROOT / ("python_" + label + ".OBSERVATIONS.json")
need(not fixture_path.exists() and not receipt_path.exists(), "fresh phase evidence")
fixture_path.parent.mkdir(mode=0o700, exist_ok=True)
os.environ.update(SCAN_PUBLISH_TEST_MANIFEST=str(manifest_path),
                  SCAN_PUBLISH_TEST_FIXTURES=str(fixture_path),
                  SCAN_PUBLISH_TEST_RECEIPT=str(receipt_path))
name = "test_atomic_publication"
relative = cfg["python_module"]
directory = ROOT / arm / str(Path(relative).parent)
sys.path.insert(0, str(directory))
module = importlib.import_module(name)
source = Path(module.__file__).resolve()
need(source == ROOT / arm / relative, "actual pinned behavioral test module")
origin = {"path": str(source), **pin(read_bounded(source, 2 * 1024 * 1024))}
collected = sorted(test.id() for test in
                   flatten(unittest.defaultTestLoader.loadTestsFromModule(module)))
need(collected == cfg["python_all_ids"], "exact three behavioral test methods")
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
observation_raw = read_bounded(receipt_path, 2 * 1024 * 1024)
observations = json.loads(observation_raw)
need(observations["schema"] == "hepta.scan.publish-function-observations.v1" and
     observations["actual_source_count"] == 6 and observations["model_imports"] == 0 and
     observations["model_executions"] == 0, "actual complete function observations")
need(not any(name == root or name.startswith(root + ".")
             for name in sys.modules for root in ("torch", "numpy", "transformers")),
     "no model or numerical package imported by isolated function tests")
report = {
    "schema": "hepta.R22.SCAN_PUBLISH_01.python-worker.v1", "phase": label, "arm": arm,
    "input_sha256": input_sha, "python_version": sys.version,
    "test_module_origin": origin, "test_manifest": pin(read_bounded(manifest_path, 2 * 1024 * 1024)),
    "observation_record": {"path": receipt_path.name, **pin(observation_raw)},
    "function_observations": observations,
    "collected_ids": collected, "requested_ids": requested,
    "testsRun": run.testsRun, "successes": sum(row["event"] == "success" for row in events),
    "failures": len(run.failures), "errors": len(run.errors), "skips": len(run.skipped),
    "expected_failures": len(run.expectedFailures), "unexpected_successes": len(run.unexpectedSuccesses),
    "wasSuccessful": run.wasSuccessful(), "worker_exit_code": 0 if run.wasSuccessful() else 1,
    "events": events, "wall_seconds": time.monotonic() - START,
    "scope": "Three unchanged pinned writer definitions and four actual reader statements. "
             "The actual json_bytes call is wrapped by a bounded event barrier, then delegates "
             "to the original encoder; no complete training entrypoint is imported or run.",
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
