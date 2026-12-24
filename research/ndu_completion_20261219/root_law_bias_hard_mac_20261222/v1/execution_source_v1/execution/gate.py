"""Frozen-source/runtime admission precedes either finite qualification or real training."""
import json
from pathlib import Path
import sys
from bootstrap import frozen, need, identity
from contract import plans, select, ENTRY
from legacy_gate import runtime_check
from upstream import upstream
import runtime_extra

SCIENCE = ("bias_edit", "bias_fit", "bridge_io", "directed_path", "endpoint_law",
    "endpoint_metrics", "endpoint_row", "exact_law", "forward_ledger", "pinned_inputs",
    "row_evidence", "row_metrics", "row_ops", "weight_inputs", "weight_witness",
    "proposal_core", "reference_graph", "fit_reference", "root_acceptance",
    "root_work", "endpoint_pass", "prototype", "check_geometry", "check_graph", "qualify",
    "backtrack_math", "backtrack_state", "backtrack_inputs", "backtrack_work",
    "backtrack_runtime", "backtrack_prototype", "exact_cost", "direction_certificate",
    "candidate_gate", "bounded_npz", "hard_mac_actual")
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
    index = json.loads((root / "fixed_directions/INDEX.json").read_bytes())
    need(index["schema"]=="hepta.root-law-bias.hard-mac-direction-index.v1"
         and index["no_new_model_or_LP_execution"] is True,"fixed_hard_MAC_direction_sources")
    expected={"fixed_directions/CERTIFICATE_"+str(s)+".json" for s in (7103,8207,9301)}
    expected|={"fixed_directions/CANDIDATE_"+str(s)+"_"+str(k)+".json"
               for s in (7103,8207,9301) for k in range(8)}
    expected|={"fixed_directions/PUBLICATION.json","fixed_directions/PARENT_RESULT.json"}
    need(set(index["files"])==expected,"exact_hard_MAC_input_documents")
    directions={}
    for name,pin in index["files"].items():
        observed=identity(root/name)
        need(observed==pin,"saved_direction_source_unchanged")
        directions[name]=observed
    receipt=json.loads((root/"fixed_directions/PUBLICATION.json").read_bytes())
    need(receipt["schema"]=="hepta.hard-mac.direction-publication-receipt.v1"
         and receipt["complete_direction_preparation"] is True
         and receipt["source_and_runtime_unchanged"] is True
         and all(type(receipt[k]) is int and receipt[k]==0 for k in
             ("child_exit_code","parent_exit_code","actual_H_exit_code","actual_ref_exit_code"))
         and all(receipt[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof","all_content_and_blob_equal"))
         and receipt["kernel_final_waitid"]=="ECHILD"
         and receipt["publication"]==receipt["actual_ref_commit"],"actual_S2_before_science_import")
    review=json.loads((root/"S3_REVIEW_SOURCE.json").read_bytes())
    qualification=json.loads((root/"qualification/HARD_MAC_BOUNDARY_RECEIPT.json").read_bytes())
    need(qualification["schema"]=="hepta.hard-mac.S3-boundary-receipt.v1"
         and qualification["passed"] is True and type(qualification["actual_H_exit_code"]) is int
         and qualification["actual_H_exit_code"]==0
         and all(qualification[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof")),
         "actual_finite_S3_boundary_receipt")
    need(identity(root/"qualification/HARD_MAC_BOUNDARY_RESULT.json")==qualification["result_identity"],
         "actual_S3_boundary_result_identity")
    qresult=json.loads((root/"qualification/HARD_MAC_BOUNDARY_RESULT.json").read_bytes())
    need(qresult["schema"]=="hepta.hard-mac.S3-boundary-result.v1"
         and qresult["passed"] is True and qresult["failure"] is None
         and len(qresult["cases"])==42 and len({v["name"] for v in qresult["cases"]})==42
         and all(v["passed"] is True for v in qresult["cases"])
         and all(qresult[k]==0 for k in ("model_calls","reverse_API_calls","LP_solves",
             "NPZ_decodes","original_inputs_read","real_endpoint_calls"))
         and qresult["source_files"]==qualification["source_files"],"complete_finite_S3_boundary_result")
    bound={name:{k:pin[k] for k in ("bytes","sha256")} for name,pin in review["files"].items()}
    need(qualification["source_files"]==bound
         and all(identity(root/name)==pin for name,pin in bound.items()),
         "S3_boundaries_bind_exact_current_changed_source")
    return dict(source=source, runtime=runtime, extra=extra, previous=prior,
                directions=directions, phase=phase), bindings, f
