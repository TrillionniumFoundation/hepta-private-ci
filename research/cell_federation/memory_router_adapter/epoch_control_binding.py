"""Freeze every project source, pinned risk module, proof and compiled Rust input."""
from pathlib import Path
import sys

from .io_bound import MAX_CONTROL, read_bounded
from .records import decoded, digest, require
from .run_model_controls import frozen_inputs

PROTOCOL_SHA256 = "cb5ebd5d091668b51b52dd3236f33d84cdeb4448b929f5c96caf42c7844f7a18"
OLD_SOURCE_SHA256 = "c56cc71b404485c0e68e908c5c0da0416253136dce69f36a573797997ca1f469"
PROOFS = {
    "stopping":"1127a9075ae3b89fb1eaa6990ece3ff7e7a7176ddee193baceba573cd88812b0",
    "query_epochs":"35ec616091393933613751f989cdc9bce961cfe3b875916bfb92cc0e3466955a",
}
PRIOR_RESULTS = {
    "first_failed":("0f83cb2dae438008db69dfe11688e7a75f80e3b15e1dab74b4831dd9f214e25e", "failed"),
    "separate_continuation":("9b533967286c13b63dbd20f408127586d657490a4e65c86ac8e7c359c334072f", "passed"),
}


def load_plan(base):
    raw = read_bounded(base/"EPOCH_CONTROL_PROTOCOL_V2.json", MAX_CONTROL)
    require(digest(raw) == PROTOCOL_SHA256, "query_frozen_v2_protocol")
    plan = decoded(raw)
    require(plan["schema"] == "hepta.memory-router.cold-query-owner-controls.v2"
            and [case["id"] for case in plan["cases"]] == ["Q0"+str(i) for i in range(1, 10)],
            "query_exact_nine_cases")
    return plan


def load_manifest(path, sha256):
    raw = read_bounded(Path(path), MAX_CONTROL)
    require(digest(raw) == sha256, "query_frozen_source_manifest")
    value = decoded(raw)
    require(value["schema"] == "hepta.memory-router.query-epoch-source.v1"
            and value["dynamic_loads_for_review"] == []
            and 57 < len(value["sources"]) <= 192, "query_source_closure")
    sources = {}
    for item in value["sources"]:
        path = Path(item["path"])
        require(not path.is_absolute() and ".." not in path.parts
                and item["path"] not in sources, "query_source_relative_unique_member")
        sources[item["path"]] = item
    old = read_bounded(Path(value["original_source_manifest"]), MAX_CONTROL)
    require(digest(old) == OLD_SOURCE_SHA256, "query_original_57_manifest")
    previous = decoded(old)
    require(previous["source_commit"] == "14256e7b573f4445fbb2aec12432a3c0af5563b4"
            and len(previous["sources"]) == 57, "query_original_source_scope")
    require(all(sources.get(item["path"]) == item for item in previous["sources"]),
            "query_no_original_57_source_change")
    deferred_path = "tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"
    require(value["deferred_functions_not_executed"] == [dict(
        path=deferred_path, function="compare_upstream", line=549,
        source_sha256=sources[deferred_path]["sha256"], imports=[
            "import torch",
            "from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients, renewal_scan"])],
        "query_explicit_unused_upstream_comparison")
    require(value["forbidden_runtime_import_roots"] == [
        "torch", "tools.hcsn.direct_stem_20261227.upstream"],
        "query_archived_comparison_is_not_runtime_dependency")
    return value


def frozen(repository, manifest, compiled_build, risk_source):
    require(sys.flags.optimize == 0, "query_assertion_guards_must_be_enabled")
    plan = load_plan(repository/"research/cell_federation/memory_router_adapter")
    core = frozen_inputs(repository, manifest, Path(compiled_build))
    risk_root = Path(risk_source)
    require(risk_root.is_absolute() and str(risk_root) == manifest["risk_source_directory"],
            "query_actual_pinned_risk_import_directory")
    actual_risk = []
    require(len(manifest["risk_sources"]) == len(plan["risk_sources"]) == 2,
            "query_complete_two_module_risk_closure")
    for item, declared in zip(manifest["risk_sources"], plan["risk_sources"], strict=True):
        require(item == declared, "query_pinned_risk_source_record")
        path = risk_root/Path(item["path"]).name
        raw = read_bounded(path, 65536)
        require(len(raw) == item["bytes"] and digest(raw) == item["sha256"],
                "query_actual_risk_source_changed")
        actual_risk.append(dict(loaded_path=str(path), **item))
    require(set(manifest["proofs"]) == set(PROOFS)
            and set(manifest["prior_results"]) == set(PRIOR_RESULTS), "query_external_binding_scope")
    proof_rows, prior_rows = {}, {}
    for name, expected in PROOFS.items():
        item = manifest["proofs"][name]
        raw = read_bounded(Path(item["path"]), MAX_CONTROL)
        require(digest(raw) == item["sha256"] == expected and len(raw) == item["bytes"],
                "query_exact_reviewed_proof")
        proof_rows[name] = item
    for name, (expected, status) in PRIOR_RESULTS.items():
        item = manifest["prior_results"][name]
        raw = read_bounded(Path(item["path"]), MAX_CONTROL)
        value = decoded(raw)
        require(digest(raw) == item["sha256"] == expected and len(raw) == item["bytes"]
                and value["status"] == status, "query_prior_status_and_bytes_preserved")
        prior_rows[name] = dict(**item, status=status, new_model_or_cell_calls=0)
    return dict(core=core, risk=actual_risk, proofs=proof_rows, prior_results=prior_rows,
                original_57_source_manifest=OLD_SOURCE_SHA256, protocol=PROTOCOL_SHA256)


def loaded_sources(repository, manifest, risk_source):
    require(not any(name == root or name.startswith(root+".")
        for name in tuple(sys.modules) for root in manifest["forbidden_runtime_import_roots"]),
        "query_unused_upstream_comparison_was_imported")
    expected = {item["path"]:item for item in manifest["sources"]}
    risk_paths = {Path(item["path"]).stem:Path(risk_source)/Path(item["path"]).name
                  for item in manifest["risk_sources"]}
    loaded = {}
    for name, module in tuple(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if file is None:
            continue
        path = Path(file).absolute()
        try:
            relative = str(path.relative_to(repository))
        except ValueError:
            relative = None
        if relative is not None:
            require(relative in expected, "query_loaded_project_module_not_frozen:"+relative)
            raw = read_bounded(path, MAX_CONTROL)
            require(digest(raw) == expected[relative]["sha256"],
                    "query_loaded_project_source_changed")
            loaded[name] = dict(path=str(path), sha256=digest(raw))
        elif name in risk_paths:
            require(path == risk_paths[name], "query_risk_module_loaded_from_foreign_path")
            raw = read_bounded(path, 65536)
            pin = next(item for item in manifest["risk_sources"] if Path(item["path"]).stem == name)
            require(digest(raw) == pin["sha256"], "query_risk_loaded_bytes_changed")
            loaded[name] = dict(path=str(path), sha256=digest(raw))
        elif name.startswith(("research.cell_federation.", "tools.hcsn.")):
            raise ValueError("query_project_module_outside_bound_repository:"+name)
    require(set(risk_paths) <= set(loaded), "query_actual_risk_modules_not_loaded")
    return loaded
