"""Run one frozen unittest selection and retain its complete native outcomes."""

import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import unittest


project, spec_path, report_path = map(Path, sys.argv[1:])
spec_raw = spec_path.read_bytes()
spec = json.loads(spec_raw)
names = spec["tests"]
if not isinstance(names, list) or not names or len(names) != len(set(names)):
    raise ValueError("nonempty unique frozen test selection required")
sys.path.insert(0, str(project))
suite = unittest.defaultTestLoader.loadTestsFromNames(names)


def flattened_ids(group):
    if isinstance(group, unittest.TestSuite):
        return [identity for item in group for identity in flattened_ids(item)]
    return [group.id()]


collected = flattened_ids(suite)
if collected != names:
    raise ValueError("actual unittest collection differs from frozen identities")


class ObservedResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started_ids = []
        self.success_ids = []

    def startTest(self, test):
        self.started_ids.append(test.id())
        super().startTest(test)

    def addSuccess(self, test):
        self.success_ids.append(test.id())
        super().addSuccess(test)


started = time.monotonic()
result = unittest.TextTestRunner(
    stream=sys.stderr, verbosity=2, resultclass=ObservedResult
).run(suite)
report = {
    "schema": "hepta.b67.plan-binding.unittest-result.v1",
    "spec_sha256": hashlib.sha256(spec_raw).hexdigest(),
    "python": sys.version,
    "sqlite": sqlite3.sqlite_version,
    "requested_ids": names,
    "collected_ids": collected,
    "started_ids": result.started_ids,
    "success_ids": result.success_ids,
    "tests_run": result.testsRun,
    "failures": [{"id": test.id(), "trace": trace} for test, trace in result.failures],
    "errors": [{"id": test.id(), "trace": trace} for test, trace in result.errors],
    "skipped": [{"id": test.id(), "reason": reason} for test, reason in result.skipped],
    "expected_failures": [
        {"id": test.id(), "trace": trace} for test, trace in result.expectedFailures
    ],
    "unexpected_successes": [test.id() for test in result.unexpectedSuccesses],
    "successful": result.wasSuccessful(),
    "elapsed_seconds": time.monotonic() - started,
}
raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8")
with report_path.open("xb") as output:
    output.write(raw)
print(json.dumps({
    "schema": report["schema"],
    "tests_run": result.testsRun,
    "failures": len(result.failures),
    "errors": len(result.errors),
    "skips": len(result.skipped),
    "successful": result.wasSuccessful(),
    "report": {
        "path": str(report_path), "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    },
}), flush=True)
raise SystemExit(0 if result.wasSuccessful() else 1)
