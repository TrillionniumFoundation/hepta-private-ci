"""Source-equivalence and historical-loader checks; no scientific evaluation."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import symtable
import sys
import subprocess
import tempfile
import types
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
RELATIVE = Path("experiments/multimodal_output_portfolio/learning_direction_20261225")
OLD_IDENTIFIER = "".join(map(chr, [115, 116, 97, 116, 105, 99, 115]))
NEW_IDENTIFIER = "static_results"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(node):
    return ast.dump(node, include_attributes=False)


def verify(original_root, original_results, original_publication):
    old_study_path = original_root / RELATIVE / "shared_learning_study.py"
    old_study, new_study = old_study_path.read_bytes(), (HERE/"shared_learning_study.py").read_bytes()
    old_tree, new_tree = ast.parse(old_study), ast.parse(new_study)
    main = next(node for node in old_tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
    old_nodes = [node for node in ast.walk(old_tree) if isinstance(node, ast.Name) and node.id == OLD_IDENTIFIER]
    main_nodes = [node for node in ast.walk(main) if isinstance(node, ast.Name) and node.id == OLD_IDENTIFIER]
    assert len(old_nodes) == len(main_nodes) == 4
    assert sum(isinstance(node.ctx, ast.Store) for node in old_nodes) == 1
    assert sum(isinstance(node.ctx, ast.Load) for node in old_nodes) == 3
    assert not any(isinstance(node, ast.Name) and node.id == NEW_IDENTIFIER for node in ast.walk(old_tree))
    symbols = symtable.symtable(old_study.decode("utf-8"), str(old_study_path), "exec")
    main_symbols = next(table for table in symbols.get_children() if table.get_name() == "main")
    binding = main_symbols.lookup(OLD_IDENTIFIER)
    assert binding.is_local() and not binding.is_global() and not binding.is_nonlocal()

    class Rename(ast.NodeTransformer):
        def visit_Name(self, node):
            if node.id == OLD_IDENTIFIER:
                node.id = NEW_IDENTIFIER
            return node

    renamed = Rename().visit(old_tree)
    assert canonical(renamed) == canonical(new_tree), "more than the one local alpha-renaming changed"
    old_confirm = ast.parse((original_root/RELATIVE/"confirm_policy_class.py").read_bytes())
    new_confirm_path = HERE/"confirm_policy_class.py"
    new_confirm = ast.parse(new_confirm_path.read_bytes())
    old_functions = {n.name: n for n in old_confirm.body if isinstance(n, ast.FunctionDef)}
    new_functions = {n.name: n for n in new_confirm.body if isinstance(n, ast.FunctionDef)}
    unchanged = sorted(set(old_functions)-{"load_inputs", "main"})
    assert all(canonical(old_functions[name]) == canonical(new_functions[name]) for name in unchanged)
    assert set(new_functions)-set(old_functions) == {"load_historical_study"}
    module = types.ModuleType("maintenance_confirmation_check")
    module.__file__ = str(new_confirm_path)
    exec(compile(new_confirm_path.read_bytes(), str(new_confirm_path), "exec"), module.__dict__)
    result_raw = original_results.read_bytes()
    assert sha(result_raw) == module.ORIGINAL_RESULTS_SHA256
    frozen = json.loads(result_raw)["freeze"]["sources"]
    assert sha(old_study) == frozen["shared_learning_study.py"]
    primitive = original_root/RELATIVE.parent/"recursive_training_20261224"
    original_bytes = {name: (old_study if name == "shared_learning_study.py" else (primitive/name).read_bytes())
                      for name in frozen}
    assert all(sha(raw) == frozen[name] for name, raw in original_bytes.items())
    checks = []

    def rejected(name, call):
        before = {key: sys.modules.get(key) for key in ("shared_learning_study", "restricted_actor", "risk_kernel")}
        try:
            call()
        except ValueError:
            checks.append(name)
        else:
            raise AssertionError("accepted " + name)
        assert all(sys.modules.get(key) is value for key, value in before.items())

    def no_data(*args, **kwargs):
        raise AssertionError("maintenance qualification must not generate or evaluate data")

    with patch.object(np.random, "default_rng", side_effect=no_data):
        rejected("maintained_default_source_is_not_old_frozen_source",
                 lambda: module.load_inputs(original_results.parent))
        with tempfile.TemporaryDirectory(prefix="hepta-historical-loader-") as temp:
            tree = Path(temp)
            study_file = tree/"learning_direction_20261225/shared_learning_study.py"
            for name, raw in original_bytes.items():
                file = study_file if name == "shared_learning_study.py" else tree/"recursive_training_20261224"/name
                file.parent.mkdir(parents=True, exist_ok=True); file.write_bytes(raw)
            study_file.write_bytes(old_study+b"\nraise RuntimeError('must not execute unverified bytes')\n")
            rejected("bad_historical_source_rejected_before_execution",
                     lambda: module.load_historical_study(study_file, frozen))
            study_file.write_bytes(old_study)
            kernel = tree/"recursive_training_20261224/risk_kernel.py"
            kernel.write_bytes(original_bytes[kernel.name]+b"\n# modified dependency\n")
            rejected("bad_primitive_rejected_before_any_module_execution",
                     lambda: module.load_historical_study(study_file, frozen))
            kernel.write_bytes(original_bytes[kernel.name])
            sys.modules["risk_kernel"] = types.ModuleType("risk_kernel")
            rejected("unverified_preloaded_module_rejected",
                     lambda: module.load_historical_study(study_file, frozen))
            del sys.modules["risk_kernel"]
            old_path = list(sys.path)
            loaded = module.load_historical_study(study_file, frozen)
            assert loaded.__hepta_verified_source_sha256__ == frozen["shared_learning_study.py"]
            assert Path(loaded.__file__) == study_file and sys.path == old_path
            assert loaded.SIZE == 214 and loaded.PROTOCOL["hard_budget_units"] == 15
            checks.append("original_modules_load_only_after_all_hashes_match")
            assert module.load_historical_study(study_file, frozen) is loaded
            checks.append("verified_cache_reuse_preserves_source_identity")
    rejected("old_publication_receipt_does_not_approve_maintained_entry",
             lambda: module.verify_publication(original_publication))
    help_run = subprocess.run([sys.executable, str(new_confirm_path), "--help"],
                              capture_output=True, text=True, check=False)
    assert help_run.returncode == 0 and "--historical-study-source" in help_run.stdout
    assert sha(old_study_path.read_bytes()) == sha(old_study)
    assert sha(original_results.read_bytes()) == module.ORIGINAL_RESULTS_SHA256
    return {"schema": "hepta.policy-class.source-maintenance-check.v1", "status": "pass",
            "original_study_sha256": sha(old_study), "maintained_study_sha256": sha(new_study),
            "original_entry_sha256": sha((original_root/RELATIVE/"confirm_policy_class.py").read_bytes()),
            "maintained_entry_sha256": sha(new_confirm_path.read_bytes()),
            "original_identifier_codepoints": list(map(ord, OLD_IDENTIFIER)),
            "replacement_identifier": NEW_IDENTIFIER,
            "binding": {"scope": "main local", "assignments": 1, "loads": 3,
                        "original_lines": sorted(node.lineno for node in old_nodes),
                        "fresh_identifier": True},
            "normalized_ast_identical": True, "normalized_ast_sha256": sha(canonical(new_tree).encode()),
            "unchanged_confirmation_functions": unchanged, "loader_checks": checks,
            "cli_help_exit_code": help_run.returncode, "source_hashes": frozen,
            "original_results_sha256": module.ORIGINAL_RESULTS_SHA256,
            "original_sources_or_results_modified": False, "training_evaluation_or_confirmation_run": False,
            "random_generation_guard": "numpy.random.default_rng raises throughout source-loader checks"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-root", type=Path, required=True)
    parser.add_argument("--original-results", type=Path, required=True)
    parser.add_argument("--original-publication", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists():
        raise ValueError("use a new receipt path; preserve prior results")
    try:
        report = verify(args.original_root, args.original_results, args.original_publication)
    except Exception as error:
        args.receipt.write_text(json.dumps({"status": "fail", "error": repr(error)}, indent=2)+"\n")
        raise
    args.receipt.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
