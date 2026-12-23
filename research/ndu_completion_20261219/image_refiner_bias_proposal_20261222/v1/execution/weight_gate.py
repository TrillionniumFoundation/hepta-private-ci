"""Pre-import byte/runtime gate for the fixed shared-bias experiment."""
import json
from pathlib import Path
import sys
from bootstrap import frozen, need
from legacy_gate import runtime_check
from weight_upstream import upstream
import runtime_extra

SCIENCE = ("forward_ledger", "row_ops", "directed_path", "exact_law", "pinned_inputs",
           "row_metrics", "row_evidence", "bridge_io", "bias_fit", "bias_edit", "fit_physical",
           "endpoint_law", "endpoint_row", "endpoint_metrics", "seed_summary", "weight_witness",
           "weight_inputs", "weight_work", "weight_phases", "weight_driver")
REFERENCES = ("model", "positive_midpoint", "interval_math")


def literal_plan(root):
    plan = json.loads((root / "source/WORK_PLAN.json").read_bytes())
    need(plan["schema"] == "hepta.image-bias.work-plan.v1"
         and plan["seeds"] == [7103, 8207, 9301] and plan["inputs_per_seed"] == 512
         and plan["observed"] is None, "predeclared_plan")
    return plan


def check_modules(root, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if not complete and name not in sys.modules:
                continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve(strict=True)
                 == directory / (name + ".py"), "scientific_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == literal_plan(root) and f["limits"] == f["plan"]["resources"], "frozen_work_contract")
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "SOURCE_BINDINGS.json").read_bytes())
    prior = upstream(root, bindings)
    return dict(source=source, runtime=runtime, extra=extra, previous=prior), bindings, f
