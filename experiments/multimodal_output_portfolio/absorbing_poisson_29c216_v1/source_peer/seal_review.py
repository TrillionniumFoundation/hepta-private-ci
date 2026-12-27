"""Metadata-only seal: hash/read text and parse AST; never import a candidate."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "runtime_hia_saturated_jump_adapter_v1"
MF_SHA = "c95a7fda58a93b1e8803b8362e1110ae8283f5b63708849d643bc8fcfd69ece4"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def create(name, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    with (HERE / name).open("xb") as f:
        f.write(raw)
    if (HERE / name).read_bytes() != raw:
        raise IOError("Review metadata write differs")


def main():
    mf_raw = (ROOT / "SOURCE_MANIFEST.json").read_bytes()
    if sha(mf_raw) != MF_SHA:
        raise ValueError("Frozen review subject differs")
    mf = json.loads(mf_raw)
    full = {
        "API_MAP_ZH.md", "PROTOCOL_ZH.md", "THEORY_ZH.md",
        "metadata/DEPENDENCIES.json", "metadata/FIXED_MATRIX.json", "metadata/INPUT_BINDING.json",
        "source/jump_experiment.py", "source/jump_input.py", "source/jump_model.py",
        "source/rate_solve.py", "source/resource_port.py", "source/risk_bounds.py",
        "source/run_once.py", "source/vendor/__init__.py", "source/vendor/allocator.py",
        "source/vendor/modal_path_budget.py", "source/vendor/modal_recording.py",
        "reference/mm4_fees.py", "reference/mm4_public.py", "reference/mm4_result.py",
        "reference/modal_finite_objective.py", "reference/modal_finite_table.py",
        "reference/modal_native_adapter.py",
    }
    records, readlist, ast_count = [], [], 0
    names = set()
    for member in mf["members"]:
        name = member["name"]
        if name in names or Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Manifest layout differs")
        names.add(name)
        path = ROOT / name
        raw = path.read_bytes()
        actual = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        if actual != member:
            raise ValueError("Frozen member differs: " + name)
        if name.endswith(".py"):
            ast.parse(raw, filename=str(path))
            ast_count += 1
        records.append(actual)
        mode = "full_text_read" if name in full else "identity_only"
        note = None
        if name == "source/vendor/kl_portfolio_once.py":
            mode = "inherited_source_and_selected_full_functions"
            note = "Imports/constants, Interval, exact interval operations, strict_exp and its full positive backend, project/unproject, and guarded entry inspected; old KL optimizer/runner not reread or called."
        if name == "inputs/B2_RESULT.original.json":
            note = "Whole byte SHA only in this review; no JSON numerical parsing, input-word decode, target or candidate call."
        readlist.append(dict(actual, absolute_path=str(path), read_scope=mode, note=note))
    inherited = []
    dependencies = json.loads((ROOT / "metadata/DEPENDENCIES.json").read_bytes())
    for item in dependencies["unchanged_active_sources"]:
        old = Path(item["original_path"])
        row = {"name": item["name"], "original_path": str(old), "declared_sha256": item["sha256"]}
        if old.is_file():
            raw = old.read_bytes()
            row["original_actual"] = {"bytes": len(raw), "sha256": sha(raw)}
            row["same_original_bytes"] = raw == (ROOT / item["name"]).read_bytes()
            if not row["same_original_bytes"]:
                raise ValueError("Inherited source byte mismatch")
        else:
            row["original_actual"] = None
            row["same_original_bytes"] = None
        inherited.append(row)
    if (ROOT / "SOURCE_MANIFEST.json").read_bytes() != mf_raw:
        raise ValueError("Frozen manifest changed during metadata review")
    for item in records:
        p = ROOT / item["name"]
        raw = p.read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("Subject changed during review")
    create("SOURCE_IDENTITY_CHECKS.json", {
        "schema": "ndu.absorbing-poisson.adapter-review.identities.v1",
        "manifest": pin(ROOT / "SOURCE_MANIFEST.json"), "members": records,
        "member_count": len(records), "ast_only_count": ast_count, "identity_checks_passed": True,
        "source_unchanged_after_review": True, "inherited_sources": inherited,
        "meaning": "Source/metadata identity operations, not independent scientific experiments or candidate qualification",
        "candidate_imports": 0, "candidate_function_calls": 0, "risk_QP_ODE_calls": 0,
        "model_native_codec_new_target_calls": 0, "H_Git_operations": 0,
    })
    create("READ_LIST.json", {"subject": str(ROOT), "members": readlist,
        "additional_full_metadata": [pin(ROOT / "HANDOFF.json"), pin(ROOT / "SOURCE_MANIFEST.json")],
        "older_theory_manifest": pin(HERE.parent / "ndu_absorbing_poisson_theory_v1/SOURCE_MANIFEST.json"),
        "no_candidate_execution": True})
    checks = [
        ("SOURCE", "Complete MF, fixed old B2 result bytes/SHA, exact publication identities", "implemented_runtime_gate"),
        ("ROWS", "Only the two fixed shared development rows and fixed Stop15/eight paid endpoints", "implemented_runtime_gate"),
        ("OWNERS", "Original base/kernel/actuator/critic, row/packet/frame/output/payload linkage", "implemented_runtime_gate"),
        ("UPSTREAM", "Original complete normal/archive/typed/payload admission is externally bound, not reproved by metadata", "external_actual_prerequisite"),
        ("LAW", "Positive retained raw binary64 weights and exact normalization; no substituted event law", "implemented_runtime_gate"),
        ("COEFFICIENTS", "Public JSON binary64 reencoding explicitly distinct from reread typed words; four root records agree", "implemented_runtime_gate"),
        ("CASH", "Full fee identity and all nine original net cash identities", "implemented_runtime_gate"),
        ("MOMENTS", "a=E(Y-u), v=E[(Y-u)^2], v=Var+a^2 with full formed values retained", "implemented_runtime_gate"),
        ("OPTIMAL_DOMAIN", "Y and terminal in fixed I; nonnegative coefficients; 2A diam(I)<=1", "implemented_runtime_gate"),
        ("PATH_BUDGET", "Every original branch fits componentwise maximum branch allowance", "source_proved_for_fixed_original_helpers"),
        ("RATE_BUDGET", "All eighteen intensity-use inequalities; not cumulative multi-event budget", "implemented_runtime_gate"),
        ("RISK_QP", "Original strict domains and bit limits, exact feasible QP witness and same candidate gap", "implemented_runtime_gate"),
        ("REPRESENTATION", "Exact a/v retained and uniform dyadic representation error transferred to bounds", "implemented_runtime_gate"),
        ("RETENTION", "Actual request/return/exception, full typed readback, source-after, ZIP and final normal/receipt", "implemented_runtime_and_external_actual_gates"),
        ("COMMON_POLICY_DOMAIN", "Nonoptimal policy domain and its child gate", "not_implemented_in_local_adapter"),
        ("TIME_COMPOSITION", "Fixed step count, Euler remainder, all-state/time intervals, held witness feedback loss", "not_implemented_in_local_adapter"),
        ("STOP_AND_MULTIJUMP", "Immediate Stop and future actual transitions with updated state/resource/fees", "not_implemented_in_local_adapter"),
    ]
    create("ADMISSION_CHECKLIST.json", {
        "schema": "ndu.absorbing-poisson.adapter-review.admission.v1",
        "items": [{"id": key, "condition_or_rejection": desc, "status": status,
                   "actual_candidate_gate_result": None} for key, desc, status in checks],
        "no_future_passes_filled": True,
        "source_review_finding": "No definite blocker found for the declared local two-row anchor profile",
    })
    create("SCOPE.json", {
        "schema": "ndu.absorbing-poisson.adapter-review.scope.v1",
        "review_status": "SOURCE_ONLY_COMPLETE",
        "definite_source_math_blockers": [],
        "scope": "Fixed saved shared B2 two-row local Hamiltonian at Stop-gross anchor",
        "actual_case_results": None, "full_horizon_actual": None,
        "extension_status": "New finite-state model/proof/interface proposal only",
        "no_changes_to_frozen_subject_or_previous_theory": True,
        "authoring_notes": ["Two extension text tool submissions were aborted before dispatch; later smaller writes completed. No mathematical call or candidate execution was involved."],
    })
    excluded = {"SOURCE_MANIFEST.json", "HANDOFF.json"}
    review_members = [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                      for p in sorted(HERE.iterdir()) if p.is_file() and p.name not in excluded]
    create("SOURCE_MANIFEST.json", {"schema": "ndu.absorbing-poisson.adapter-review.source.v1", "members": review_members,
        "source_only": True, "review_subject_manifest_sha256": MF_SHA})
    create("HANDOFF.json", {
        "schema": "ndu.absorbing-poisson.adapter-review.handoff.v1",
        "status": "FROZEN_SOURCE_REVIEW_AND_NEW_MULTIJUMP_THEORY",
        "root": str(HERE), "subject_manifest": pin(ROOT / "SOURCE_MANIFEST.json"),
        "manifest": pin(HERE / "SOURCE_MANIFEST.json"),
        "review": pin(HERE / "REVIEW_ZH.md"),
        "extension": pin(HERE / "MULTIJUMP_EXTENSION_ZH.md"),
        "checklist": pin(HERE / "ADMISSION_CHECKLIST.json"),
        "metadata_result": pin(HERE / "SOURCE_IDENTITY_CHECKS.json"),
        "definite_blockers_in_declared_local_profile": [],
        "candidate_execution_or_actual_pass_claimed": False,
        "root_retains_actual_admission_publication_and_START": True,
    })
    for p in HERE.iterdir():
        if p.is_file():
            p.chmod(0o444)
    print(json.dumps({"handoff": pin(HERE / "HANDOFF.json"),
                      "manifest": pin(HERE / "SOURCE_MANIFEST.json"),
                      "subject_members_verified": len(records), "ast_only": ast_count,
                      "candidate_functions_executed": 0}, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
