"""Exercise exact runner functions without Torch or scientific data."""
import ast
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).parent / "frozen_v1"
runner_path = ROOT / "run_generator_step_projection.py"
runner_tree = ast.parse(runner_path.read_text())
helper_tree = ast.parse((ROOT / "legacy_generator_repair.py").read_text())
namespace = {"Path": Path, "hashlib": hashlib, "json": json, "time": time}
nodes = [n for n in runner_tree.body if isinstance(n, ast.FunctionDef)
         and n.name in {"sha", "finalize_artifacts"}]
nodes += [n for n in helper_tree.body if isinstance(n, ast.FunctionDef) and n.name == "save"]
exec(compile(ast.Module(body=nodes, type_ignores=[]), "exact_runner_functions", "exec"), namespace)
real_sha, save = namespace["sha"], namespace["save"]

class Clock:
    def __init__(self):
        self.value = 0.
    def __call__(self):
        self.value += .001
        return self.value

rows = []
for case in ("success", "hash_timeout", "manifest_write_timeout", "previous_failure"):
    clock = Clock()
    with tempfile.TemporaryDirectory(prefix="projection-boundary-", dir=ROOT.parent) as directory:
        output = Path(directory)
        (output / "a.dat").write_bytes(b"a")
        (output / "b.dat").write_bytes(b"b")
        def controlled_sha(path):
            value = real_sha(path)
            if case == "hash_timeout" and path.name == "a.dat":
                clock.value += 2
            return value
        writes = []
        def controlled_save(path, value):
            save(path, value)
            writes.append(path.name)
            if case == "manifest_write_timeout" and path.name == "artifact-manifest.json":
                clock.value += 2
        namespace["sha"] = controlled_sha
        result = {"complete": case != "previous_failure"}
        if case == "previous_failure":
            result["failure"] = {"type": "EarlierEngineeringFailure"}
        elapsed = namespace["finalize_artifacts"](
            result, output, 0, time.process_time(), 1, "engineering-fixture",
            SimpleNamespace(save=controlled_save), clock=clock)
        saved = json.loads((output / "result.json").read_text())
        manifest = json.loads((output / "artifact-manifest.json").read_text())
        expected = case == "success"
        assert saved["complete"] is expected and manifest["complete"] is expected
        entry = next(r for r in manifest["files"] if r["path"] == "result.json")
        assert entry["sha256"] == real_sha(output / "result.json")
        assert entry["bytes"] == (output / "result.json").stat().st_size
        if "timeout" in case:
            assert saved["failure"]["type"] == "FinalizationTimeout" and elapsed > 1
        if case == "hash_timeout":
            assert saved["unhashed_artifact_names"] == ["b.dat"]
        if case == "manifest_write_timeout":
            assert writes.count("artifact-manifest.json") == 2
        rows.append({"case": case, "passed": True, "complete": saved["complete"],
                     "observed_seconds": elapsed, "manifest_result_hash_consistent": True})

main_node = next(n for n in runner_tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
data_node = next(n for n in main_node.body if isinstance(n, ast.FunctionDef) and n.name == "data")

class LaterFailure:
    def reshape(self, *args):
        raise RuntimeError("fixture failure after dataset construction")

flag_result = {"test_generated": False, "ood_generated": False, "heldout_splits_generated": []}
flag_namespace = {"guard": lambda: None, "device": None, "result": flag_result,
                  "event": lambda *args, **kwargs: None,
                  "c": SimpleNamespace(SPLITS={"test": (1, 2, False)}),
                  "b": SimpleNamespace(dataset=lambda *args: ([None], [LaterFailure()]))}
exec(compile(ast.Module(body=[data_node], type_ignores=[]), "exact_data_boundary", "exec"), flag_namespace)
try:
    flag_namespace["data"]("test")
except RuntimeError as exc:
    assert str(exc) == "fixture failure after dataset construction"
else:
    raise AssertionError("expected injected later failure")
assert flag_result == {"test_generated": True, "ood_generated": False, "heldout_splits_generated": ["test"]}
receipt = {"complete": True, "scope": "AST-extracted engineering fixtures; no Torch and no scientific data",
           "runner_sha256": real_sha(runner_path), "verifier_sha256": real_sha(Path(__file__)),
           "finalization_cases": rows, "heldout_construction_boundary_passed": True,
           "torch_preflight_executed": False, "scientific_training_executed": False}
out = ROOT.parent / "projection_boundary_checks.json"
save(out, receipt)
print(json.dumps(receipt, indent=2))
