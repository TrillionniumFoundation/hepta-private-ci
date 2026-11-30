"""Only the recovered collector's post-hash budget-acknowledgment boundary.

The actual nested read() AST and original whole-file reader execute. No receipt
fixture, provider operation, semantic callback, model, or data array is used.
This does not replace the unavailable earlier four interface-control sources.
"""
import ast
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
REFERENCE_SHA = "9a8c57d1b0c4eac77fa29f86d2e8bb94e09b72df3c23d7dd5c05fca6fc6f9496"


def original_reader():
    path = ROOT/"reference"/"cloud_collection.py"
    raw = path.read_bytes()
    if len(raw) != 9463 or hashlib.sha256(raw).hexdigest() != REFERENCE_SHA:
        raise AssertionError("complete frozen file reader source")
    spec = importlib.util.spec_from_file_location("original_cloud_collection", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def actual_read_factory(C):
    path = ROOT/"kaggle_collection.py"
    tree = ast.parse(path.read_text(), filename=str(path))
    outer = next(node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name == "collect_local")
    read = next(node for node in outer.body
                if isinstance(node, ast.FunctionDef) and node.name == "read")
    wrapper = ast.parse("def factory(root, files, prefix, work, budget):\n    total = 0\n").body[0]
    wrapper.body += [read, ast.Return(ast.Name(id="read", ctx=ast.Load()))]
    ns = {"C": C, "limit": lambda _: 1 << 20}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[wrapper], type_ignores=[])),
                 str(path), "exec"), ns)
    return ns["factory"]


class BudgetAcknowledgment(unittest.TestCase):
    def test_completed_whole_read_survives_post_budget_failure(self):
        C = original_reader()
        factory = actual_read_factory(C)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            raw = b"one complete immutable manufactured file\n"
            (root/"whole.bin").write_bytes(raw)
            files = {"whole.bin": C.pin(raw)}
            prefix, work = {"verified_files": {}}, {}
            calls = []
            def after_hash_budget():
                calls.append(1)
                if len(calls) == 2:
                    raise RuntimeError("post-read deadline")
            read = factory(root, files, prefix, work, after_hash_budget)
            with self.assertRaisesRegex(RuntimeError, "post-read deadline"):
                read("whole.bin")
            self.assertEqual(prefix, {"verified_files": files})
            self.assertEqual(work, {"retained_file_reads_attempted": 1,
                                    "retained_file_bytes_verified": len(raw),
                                    "retained_file_reads_completed": 1})
            self.assertEqual(len(calls), 2)
            # A prior refusal cannot read even this now-missing file.
            (root/"whole.bin").unlink()
            refused_prefix, refused_work = {"verified_files": {}}, {}
            def before_read_budget():
                raise RuntimeError("pre-read deadline")
            refused = factory(root, files, refused_prefix, refused_work, before_read_budget)
            with self.assertRaisesRegex(RuntimeError, "pre-read deadline"):
                refused("whole.bin")
            self.assertEqual((refused_prefix, refused_work), ({"verified_files": {}}, {}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
