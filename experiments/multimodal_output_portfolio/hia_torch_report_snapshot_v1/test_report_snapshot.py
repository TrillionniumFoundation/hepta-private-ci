"""Two metadata-only alias regressions for the actual TorchSession.report body.

The module under review is parsed, never imported. The exact report method is
compiled in isolation; no torch import, tensor, NodeOwner or native call occurs.
This file is authored SOURCE_ONLY until its owner runs it explicitly.
"""
import ast
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest


def load_actual_report(path):
    parsed = ast.parse(path.read_text(), filename=str(path))
    classes = [node for node in parsed.body
               if isinstance(node, ast.ClassDef) and node.name == "TorchSession"]
    if len(classes) != 1:
        raise ValueError("one actual TorchSession definition required")
    methods = [node for node in classes[0].body
               if isinstance(node, ast.FunctionDef) and node.name == "report"]
    if len(methods) != 1 or methods[0].decorator_list:
        raise ValueError("one undecorated actual report method required")
    namespace = {"deepcopy": deepcopy}
    isolated = ast.Module(body=[methods[0]], type_ignores=[])
    exec(compile(isolated, str(path) + ":TorchSession.report", "exec"), namespace)
    return namespace["report"]


def fixture():
    wire = {"shape": [], "words": ["0000000000000000"],
            "version": 0, "dtype": "torch.float64", "device": "cpu"}
    return SimpleNamespace(
        counts={"guards_started": 1}, guard_units=7, snapshot_words=1,
        first_error={"phase": "fixture", "details": {"values": [3]}},
        late_errors=[{"phase": "cleanup", "details": [4]}],
        parameter_bytes=b"fixture-bound-parameter-identity",
        calls=[{"snapshots": [{"wire": {"words": ["1"], "shape": [1]}}]}],
        pullbacks=[{"cotangents": [[2.0]], "error": {"trace": ["kept"]}}],
        _handles=[{"kind": "terminal", "wire": wire, "receipt": b"receipt"},
                  {"kind": "node", "wire": deepcopy(wire), "forward_id": "node-id"}],
    )


class ReportSnapshotTests(unittest.TestCase):
    report = None

    def test_nested_calls_pullbacks_and_errors_are_detached(self):
        session = fixture()
        before = deepcopy(vars(session))
        returned = type(self).report(session)
        returned["calls"][0]["snapshots"][0]["wire"]["words"][0] = "changed"
        returned["calls"][0]["snapshots"][0]["wire"]["shape"].append(9)
        returned["pullbacks"][0]["cotangents"][0][0] = 99.0
        returned["pullbacks"][0]["error"]["trace"].append("lost")
        returned["first_error"]["details"]["values"].append(8)
        returned["late_errors"][0]["details"].append(8)
        self.assertEqual(vars(session), before)
        earlier = type(self).report(session)
        session.calls[0]["snapshots"][0]["wire"]["words"][0] = "later-internal"
        self.assertEqual(earlier["calls"], before["calls"])

    def test_handle_wire_metadata_is_detached_without_replacing_binding(self):
        session = fixture()
        original_records = tuple(session._handles)
        original_wires = tuple(row["wire"] for row in session._handles)
        before = deepcopy(session._handles)
        returned = type(self).report(session)
        for row in returned["handle_records"]:
            row["tensor"]["words"][0] = "changed"
            row["tensor"]["shape"].append(1)
            row["tensor"]["version"] = 9
        returned["handle_records"][0]["receipt_hex"] = "changed"
        returned["handle_records"][1]["forward_id"] = "changed"
        self.assertEqual(session._handles, before)
        for row, old_record, old_wire in zip(session._handles, original_records, original_wires):
            self.assertIs(row, old_record)
            self.assertIs(row["wire"], old_wire)
        self.assertEqual(type(self).report(session)["parameter_snapshot"],
                         "fixture-bound-parameter-identity")


def main():
    if len(sys.argv) != 2:
        raise ValueError("one exact frozen session.py path required")
    ReportSnapshotTests.report = staticmethod(load_actual_report(Path(sys.argv[1])))
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ReportSnapshotTests))
    print(json.dumps({"schema": "metadata-report-alias-regression.v1",
                      "tests_run": result.testsRun,
                      "failures": len(result.failures), "errors": len(result.errors),
                      "passed": result.wasSuccessful(), "torch_imported": "torch" in sys.modules,
                      "model_forward": 0, "model_backward": 0, "native_calls": 0}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
