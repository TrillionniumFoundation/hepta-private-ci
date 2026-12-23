"""First-import byte gates and exact local scientific module locations."""
import ast
import json
from pathlib import Path
import sys
from bootstrap import frozen, need
from legacy_gate import runtime_check
from bridge_upstream import upstream
import runtime_extra

SCIENCE = ("forward_ledger", "row_ops", "directed_path", "exact_law", "full_row", "witness_compare",
           "pinned_inputs", "saved_anchor", "row_metrics", "row_evidence", "transfer_bounds",
           "bridge_io", "work_accounting", "attempt_bridge", "run_bridge")
REFERENCES = ("model", "positive_midpoint", "interval_math")


def literal_plan(root):
    tree = ast.parse((root / "source/run_bridge.py").read_bytes())
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in node.targets)]
    need(len(values) == 1, "one_plan_literal")
    return ast.literal_eval(values[0])


def check_modules(root, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if not complete and name not in sys.modules:
                continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve(strict=True) == directory / (name + ".py"),
                 "scientific_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == literal_plan(root), "frozen_plan")
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "source/INPUT_BINDINGS.json").read_bytes())
    previous = upstream(root, bindings)
    return dict(source=source, runtime=runtime, extra=extra, previous=previous), bindings, f
