"""Execute exactly the frozen LM19 regression tests and record real outcomes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback
import unittest

START = time.monotonic()
MAX_FILE = 2 * 1024 * 1024
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-lm19-shape-native-v1")


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()}


def canonical(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


need(len(sys.argv) == 4 and sys.argv[1] == str(ROOT), "fixed worker arguments")
label, input_sha = sys.argv[2:]
need(label in ("old_positive", "old_negative", "after"), "fixed worker label")
raw = (ROOT / "INPUT.json").read_bytes()
need(len(raw) <= 192 * 1024 and pin(raw)["sha256"] == input_sha, "whole fixed input")
cfg = json.loads(raw)
need(cfg["root"] == str(ROOT), "fixed task root")
plan = cfg["plans"][label]
arm = "after" if label == "after" else "control"
arm_root = ROOT / arm
os.umask(0o077)
os.environ["TMPDIR"] = str(ROOT / "tmp")
need(Path(os.environ["TMPDIR"]).is_dir() and Path(os.environ["TMPDIR"]).stat().st_uid == os.getuid(), "private owned fixtures")
sys.dont_write_bytecode = True
for key in ("evaluate", "tests", "value_core", "gate_core"):
    source_key = ("evaluate_after" if arm == "after" else "evaluate_before") if key == "evaluate" else key
    spec = cfg["sources"][source_key]
    path = arm_root / spec["path"]
    need(not path.is_symlink() and path.is_file(), "ordinary frozen source")
    raw = path.read_bytes()
    need(pin(raw) == {field: spec[field] for field in ("bytes", "sha256", "git_blob")}, "frozen source bytes")
test_path = arm_root / cfg["sources"]["tests"]["path"]
spec = importlib.util.spec_from_file_location("lm19_shape_tests", test_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
case = module.EvaluationVectorShapeTests
all_names = unittest.defaultTestLoader.getTestCaseNames(case)
need(all_names == cfg["all_test_names"], "complete exact 14-test collection")
selected_names = plan["tests"]
need(len(selected_names) == len(set(selected_names)) and all(name in all_names for name in selected_names), "unique exact selected tests")
expected_ids = ["lm19_shape_tests.EvaluationVectorShapeTests." + name for name in selected_names]
fixtures = []
original_small_world = case.run_small_world


def observed_small_world(self, *args, **kwargs):
    # A transparent observer of the unchanged fixture method's actual return value.
    # No evaluator, residual-gate, DP, reward, policy, or numerical return is replaced.
    started = time.monotonic()
    observed = original_small_world(self, *args, **kwargs)
    fixtures.append({
        "test_id": self.id(), "args": list(args), "kwargs": kwargs,
        "wall_seconds": time.monotonic() - started, "observed": observed,
    })
    return observed


case.run_small_world = observed_small_world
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
        events.append({"event": "failure", "id": test.id(), "exception_type": error[0].__name__,
                       "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addFailure(test, error)

    def addError(self, test, error):
        events.append({"event": "error", "id": test.id(), "exception_type": error[0].__name__,
                       "exception_message": str(error[1]),
                       "traceback": "".join(traceback.format_exception(*error))})
        super().addError(test, error)

    def addSkip(self, test, reason):
        events.append({"event": "skip", "id": test.id(), "reason": reason})
        super().addSkip(test, reason)

    def addExpectedFailure(self, test, error):
        events.append({"event": "expected_failure", "id": test.id(), "exception_type": error[0].__name__})
        super().addExpectedFailure(test, error)

    def addUnexpectedSuccess(self, test):
        events.append({"event": "unexpected_success", "id": test.id()})
        super().addUnexpectedSuccess(test)

    def addSubTest(self, test, subtest, error):
        record = {"event": "subtest", "id": test.id(), "subtest_id": subtest.id(), "successful": error is None}
        if error is not None:
            record.update(exception_type=error[0].__name__, exception_message=str(error[1]),
                          traceback="".join(traceback.format_exception(*error)))
        events.append(record)
        super().addSubTest(test, subtest, error)


suite = unittest.TestSuite(case(name) for name in selected_names)
run = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=RecordingResult).run(suite)
report = {
    "schema": "hepta.LM19.shape-native.worker-result.v1",
    "label": label, "arm": arm, "python_version": sys.version,
    "input_sha256": input_sha,
    "collected_test_names": all_names, "selected_test_ids": expected_ids,
    "testsRun": run.testsRun, "successes": sum(row["event"] == "success" for row in events),
    "failures": len(run.failures), "errors": len(run.errors),
    "skips": len(run.skipped), "expected_failures": len(run.expectedFailures),
    "unexpected_successes": len(run.unexpectedSuccesses),
    "events": events, "fixtures": fixtures,
    "wasSuccessful": run.wasSuccessful(),
    "worker_exit_code": 0 if run.wasSuccessful() else 1,
    "wall_seconds": time.monotonic() - START,
    "observer": "actual immutable fixture return recorded; unchanged numerical functions",
    "historical_run_invoked": False,
}
output = canonical(report)
need(len(output) <= MAX_FILE, "bounded complete worker report")
path = ROOT / (label + ".RESULT.json")
with path.open("xb") as handle:
    handle.write(output)
    handle.flush()
    os.fsync(handle.fileno())
need(path.read_bytes() == output, "complete worker report readback")
print(json.dumps({"label": label, "report": {"path": str(path), **pin(output)},
                  "testsRun": run.testsRun, "wasSuccessful": run.wasSuccessful()}, sort_keys=True), flush=True)
sys.exit(report["worker_exit_code"])
