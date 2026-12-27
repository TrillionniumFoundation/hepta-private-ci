"""Freeze new documents and AST only; never import mathematical source."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
READS = (
    ("ndu_saturated_clock_rate_theory_v1/THEORY_ZH.md", "full theory: phi derivatives, compact rate optimization, fees"),
    ("ndu_saturated_clock_risk_bounds_v1/THEORY_ZH.md", "full theory: inherited strict domains and endpoint rules"),
    ("ndu_saturated_clock_risk_bounds_v1/source/risk_bounds.py", "full source: zero branches, fixed domain, retained strict calls"),
)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def put(name, obj):
    raw = (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    with (ROOT / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if (ROOT / name).read_bytes() != raw:
        raise IOError("metadata full readback")
    return {"path": name, **pin(raw)}


def main():
    if (ROOT / "SOURCE_MANIFEST.json").exists() or (ROOT / "HANDOFF.json").exists():
        raise ValueError("new create-only source freeze")
    pins = []
    for name, scope in READS:
        file = BASE / name
        raw = file.read_bytes()
        package, relative = name.split("/", 1)
        manifest_path = BASE / package / "SOURCE_MANIFEST.json"
        manifest_raw = manifest_path.read_bytes()
        matching = [x for x in json.loads(manifest_raw)["members"] if x["name"] == relative]
        if len(matching) != 1 or pin(raw) != {k: matching[0][k] for k in ("bytes", "sha256")}:
            raise ValueError("previous frozen source identity differs: " + name)
        pins.append({"path": str(file), **pin(raw), "scope": scope,
                     "frozen_manifest": {"path": str(manifest_path), **pin(manifest_raw)},
                     "exact_manifest_member_match": True})
    put("SOURCE_PINS.json", {
        "schema": "ndu.absorbing-poisson.source-pins.v1", "read_members": pins,
        "old_sources_modified": False, "old_modules_imported": False,
        "strict_backend_reexecution": False,
        "adapter_source_is_not_yet_frozen_or_admitted": True,
    })
    put("AUTHOR_INTERFACE_ALIGNMENT.json", {
        "schema": "ndu.absorbing-poisson.interface-alignment.v1",
        "basis": "runtime_hia explicit author message; not actual data admission",
        "adapter_directory": str(BASE / "runtime_hia_saturated_jump_adapter_v1"),
        "adapter_source_manifest": None,
        "internal_children": "old hard gross minus per-modality incremental old fee",
        "internal_stop": "old stop gross",
        "common_outside": "old static15 plus old critic fee",
        "reported_branch_identity": "internal child minus common equals old exact external net",
        "shifted_net_driver_equivalence_claim": False,
        "old_input_locator_only": {
            "path": str(BASE / "ndu_b2_saved_word_domain_v1/actual_v1/INPUT_RESULT.original.json"),
            "bytes": 1311551,
            "sha256": "1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a",
            "opened_or_hashed_by_this_task": False,
        },
        "coefficients_scope": "public JSON F64 projections if used; no new typed-word read here",
        "new_target_model_media_array_reads": 0,
    })
    put("SOURCE_ONLY_PROTOCOL.json", {
        "schema": "ndu.absorbing-poisson.source-only-protocol.v1",
        "status": "SOURCE_AND_THEORY_ONLY",
        "qualification_or_runtime_entry": None,
        "actual_parameters_horizon_steps": None,
        "math_source": "source/poisson_bounds.py",
        "formal_model": "one accepted marked event then absorption; bounded fixed context",
        "existing_operators_or_prices_changed": False,
        "root_is_sole_future_scientific_launcher": True,
        "source_formula_limits": {"modes_max": 4, "outcomes_each": 2, "input_Fraction_bits": 4096,
                                  "registered_steps_max": 4096},
        "prior_QP_256_bit_gate_unchanged": True,
        "prior_risk_A_energy_domain": "[0,1] x [0,1024]; same 192-bit backend; no new invocation",
        "future_algorithm": {
            "schedule": "N fixed before first solve; h=T/N; no adaptive refinement",
            "value_domain": "optimal invariant box plus h*K<=1 and child monotonicity",
            "policy_domain": "all-policy box or separate complete proof",
            "feedback_mode": "dissipative or lipschitz fixed before any result",
            "endpoint_global_solver_calls_max": "2*N (coincident endpoints may reuse admitted identical return)",
            "optional_anchor_global_solver_calls_max": "N",
            "all_backend_requests_returns": "caller retains original before any semantic assertion",
            "failure": "retain prefix, no new steps/precision/fee/cohort or silent mode substitution",
        },
        "actual_calls": {"formula": 0, "risk": 0, "QP": 0, "ODE": 0, "model": 0,
                         "codec": 0, "new_target": 0, "H": 0, "Git": 0},
    })
    records = []
    for file in sorted(ROOT.rglob("*.py")):
        raw = file.read_bytes()
        tree = ast.parse(raw, filename=str(file))
        compile(tree, str(file), "exec")
        records.append({"path": file.relative_to(ROOT).as_posix(), **pin(raw),
                        "defined_functions": [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]})
    put("STATIC_REVIEW.json", {
        "schema": "ndu.absorbing-poisson.static-only.v1",
        "AST_compile_only": records,
        "candidate_imports_or_mathematical_functions_executed": 0,
        "data_or_payoff_arrays_read": 0,
        "source_text_metadata_only": True,
        "authoring_history": "One apply_patch syntax validation failed before writing the new theory; corrected source-only write followed. No mathematical execution or old-source mutation occurred.",
        "critical_boundaries_explicit": [
            "optimal box does not imply all-policy box",
            "idle is not immediate Stop",
            "fee coordinate shifts dissipative driver",
            "comparison across payoffs needs common-domain gate",
            "fixed-table Markov optimal verification is a scalar comparison",
            "interval solver truth and feasible witness are external obligations",
            "feedback value loss is distinct from approximation value width",
            "instantaneous budget is not automatic cumulative or machine budget",
        ],
    })
    members = []
    for file in sorted(ROOT.rglob("*")):
        if file.is_file():
            if file.is_symlink():
                raise ValueError("new source regular files only")
            members.append({"path": file.relative_to(ROOT).as_posix(), **pin(file.read_bytes())})
    manifest = put("SOURCE_MANIFEST.json", {
        "schema": "ndu.absorbing-poisson.source-manifest.v1",
        "members": members, "status": "UNEXECUTED_MATHEMATICAL_SOURCE",
    })
    handoff = put("HANDOFF.json", {
        "schema": "ndu.absorbing-poisson.handoff.v1", "root": str(ROOT),
        "source_manifest": manifest, "members": len(members),
        "theory": {"path": "THEORY_ZH.md", **pin((ROOT / "THEORY_ZH.md").read_bytes())},
        "interface": {"path": "INTERFACE_ZH.md", **pin((ROOT / "INTERFACE_ZH.md").read_bytes())},
        "source": {"path": "source/poisson_bounds.py", **pin((ROOT / "source/poisson_bounds.py").read_bytes())},
        "status": "FROZEN_THEORY_AND_SOURCE_ONLY",
        "actual_formula_risk_QP_ODE_model_target_H_Git_calls": 0,
        "execution_runner_present": False,
        "conditional_enclosure_interface_not_actual_strategy_regret": True,
        "actual_adapter_source_or_profile_admission": False,
        "preserved_original_sources": True,
    })
    for file in ROOT.rglob("*"):
        if file.is_file():
            file.chmod(0o444)
    print(json.dumps({"handoff": handoff, "manifest": manifest,
                      "members": len(members), "AST_only_files": len(records),
                      "mathematical_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()

