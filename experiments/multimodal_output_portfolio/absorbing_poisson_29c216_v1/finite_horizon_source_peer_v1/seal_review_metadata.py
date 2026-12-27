"""Source/identity review only. Never imports or invokes a candidate module.

All numerical conclusions are prose proofs or quoted saved root reports.
AST/compile below does not evaluate module code or create pycache.
"""
import ast
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent
SUBJECT = TASK / "runtime_hia_absorbing_poisson_finite_horizon_v1"
EXPECTED_MF = "a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614"


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_once(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path = HERE / name
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != data:
        raise IOError("Metadata write/readback mismatch")
    return identity(path)


def copy_once(source, name):
    data = source.read_bytes()
    path = HERE / name
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != data:
        raise IOError("Saved report copy mismatch")
    return identity(path)


def main():
    checks = []

    def check(label, condition):
        checks.append({"label": label, "passed": bool(condition)})
        if not condition:
            raise ValueError(label)

    mf_pin = identity(SUBJECT / "SOURCE_MANIFEST.json")
    check("subject manifest fixed SHA", mf_pin["sha256"] == EXPECTED_MF)
    manifest = json.loads((SUBJECT / "SOURCE_MANIFEST.json").read_text())
    members = manifest["members"]
    check("forty unique subject members", len(members) == 40 and len({x["name"] for x in members}) == 40)
    identities = []
    ast_results = []
    for member in members:
        path = SUBJECT / member["name"]
        actual = identity(path)
        check("member bytes/SHA: " + member["name"],
              (actual["bytes"], actual["sha256"]) == (member["bytes"], member["sha256"]))
        actual["relative_name"] = member["name"]
        identities.append(actual)
        if path.suffix == ".py":
            text = path.read_text()
            ast.parse(text, filename=str(path))
            compile(text, str(path), "exec", dont_inherit=True)
            ast_results.append({"name": member["name"], "AST_and_compile_only": True,
                                "module_execution": False})
    check("twenty-five subject Python syntax entries", len(ast_results) == 25)

    inherited = json.loads((SUBJECT / "metadata/INHERITED_SOURCE_PINS.json").read_text())
    inherited_checks = []
    for entry in inherited["files"]:
        copied = SUBJECT / entry["name"]
        original = Path(entry["original_path"])
        copied_pin = identity(copied)
        original_pin = identity(original)
        check("inherited original bytes: " + entry["name"],
              copied.read_bytes() == original.read_bytes() and
              (copied_pin["bytes"], copied_pin["sha256"]) == (entry["bytes"], entry["sha256"]))
        inherited_checks.append({"name": entry["name"], "original": original_pin,
                                 "copied": copied_pin, "byte_identical": True})

    full_read = [
        "HANDOFF.json", "SOURCE_MANIFEST.json", "THEORY_ZH.md", "PROTOCOL_ZH.md", "API_MAP_ZH.md",
        "metadata/FIXED_MATRIX.json", "metadata/RUNNER_ONLY_DIFF.patch",
        "source/fh_profile.py", "source/fh_enclosures.py", "source/fh_oracle.py",
        "source/fh_experiment.py", "source/run_once.py", "source/vendor/poisson_bounds.py",
        "source/rate_solve.py", "source/risk_bounds.py", "source/jump_model.py"
    ]
    reads = [{**identity(SUBJECT / name), "coverage": "complete source/text static reading",
              "relative_name": name} for name in full_read]
    for name in ["metadata/LOCAL_SOURCE_MANIFEST.original.json", "metadata/INHERITED_SOURCE_PINS.json"]:
        reads.append({**identity(SUBJECT / name), "coverage": "complete metadata identity comparison",
                      "relative_name": name})
    root_small = [
        TASK / "root_jump_adapter_actual_v1/RESULT.original.json",
        TASK / "root_jump_adapter_actual_v1/ROOT_COMPLETE_READBACK.json"
    ]
    copied_small = []
    for index, path in enumerate(root_small):
        reads.append({**identity(path), "coverage": "complete existing root report text; no replay"})
        copied_small.append(copy_once(path, ["LOCAL_RESULT.original.json", "ROOT_COMPLETE_READBACK.original.json"][index]))
    check("root small report fixed archive identity",
          json.loads(root_small[1].read_text())["archive_sha256"] ==
          "fac8e5f8f6635591928d128213c05626443d8366c31e24dd9a09cf6af9051c80")

    read_list = write_once("READ_LIST.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.read-list.v1",
        "subject_manifest": mf_pin,
        "complete_reads": reads,
        "other_manifest_members": "hash/identity and Python syntax only; not newly claimed full semantic reading",
        "old_actual_journal_or_source_zip_reaudit": False,
        "no_new_target_model_or_solver_reads_or_calls": True
    })
    identity_report = write_once("SOURCE_IDENTITIES.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.identities.v1",
        "subject_manifest": mf_pin, "members": identities,
        "inherited_original_comparisons": inherited_checks,
        "small_saved_reports_copied_byte_identically": copied_small
    })
    static_report = write_once("STATIC_REVIEW.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.static.v1",
        "status": "PASS_IDENTITY_AND_SYNTAX_ONLY", "metadata_assertion_count": len(checks),
        "checks": checks, "syntax_entries": ast_results,
        "candidate_imports": 0, "candidate_functions": 0, "new_numerical_runs": 0,
        "new_risk_QP_Euler_ODE_native_codec_model_target_calls": 0,
        "new_remote_or_Git_operations": 0,
        "counts_are_static_assertions_not_independent_experiments": True
    })
    findings = write_once("FINDINGS.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.findings.v1",
        "decision": "NO_NEW_DEFINITE_BLOCKER_IN_REVIEWED_CONDITIONAL_SCOPE",
        "subject_manifest_sha256": EXPECTED_MF,
        "mathematical_model": "fixed one-live-state absorbing independent Poisson clocks, T=1/4, N=4",
        "known_document_erratum": {
            "file": "THEORY_ZH.md", "section": 5,
            "issue": "two plus signs missing from displayed D recurrence",
            "source_formula_correct": True,
            "required_companion": "independent erratum or this pinned review; frozen subject unchanged"
        },
        "accepted_source_connections": [
            "original tight contract retained before separate I/J operational contract",
            "exact input versus Q24 representative bound and same feasible witness",
            "outward J, Euler, and D rounding with all original returns preserved",
            "held-policy loss uses K_J-rho, I optimal speed, J common policy domain",
            "remaining-time cells reversed to calendar policy",
            "final policy interval from U-W bound, common fee subtracted once"
        ],
        "immediate_stop": {
            "formal_VI": "S>=0 and all a_m(S)<=0 imply H(S)=-rho*S-kappa*S^3<=0 and V=S",
            "scope": "same payoff law, same fees, same information, Stop at time zero allowed",
            "stochastic_verification": "bounded predictable rates, nonexplosion, common box, jump comparison, true martingales and bounded stopping times required",
            "arbitrary_finite_horizon": "formal scalar VI; fixed T=1/4 policy box not silently extrapolated",
            "old_local_numeric_conclusions": "quoted existing root report, not independently recomputed here"
        },
        "does_not_claim": ["finite-horizon actual execution", "hardware completion under caps",
            "gain over immediate Stop", "original B2 or Brownian equivalence",
            "multi-jump or new-information optimum", "complete IEEE guarantee"]
    })
    own_members = []
    for name in ["REVIEW_ZH.md", "STOP_LAYER_ZH.md", "seal_review_metadata.py",
                 "READ_LIST.json", "SOURCE_IDENTITIES.json", "STATIC_REVIEW.json", "FINDINGS.json",
                 "LOCAL_RESULT.original.json", "ROOT_COMPLETE_READBACK.original.json"]:
        pin = identity(HERE / name)
        own_members.append({"name": name, "bytes": pin["bytes"], "sha256": pin["sha256"]})
    own_mf = write_once("SOURCE_MANIFEST.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.manifest.v1",
        "members": own_members, "source_review_only": True,
        "subject_manifest_sha256": EXPECTED_MF
    })
    handoff = write_once("HANDOFF.json", {
        "schema": "ndu.absorbing-poisson.finite-horizon.peer.handoff.v1",
        "status": "COMPLETE_SOURCE_MATH_PEER_WITH_STOP_SUPPLEMENT",
        "root": str(HERE), "subject_manifest": mf_pin, "peer_manifest": own_mf,
        "review": identity(HERE / "REVIEW_ZH.md"), "stop_layer": identity(HERE / "STOP_LAYER_ZH.md"),
        "read_list": read_list, "source_identities": identity_report,
        "static_review": static_report, "findings": findings,
        "scope": "source reading, symbolic proof, exact identity/syntax checks; no numerical execution",
        "candidate_imports_or_calls": 0, "new_numerical_runs": 0,
        "subject_files_modified": False,
        "remaining_definite_source_blockers_in_reviewed_scope": [],
        "known_document_erratum": "THEORY section 5 missing two plus signs; code already correct",
        "actual_numerical_launch_authority": "root only"
    })
    for path in HERE.iterdir():
        if path.is_file():
            path.chmod(0o444)
    print(json.dumps({"handoff": handoff, "peer_manifest": own_mf,
                      "metadata_assertions": len(checks), "AST_compile_only": len(ast_results),
                      "candidate_execution": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
