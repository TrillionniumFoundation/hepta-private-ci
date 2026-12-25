"""Frozen-source/runtime admission precedes either finite qualification or real training."""
import json
from pathlib import Path
import sys
from bootstrap import frozen, need, identity, load
from contract import plans, select, ENTRY
from recovered_runtime import runtime_check
from upstream import upstream
import runtime_extra

SCIENCE = ("bias_edit", "bias_fit", "bridge_io", "directed_path", "endpoint_law",
    "endpoint_metrics", "endpoint_row", "exact_law", "forward_ledger", "pinned_inputs",
    "row_evidence", "row_metrics", "row_ops", "weight_inputs", "weight_witness",
    "proposal_core", "reference_graph", "fit_reference", "root_acceptance",
    "root_work", "endpoint_pass", "prototype", "check_geometry", "check_graph", "qualify",
    "backtrack_math", "backtrack_state", "backtrack_inputs", "backtrack_work",
    "backtrack_runtime", "backtrack_prototype", "exact_cost", "direction_certificate",
    "candidate_gate", "bounded_npz", "hard_mac_actual", "margin_certificate",
    "strict_slots", "strict_contract", "strict_admission_io",
    "staged_metrics", "staged_root", "staged_decision", "staged_work",
    "baseline_state", "baseline_blocks", "baseline_io", "baseline_reuse",
    "e96_pair_slot", "e96_sparse_budget", "e96_qual_owner_io", "e96_endpoint_inputs",
    "e96_search", "e96_work", "e96_backtrack_prototype", "e96_bias_edit",
    "e96_backtrack_runtime", "e96_staged_decision",
    "robust_backtrack_prototype", "robust_staged_root", "robust_decision", "robust_search",
    "robust_work", "closed_history", "closed_origin", "closed_origin_state", "closed_origin_bytes",
    "saved_error_math", "saved_error_budget", "external_inputs", "external_pair_support",
    "external_endpoint_pass", "external_pair_runtime", "paired_predicates", "external_prototype",
    "ray_training_arrays", "ray_inputs", "ray_fresh_support", "ray_endpoint_pass",
    "ray_pair_runtime", "ray_fixed_prototype")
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
    for name in ("e96_saved_roles", "e96_saved_reference", "e96_saved_rows", "e96_saved_control",
                 "e96_saved_registry", "e96_backtrack_saved", "e96_saved_outputs", "e96_prerequisites",
                 "closed_saved_io", "closed_baseline_saved", "robust_saved_rows", "robust_saved_control",
                 "robust_saved_registry", "robust_backtrack_saved", "robust_saved_outputs",
                 "robust_prerequisites", "ray_prerequisites", "external_saved_baseline",
                 "external_saved_roles", "external_saved_arrays", "external_saved_rows",
                 "external_saved_robust", "external_saved_registry", "external_saved_pairs",
                 "external_saved_outputs", "ray_saved_baseline", "ray_saved_arrays", "ray_saved_rows",
                 "ray_saved_registry", "ray_saved_pairs", "ray_saved_outputs"):
        if name in sys.modules:
            expected = root / "execution" / (name + ".py")
            need(Path(sys.modules[name].__file__).resolve(strict=True) == expected,
                 "fixed_parent_module_location:" + name)
            observed[name] = str(expected)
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
    directions=dict(fixed_model_pairs=identity(root/"FIXED_MODEL_PAIRS.json"),
                    ray_inputs=identity(root/"RAY_INPUTS.json"),
                    ray_H_status=identity(root/"RAY_H_STATUS.json"),
                    ray_dispatch=identity(root/"RAY_DISPATCH.json"))
    policy=json.loads((root/"PREREQUISITE_POLICY.json").read_bytes())
    request=json.loads((root/"ACTUAL_PREREQUISITES.json").read_bytes())
    if "e96_prerequisites" not in sys.modules:
        prerequisite=load("e96_prerequisites",root/"execution/e96_prerequisites.py")
    else:
        prerequisite=sys.modules["e96_prerequisites"]
        need(Path(prerequisite.__file__).resolve(strict=True)==root/"execution/e96_prerequisites.py",
             "fixed_prerequisite_module")
    def read_json(path,pin):
        before=identity(path)
        need(before=={k:pin[k] for k in ("bytes","sha256")} and before["bytes"]<=1<<20,
             "fixed_bounded_prerequisite_document")
        with path.open("rb") as stream:raw=stream.read(before["bytes"]+1)
        need(len(raw)==before["bytes"] and identity(path)==before,"same_complete_prerequisite_bytes")
        return json.loads(raw),before
    qualified=prerequisite.check(root,request,source["files"],read_json,policy)
    publication_document,unused=read_json(receipt,source["receipt"])
    if "ray_prerequisites" not in sys.modules:
        added=load("ray_prerequisites",root/"execution/ray_prerequisites.py")
    else:
        added=sys.modules["ray_prerequisites"]
        need(Path(added.__file__).resolve(strict=True)==root/"execution/ray_prerequisites.py",
             "fixed_new_boundary_receipt_module")
    state_qualification=added.state_check(root,f,source["files"]["SOURCE_FREEZE.json"],
        publication_document,read_json,policy)
    return dict(source=source, runtime=runtime, extra=extra, previous=prior,
                directions=directions, qualified_components=qualified,
                state_qualification=state_qualification, phase=phase), bindings, f
