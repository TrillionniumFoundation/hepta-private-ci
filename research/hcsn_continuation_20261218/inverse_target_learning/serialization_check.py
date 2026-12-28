"""Check the actual CE-gate/JSON boundary without executing scientific cases."""

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

import numpy as np


def load_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check():
    root = Path(__file__).resolve().parent
    tree = ast.parse((root / "editor.py").read_text())
    expressions = [value for node in ast.walk(tree) if isinstance(node, ast.Dict)
                   for key, value in zip(node.keys, node.values)
                   if isinstance(key, ast.Constant) and key.value == "mean_ce_decrease"
                   and isinstance(value, (ast.Compare, ast.Call))]
    if len(expressions) != 1:
        raise AssertionError("exactly one actual CE acceptance gate is required")
    expression = compile(ast.Expression(expressions[0]), "editor.py:mean_ce_decrease", "eval")
    support = load_file("hcsn_serialization_support", root / "support.py")
    records = []
    guard = 64 * np.finfo(float).eps * 1.1
    with tempfile.TemporaryDirectory(prefix="hcsn-serialization-") as directory:
        directory = Path(directory)
        for index, decrease in enumerate((0.1, 0.0, -0.1)):
            gate = eval(expression, {"bool": bool}, {"decrease": decrease, "guard": guard})
            if type(gate) is not bool or gate != bool(decrease > guard):
                raise AssertionError("the gate must preserve truth and use a native Python bool")
            case = directory / str(index)
            case.mkdir()
            record = {"candidate": {"gates": {"mean_ce_decrease": gate},
                                    "status": "accepted" if gate else "acceptance_gate_rejected"}}
            support.save_case(case, record, {"actual_logits": np.array([[decrease]])}, support.Ledger())
            saved = json.loads((case / "summary.json").read_text())
            if saved["candidate"] != record["candidate"]:
                raise AssertionError("candidate JSON round trip changed the gate")
            if saved["arrays_sha256"] != hashlib.sha256((case / "arrays.npz").read_bytes()).hexdigest():
                raise AssertionError("the persisted JSON and NPZ do not match")
            records.append({"decrease": decrease, "gate": gate, "native_bool": True,
                            "json_and_npz_matched": True})
    result = {"schema": "hcsn.inverse-target.serialization-check.v2", "passed": True,
              "scientific_execution_performed": False, "checks": records,
              "editor_sha256": hashlib.sha256((root / "editor.py").read_bytes()).hexdigest(),
              "scope": "actual AST gate expression and actual artifact serializer; no data generation, physical inverse, SVD or training"}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    check()
