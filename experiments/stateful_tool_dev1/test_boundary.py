"""Boundary admission tests with zero tool dispatch and zero process launches."""

import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

from . import boundary, boundary_io as io, store


class BoundaryTests(unittest.TestCase):
    def test_different_original_request_bytes_stop_before_identity_or_dispatch(self):
        with mock.patch.object(io, "identity", side_effect=AssertionError("must not inspect runtime")):
            with self.assertRaisesRegex(ValueError, "original worker request bytes differ"):
                boundary.worker(b"{}", "0"*64)

    def test_source_epoch_mismatch_stops_before_any_tool_or_database(self):
        request = dict(schema="hepta.sqlite-tool-worker-request.v1", index=1, plan_sha256="1"*64,
            source_identity={"old": 1}, database="/missing/world.sqlite", output="/missing/worker-1", commands=[])
        raw = store.canonical(request).encode()
        with mock.patch.object(io, "identity", return_value={"new": 1}), mock.patch.object(store, "apply_request") as dispatch:
            with self.assertRaisesRegex(ValueError, "source epoch"):
                boundary.worker(raw, io.sha(raw))
            dispatch.assert_not_called()

    def test_declared_but_missing_response_keeps_unknown_exposure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "worker-1").mkdir()
            io.write(root / "worker-1/CALL-0-ATTEMPT.json", dict(fixture="no real API invocation"))
            self.assertEqual(boundary.collect(root, "1"*64, [["request"]]), ([], [], 1, []))

    def test_foreign_process_response_is_not_admitted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "worker-1").mkdir()
            raw = "mechanical request"
            attempt_sha = io.write(root / "worker-1/CALL-0-ATTEMPT.json", dict(pid=18, index=0,
                plan_sha256="1"*64, request_utf8=raw, request_sha256=io.sha(raw.encode())))
            io.write(root / "worker-1/CALL-0-RESPONSE.json", dict(pid=18, attempt_sha256=attempt_sha))
            io.write(root / "WORKER-1-STARTED.json", dict(pid=17))
            io.write(root / "WORKER-1-EXECUTION.json", dict(reported_result=None))
            self.assertEqual(boundary.collect(root, "1"*64, [[raw]]), ([], [], 1,
                [dict(worker=1, call=0, type="ValueError", message="original command/process/response join differs")]))


if __name__ == "__main__":
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BoundaryTests))
    identity_error = None
    try:
        source_identity = io.identity()
    except Exception as error:
        source_identity = None
        identity_error = dict(type=type(error).__name__, message=str(error))
    receipt = dict(schema="hepta.sqlite-tool-boundary-admission-unit.v1", successful=result.wasSuccessful(),
        tests_run=result.testsRun, failures=[(str(test), text) for test, text in result.failures],
        errors=[(str(test), text) for test, text in result.errors], api_dispatches=0, process_launches=0,
        independent_science_n=0, source_identity=source_identity, source_identity_error=identity_error,
        cpu_ns=time.process_time_ns()-cpu, wall_ns=time.perf_counter_ns()-wall)
    with Path(sys.argv[1]).open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
    sys.exit(0 if result.wasSuccessful() and identity_error is None else 1)
