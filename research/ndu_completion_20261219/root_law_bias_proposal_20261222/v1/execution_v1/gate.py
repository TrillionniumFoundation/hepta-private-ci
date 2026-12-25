"""Frozen-source/runtime admission precedes either finite qualification or real training."""
import json
from pathlib import Path
import sys
from bootstrap import frozen, need
from contract import plans, select, ENTRY
from legacy_gate import runtime_check
from upstream import upstream
import runtime_extra

SCIENCE = ("bias_edit", "bias_fit", "bridge_io", "directed_path", "endpoint_law",
    "endpoint_metrics", "endpoint_row", "exact_law", "forward_ledger", "pinned_inputs",
    "row_evidence", "row_metrics", "row_ops", "weight_inputs", "weight_witness",
    "proposal_core", "reference_graph", "fit_reference", "root_acceptance",
    "root_work", "endpoint_pass", "prototype", "check_geometry", "check_graph", "qualify")
REFERENCES = ("model", "positive_midpoint", "interval_math")


def check_modules(root, phase, complete):
    observed = {}
    for names, directory in ((SCIENCE, root / "source"), (REFERENCES, root / "source/references")):
        for name in names:
            if name not in sys.modules:
                continue
            need(Path(sys.modules[name].__file__).resolve(strict=True) == directory / (name + ".py"),
                 "fixed_module_location:" + name)
            observed[name] = str(directory / (name + ".py"))
    if complete:
        need(ENTRY[phase] in observed and all(n in observed for n in
             ("forward_ledger", "pinned_inputs", "model", "proposal_core", "reference_graph")),
             "actual_phase_entry_and_model_modules")
    return observed


def snapshot(root, freeze_sha, publication, receipt, receipt_sha, cache, phase, science_loaded=False):
    f, source = frozen(root, freeze_sha, publication, receipt, receipt_sha)
    need(f["plan"] == plans(root), "complete_literal_work_plans")
    select(f, phase)
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir())
         and sys.pycache_prefix == str(cache), "unused_fresh_bytecode_cache")
    runtime = runtime_check(json.loads((root / "execution/RUNTIME.json").read_bytes()))
    extra = runtime_extra.check(json.loads((root / "execution/RUNTIME_EXTRA.json").read_bytes()), root, science_loaded)
    bindings = json.loads((root / "SOURCE_BINDINGS.json").read_bytes())
    prior = upstream(root, bindings, phase)
    return dict(source=source, runtime=runtime, extra=extra, previous=prior, phase=phase), bindings, f
