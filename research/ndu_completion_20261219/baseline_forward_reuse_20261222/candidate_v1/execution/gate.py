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
    "baseline_state", "baseline_blocks", "baseline_io", "baseline_reuse")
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
    if "strict_contract" not in sys.modules:
        strict=load("strict_contract",root/"source/strict_contract.py")
    else:
        strict=sys.modules["strict_contract"]
        need(Path(strict.__file__).resolve(strict=True)==root/"source/strict_contract.py",
             "fixed_strict_contract_module")
    index=json.loads((root/"fixed_directions/INDEX.json").read_bytes())
    strict.index_check(index)
    need(f["plan"]["science"]["direction_admission"]==strict.ADMISSION_PLAN,
         "exact_separate_direction_read_and_fraction_caps")
    directions={}
    for name,pin in index["files"].items():
        observed=identity(root/name)
        need(observed==pin,"saved_strict_direction_source_unchanged")
        directions[name]=observed
    receipt=json.loads((root/"fixed_directions/PUBLICATION.json").read_bytes())
    parent=json.loads((root/"fixed_directions/PARENT_RESULT.json").read_bytes())
    strict.publication_check(receipt,parent,index)
    review=json.loads((root/"S3_REVIEW_SOURCE.json").read_bytes())
    qualification=json.loads((root/"qualification/STRICT_ENDPOINT_BOUNDARY_RECEIPT.json").read_bytes())
    need(qualification["schema"]=="hepta.strict-margin.endpoint-boundary-receipt.v1"
         and qualification["passed"] is True and type(qualification["actual_H_exit_code"]) is int
         and qualification["actual_H_exit_code"]==0
         and all(qualification[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof")),
         "actual_finite_S3_boundary_receipt")
    need(identity(root/"qualification/STRICT_ENDPOINT_BOUNDARY_RESULT.json")==qualification["result_identity"],
         "actual_S3_boundary_result_identity")
    qresult=json.loads((root/"qualification/STRICT_ENDPOINT_BOUNDARY_RESULT.json").read_bytes())
    boundary=json.loads((root/"BOUNDARY_PLAN.json").read_bytes())
    need(qresult["schema"]=="hepta.strict-margin.endpoint-boundary-result.v1"
         and qresult["passed"] is True and qresult["failure"] is None
         and len(qresult["cases"])==len({v["name"] for v in qresult["cases"]})==115
         and [v["name"] for v in qresult["cases"]]==boundary["case_names"]
         and qresult["legacy_case_names"]==boundary["case_names"][:70]
         and qresult["stage_case_names"]==boundary["case_names"][70:88]
         and qresult["cache_case_names"]==boundary["case_names"][88:]
         and all(v["expected_error"]==boundary["cache_expected_errors"].get(v["name"])
                 and (v["name"] not in boundary["cache_expected_errors"] or
                      v["rejection"]["message"]==v["expected_error"]) for v in qresult["cases"])
         and all(v["expected"]==("raises_ValueError" if v["name"] in boundary["raises_ValueError"]
                                else "predicate_true") for v in qresult["cases"])
         and all(v["passed"] is True for v in qresult["cases"])
         and all(qresult[k]==0 for k in ("model_calls","reverse_API_calls","LP_solves",
             "NPZ_decodes","original_inputs_read","real_endpoint_calls"))
         and qresult["source_files"]==qualification["source_files"]
         and qresult["source_manifest_sha256"]==qualification["source_manifest_sha256"]
            ==identity(root/"S3_REVIEW_SOURCE.json")["sha256"],"complete_finite_S3_boundary_result")
    bound={name:{k:pin[k] for k in ("bytes","sha256")} for name,pin in review["files"].items()}
    need(qualification["source_files"]==bound
         and all(identity(root/name)==pin for name,pin in bound.items()),
         "S3_boundaries_bind_exact_current_changed_source")
    return dict(source=source, runtime=runtime, extra=extra, previous=prior,
                directions=directions, phase=phase), bindings, f
