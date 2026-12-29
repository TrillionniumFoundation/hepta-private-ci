#!/usr/bin/env python3
"""Closed-world semantic verifier for Lane D owner-local candidate source."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("objective.compiler", "utility.ndu", "control.runtime")
MAPS = {module: f"docs/modules/{module}/IMPLEMENTATION_MAP.json" for module in MODULES}
REQUIRED_DOCS = (
    "docs/contracts/OBJECTIVE_ERRORS.json",
    "docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md",
    "docs/readiness/NDU_SYSTEM_EXECUTION.md",
    "docs/readiness/CONTROL_RUNTIME_EXECUTION.md",
    "docs/readiness/LANE_D_MATURITY.json",
    "docs/readiness/LANE_D_PROTOCOLS.json",
    "docs/readiness/LANE_D_GAP_CLOSURE.json",
    "docs/delivery/LANE_D_WORK_PACKAGE_OVERLAY.json",
    "docs/governance/MODULE_IMPLEMENTATION_BASELINE.md",
    "qualification/module-execution-dossiers/detail/objective.compiler.md",
    "qualification/module-execution-dossiers/detail/utility.ndu.md",
    "qualification/module-execution-dossiers/detail/control.runtime.md",
)
ALLOWED_PREFIXES = (
    "codex-rs/hepta-objective/",
    "codex-rs/hepta-ndu/",
    "codex-rs/hepta-control-plane/",
    "docs/contracts/OBJECTIVE_ERRORS.json",
    "docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md",
    "docs/readiness/NDU_SYSTEM_EXECUTION.md",
    "docs/readiness/CONTROL_RUNTIME_EXECUTION.md",
    "docs/readiness/LANE_D_",
    "docs/delivery/LANE_D_WORK_PACKAGE_OVERLAY.json",
    "docs/governance/MODULE_IMPLEMENTATION_BASELINE.md",
    "docs/modules/objective.compiler/IMPLEMENTATION_MAP.json",
    "docs/modules/utility.ndu/IMPLEMENTATION_MAP.json",
    "docs/modules/control.runtime/IMPLEMENTATION_MAP.json",
    "qualification/module-execution-dossiers/detail/objective.compiler.md",
    "qualification/module-execution-dossiers/detail/utility.ndu.md",
    "qualification/module-execution-dossiers/detail/control.runtime.md",
    "scripts/hepta-lane-d-semantic-conformance.py",
    "scripts/test_hepta_lane_d_scope.py",
    "scripts/test_hepta_lane_d_truth_boundary.py",
    ".github/workflows/hepta-lane-d-semantic-conformance.yml",
)


def fail(message: str) -> None:
    raise SystemExit("FAIL_HEPTA_LANE_D_SEMANTIC_CONFORMANCE: " + message)


def need(condition: bool, message: str) -> None:
    if not condition:
        fail(message)


def load(path: str) -> dict[str, Any]:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                fail(f"duplicate JSON key {path}:{key}")
            result[key] = value
        return result

    try:
        value = json.loads(
            (ROOT / path).read_text(encoding="utf-8"), object_pairs_hook=pairs
        )
    except (OSError, ValueError) as error:
        fail(f"cannot read JSON {path}: {error}")
    need(isinstance(value, dict), f"JSON object required: {path}")
    return value


def verify_map(module: str) -> tuple[str, ...]:
    mapping = load(MAPS[module])
    need(mapping.get("module") == module, f"{module} map identity")
    need(mapping.get("authorityDelta") == "none", f"{module} authority delta")
    # v3 owns a list of declared roots; sourceRoot is its compatibility alias.
    # Retain legacy scalar maps without rewriting the canonical registry.
    raw_roots = mapping.get("declaredRoots", mapping.get("sourceRoot"))
    if isinstance(raw_roots, str):
        raw_roots = [raw_roots]
    need(isinstance(raw_roots, list) and raw_roots, f"{module} invalid owner root list")
    if "declaredRoots" in mapping and "sourceRoot" in mapping:
        alias = mapping["sourceRoot"]
        if isinstance(alias, str):
            alias = [alias]
        need(alias == raw_roots, f"{module} owner root aliases differ")
    if "resolvedRoots" in mapping:
        need(
            mapping["resolvedRoots"] == raw_roots,
            f"{module} owner root aliases differ: resolvedRoots",
        )
    resolved_owners = set()
    owner_roots = []
    for owner_root in raw_roots:
        need(
            isinstance(owner_root, str)
            and owner_root
            and "\\" not in owner_root
            and ":" not in owner_root
            and not Path(owner_root).is_absolute()
            and ".." not in Path(owner_root).parts
            and Path(owner_root) != Path("."),
            f"{module} invalid owner root",
        )
        resolved = (ROOT / owner_root).resolve()
        need(resolved.is_relative_to(ROOT.resolve()), f"{module} owner-root escape")
        need(resolved.is_dir(), f"{module} missing owner root {owner_root}")
        need(resolved not in resolved_owners, f"{module} invalid owner root duplicates")
        resolved_owners.add(resolved)
        owner_roots.append(Path(owner_root).as_posix())
    need(mapping.get("operations"), f"{module} operations")
    for operation in mapping["operations"]:
        source_path = operation["sourcePath"]
        need(
            any(
                (ROOT / source_path).resolve().is_relative_to(owner)
                for owner in resolved_owners
            ),
            f"{module} source escapes owner root: {source_path}",
        )
        need((ROOT / source_path).is_file(), f"missing source {source_path}")
        source = (ROOT / source_path).read_text(encoding="utf-8")
        symbol = operation["nativeSymbol"].split("::")[-1]
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", symbol):
            need(
                re.search(rf"\b(?:fn|struct)\s+{re.escape(symbol)}\b", source)
                is not None,
                f"missing native symbol {operation['nativeSymbol']}",
            )
        for test in operation.get("tests", []):
            test_path = test["path"]
            need(
                (ROOT / test_path).resolve().is_relative_to(ROOT.resolve()),
                f"{module} test-path escape: {test_path}",
            )
            need((ROOT / test_path).is_file(), f"missing test {test_path}")
            test_source = (ROOT / test_path).read_text(encoding="utf-8")
            test_symbol = test["symbol"]
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", test_symbol):
                need(
                    f"fn {test_symbol}" in test_source,
                    f"missing test symbol {test_symbol}",
                )

    return tuple(owner_roots)


def verify_truth_boundary(row: dict[str, Any], mapping: dict[str, Any]) -> None:
    """Validate declared boolean capabilities independently of descriptive prose."""
    module = row["module"]
    dimensions = row["dimensions"]
    boundary = mapping["claimBoundary"]
    for key in ("productionImplementation", "productExecutionProved"):
        need(boundary.get(key) is False, f"truth boundary {module} {key}")
    need(
        dimensions["productCaller"].get("authenticatedProductionEstablished") is False
        and boundary.get("authenticatedProductionProductExecutionProved", False)
        is False,
        f"truth boundary {module} authenticated production",
    )
    need(
        dimensions["productionWriter"].get("activated") is False
        and boundary.get("productionWriterActivated", False) is False,
        f"truth boundary {module} production writer activation",
    )
    for key in ("independentAcceptance", "activation", "release"):
        need(
            boundary.get(key) is False and dimensions[key].get("established") is False,
            f"truth boundary {module} {key}",
        )
    read_only = boundary.get("requestLocalReadOnlyProductExecutionProved", False)
    need(type(read_only) is bool, f"truth boundary {module} read-only claim type")
    callers = mapping.get("productCallers", [])
    need(isinstance(callers, list), f"truth boundary {module} invalid caller list")
    if read_only:
        need(bool(callers), f"truth boundary {module} missing read-only caller")
    # A declared source must exist even when execution is unproved. Checking
    # that source does not establish execution or change any capability claim.
    for caller in callers:
        need(isinstance(caller, dict), f"{module} invalid caller declaration")
        path = caller.get("sourcePath")
        need(
            isinstance(path, str) and bool(path), f"{module} invalid caller source path"
        )
        target = (ROOT / path).resolve()
        need(target.is_relative_to(ROOT.resolve()), f"{module} caller-path escape")
        need(target.is_file(), f"{module} missing caller source {path}")
        native_symbol = caller.get("nativeSymbol")
        need(isinstance(native_symbol, str), f"{module} invalid caller native symbol")
        symbol = native_symbol.split("::")[-1]
        need(
            re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", symbol) is not None,
            f"{module} invalid caller native symbol",
        )
        need(
            re.search(
                rf"\bfn\s+{re.escape(symbol)}\b", target.read_text(encoding="utf-8")
            )
            is not None,
            f"{module} missing read-only caller symbol {symbol}",
        )


def verify_objective_product_operations(objective_map: dict) -> None:
    objective_operations = {
        operation["operation"] for operation in objective_map["operations"]
    }
    required_objective_operations = {
        "decode_source_envelope_json_v1",
        "validate_structure",
        "canonical_objective_intent_digest_v1",
        "admit_objective_v1",
        "compile_admitted_objective_v1",
        "check_feasibility_v1",
        "encode_authenticated_objective_function_v1",
        "validate_admission_profile_v1",
        "compile_authoritative_objective_v1",
        "encode_proof_bearing_objective_function_v1",
        "decode_objective_function_v1",
    }
    need(
        required_objective_operations <= objective_operations,
        "objective.compiler canonical operation mapping incomplete",
    )
    need(
        objective_map.get("checkpointedProductOperations")
        == [
            "decode_source_envelope_json_v1",
            "validate_structure",
            "validate_admission_profile_v1",
            "compile_authoritative_objective_v1",
            "encode_proof_bearing_objective_function_v1",
            "decode_objective_function_v1",
        ],
        "objective.compiler canonical product operation order",
    )
    wrapper = next(
        operation
        for operation in objective_map["operations"]
        if operation["operation"] == "admit_and_compile_objective_v1"
    )
    need(
        wrapper.get("productRole") == "compatibility_not_canonical_product_path",
        "objective.compiler convenience wrapper product-role drift",
    )


def verify_control_qualification_composition(mapping: dict[str, Any]) -> None:
    """Check the qualification profile without promoting product claims."""
    profile = mapping.get("qualificationComposition")
    need(isinstance(profile, dict), "control qualification composition missing")
    need(
        profile.get("state")
        == "typed_qualification_host_source_implemented_not_product_composed",
        "control qualification composition state",
    )
    for key in (
        "productionActivated",
        "controlRuntimeOwnerPublicationRecoveryProved",
        "targetHostQualificationProved",
        "authorityGranted",
    ):
        need(profile.get(key) is False, "control qualification claim " + key)
    need(profile.get("daemonConstructors") == [], "control daemon constructor claim")
    need(
        mapping.get("productCallerState") == "not_composed"
        and mapping.get("productionWriterState") == "not_composed",
        "control product composition requires separate implementation evidence",
    )
    need(profile.get("storeType") == "PlannerStoreV1", "control signed store owner")
    paths = {
        "hostPath": "codex-rs/hepta-supervisor/src/global_control.rs",
        "storePath": "codex-rs/hepta-control-plane/src/planner_store.rs",
        "commitPath": "codex-rs/hepta-control-plane/src/planner_store_plan.rs",
    }
    for key, source_path in paths.items():
        need(profile.get(key) == source_path, "control qualification path " + key)
    host = (ROOT / paths["hostPath"]).read_text(encoding="utf-8")
    for token in (
        "planner_store: PlannerStoreV1",
        "operation_result_digest(operation_identity)?",
        "self.planner_store.commit_plan_operation(",
        "with_authorized_grant_request_v1(",
    ):
        need(token in host, "control qualification host " + token)
    need(
        profile.get("recordSet")
        == ["sealed_decision_envelope", "operation_result", "optional_selected_plan"],
        "control checkpoint record set",
    )
    commit = (ROOT / paths["commitPath"]).read_text(encoding="utf-8")
    for token in (
        "RecordKind::Decision",
        "RecordKind::OperationResult",
        "RecordKind::SelectedPlan",
        "self.commit_record_batch(pending)",
    ):
        need(token in commit, "control checkpoint source " + token)
    legacy = profile.get("legacyImport")
    need(isinstance(legacy, dict), "control explicit legacy import")
    need(legacy.get("sourceWrites") is False, "control legacy source is read-only")
    need(
        legacy.get("legacyLockHeldThroughSignedCommit") is True,
        "control legacy writer exclusion",
    )


def verify() -> int:
    for path in REQUIRED_DOCS:
        need((ROOT / path).is_file(), f"missing document {path}")
    for module in MODULES:
        verify_map(module)

    objective_map = load(MAPS["objective.compiler"])
    objective_operations = {
        operation["operation"] for operation in objective_map["operations"]
    }
    required_objective_operations = {
        "decode_source_envelope_json_v1",
        "validate_structure",
        "canonical_objective_intent_digest_v1",
        "admit_objective_v1",
        "compile_admitted_objective_v1",
        "check_feasibility_v1",
        "encode_objective_function_v1",
        "decode_objective_function_v1",
    }
    need(
        required_objective_operations <= objective_operations,
        "objective.compiler canonical operation mapping incomplete",
    )
    need(
        objective_map.get("canonicalProductOperations")
        == [
            "decode_source_envelope_json_v1",
            "validate_structure",
            "admit_objective_v1",
            "compile_admitted_objective_v1",
            "encode_objective_function_v1",
            "decode_objective_function_v1",
        ],
        "objective.compiler canonical product operation order",
    )
    wrapper = next(
        operation
        for operation in objective_map["operations"]
        if operation["operation"] == "admit_and_compile_objective_v1"
    )
    need(
        wrapper.get("productRole") == "compatibility_not_canonical_product_path",
        "objective.compiler convenience wrapper product-role drift",
    )

    verify_objective_product_operations(objective_map)
    contract = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/hepta-objective-contract-consistency.py"),
            "verify",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    need(
        contract.returncode == 0,
        "objective canonical contract verification failed: "
        + (contract.stderr or contract.stdout).strip(),
    )

    objective = (
        ROOT / "codex-rs/hepta-objective/src/objective_admission.rs"
    ).read_text(encoding="utf-8")
    for token in [
        "MAX_PROFILE_CONSTRAINTS",
        "MAX_PROFILE_ENCODED_BYTES",
        "profile_encoded_size",
        'InvalidProfile("risk ordering")',
    ]:
        need(token in objective, "objective hardening " + token)

    ndu = (ROOT / "codex-rs/hepta-ndu/src/evaluator.rs").read_text(encoding="utf-8")
    for token in [
        "CONTRIBUTION_DIGEST_DOMAIN",
        "digest_contribution",
        "uncertainty:{axis}",
        "support_digests.push(contribution_digest)",
    ]:
        need(token in ndu, "NDU hardening " + token)

    planner = (ROOT / "codex-rs/hepta-control-plane/src/planner.rs").read_text(
        encoding="utf-8"
    )
    for token in [
        "LANE_D_FINAL_HARDENING_V1",
        "snapshot_policy_digest",
        "required_owner_set_digest",
        "evaluation_policy_digest",
        "resource_profile_digest",
        "prepared_digest != digest_prepared_plan(prepared)",
        "candidate_set_digest != digest_candidates(&prepared.feasible_candidates)",
        "validate_snapshot_for_planning(snapshot, now_micros)?;",
        "receipt.prepared_digest != prepared.prepared_digest",
        "resource_reservation_digest",
        "canonical_resource_reservation_digest(&request.resource_reservations)?",
        "receipt.resource_reservation_digest != prepared.resource_reservation_digest",
        "push_digest(&mut bytes, prepared.resource_reservation_digest)",
        "push_digest(&mut bytes, receipt.resource_reservation_digest)",
    ]:
        need(token in planner, "control hardening " + token)
    for struct_name in [
        "GlobalStateSnapshotV1",
        "PreparedPlanInputV1",
        "NduPlanEvaluationV1",
        "FeasiblePlanReceiptV1",
        "GrantRequestSetV1",
    ]:
        body = re.search(
            rf"pub struct {struct_name} \{{(.*?)\n\}}", planner, flags=re.S
        )
        need(
            body is not None and "    pub " not in body.group(1),
            f"{struct_name} output not sealed",
        )

    headings = {
        "docs/readiness/OBJECTIVE_COMPILER_EXECUTION.md": [
            "## 4. Deterministic compilation algorithm",
            "## 5. State machine and persistence",
            "## 11. Coding-entry checklist",
            "## Appendix A. Closed gap and protocol mapping",
        ],
        "docs/readiness/NDU_SYSTEM_EXECUTION.md": [
            "## 2. Cross-organ utility contract",
            "## 3. Multi-objective feasibility and Pareto policy",
            "## 11. Coding-entry checklist",
            "## Appendix A. Closed gap and protocol mapping",
        ],
        "docs/readiness/CONTROL_RUNTIME_EXECUTION.md": ["RCP-13", "RCP-14", "RCP-15"],
    }
    for path, tokens in headings.items():
        text = (ROOT / path).read_text(encoding="utf-8")
        for token in tokens:
            need(token in text, f"{path} missing {token}")

    gaps = load("docs/readiness/LANE_D_GAP_CLOSURE.json")
    gap_ids = {row["id"] for row in gaps.get("gaps", [])}
    for gap_id in [
        "LANE-D-OBJ-PROFILE-023",
        "LANE-D-NDU-UNCERTAINTY-024",
        "LANE-D-NDU-PROVENANCE-025",
        "LANE-D-RCP-INTEGRITY-026",
        "LANE-D-RCP-POLICY-027",
        "LANE-D-READINESS-028",
        "LANE-D-OBJ-WIRE-037",
        "LANE-D-OBJ-RECOVERY-038",
    ]:
        need(gap_id in gap_ids, "missing gap record " + gap_id)
    need(
        all(row.get("state") == "closed" for row in gaps["gaps"]),
        "repository gap not closed",
    )
    need(
        all(
            str(row.get("state", "")).endswith("required")
            for row in gaps["externalGates"]
        ),
        "external gate truth posture",
    )

    protocols = load("docs/readiness/LANE_D_PROTOCOLS.json")
    need(protocols.get("authorityDelta") == "none", "protocol authority delta")
    need(
        all(
            row.get("authority") in {"none", "deny_all"}
            for row in protocols["protocols"]
        ),
        "positive protocol authority",
    )

    maturity = load("docs/readiness/LANE_D_MATURITY.json")
    need(maturity.get("authorityDelta") == "none", "maturity authority delta")
    need(
        {row["module"] for row in maturity["modules"]} == set(MODULES),
        "maturity module closure",
    )
    for row in maturity["modules"]:
        verify_truth_boundary(row, load(MAPS[row["module"]]))
    verify_control_qualification_composition(load(MAPS["control.runtime"]))

    print(
        json.dumps(
            {
                "status": "PASS_HEPTA_LANE_D_SEMANTIC_CONFORMANCE",
                "modules": 3,
                "repositoryGaps": len(gaps["gaps"]),
                "externalGatesRemainExternal": True,
                "authorityGranted": False,
            },
            sort_keys=True,
        )
    )
    return 0


def git_value(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, text=True, capture_output=True
    )
    return result.stdout.rstrip("\n")


def verify_changes(base: str) -> int:
    head = git_value("rev-parse", "HEAD")
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    event = load(event_path) if event_path else {}
    need(
        os.environ.get("GITHUB_EVENT_NAME") != "pull_request"
        or "pull_request" in event,
        "pull-request event identity is missing",
    )
    if "pull_request" in event:
        request = event["pull_request"]
        need(isinstance(request, dict), "invalid pull-request event")
        need(base == request["base"]["sha"], "requested base differs from event base")
        source_head = request["head"]["sha"]
    else:
        source_head = event.get("after") or os.environ.get("GITHUB_SHA") or head
    for label, sha in (("base", base), ("source head", source_head)):
        need(
            isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{40}", sha) is not None,
            f"invalid {label} identity",
        )
        need(
            git_value("rev-parse", "--verify", f"{sha}^{{commit}}") == sha,
            f"{label} is not an exact commit",
        )
    need(head == source_head, "checkout is not the event source head")
    git_value("diff", "--exit-code", "HEAD", "--")
    merge_bases = git_value("merge-base", "--all", base, source_head).splitlines()
    need(len(merge_bases) == 1, "source range has no unique merge base")
    changed = [
        path
        for path in git_value(
            "diff",
            "--name-only",
            "-z",
            "--no-renames",
            merge_bases[0],
            source_head,
            "--",
        ).split("\0")
        if path
    ]

    # Scope comes from current owner maps and explicitly owned documents. Every
    # owner map is still validated, including on a PR that changes another lane.
    # This gate does not approve those other lanes or rescan historical deltas.
    owner_roots = []
    for module in MODULES:
        owner_roots.extend(verify_map(module))
    owned_prefixes = (
        *ALLOWED_PREFIXES,
        *(root + "/" for root in owner_roots),
        *(f"docs/modules/{module}/" for module in MODULES),
    )
    lane_changes = [
        path
        for path in changed
        if path in owner_roots
        or any(path == prefix or path.startswith(prefix) for prefix in owned_prefixes)
    ]
    print(
        json.dumps(
            {
                "status": "PASS_HEPTA_LANE_D_CHANGE_POLICY",
                "sourceHead": source_head,
                "sourceTree": git_value("rev-parse", f"{source_head}^{{tree}}"),
                "baseHead": base,
                "mergeBase": merge_bases[0],
                "changedPaths": len(lane_changes),
                "laneDChangedPaths": lane_changes,
                "otherLaneChangedPaths": len(changed) - len(lane_changes),
                "ownerMapsVerified": list(MODULES),
                "authorityGranted": False,
            },
            sort_keys=True,
        )
    )
    return 0


def self_test() -> int:
    # Exercise the actual reader and Git range policy, not a second decoder or
    # a statically true prefix expression. The suite uses temporary repositories.
    import unittest

    suite = unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent), pattern="test_hepta_lane_d_*.py"
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    need(result.testsRun > 0 and result.wasSuccessful(), "behavior regressions failed")
    print(
        json.dumps(
            {
                "status": "PASS_HEPTA_LANE_D_SELF_TEST",
                "testsRun": result.testsRun,
                "authorityGranted": False,
            },
            sort_keys=True,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("verify")
    sub.add_parser("self-test")
    changes = sub.add_parser("verify-changes")
    changes.add_argument("--base", required=True)
    args = parser.parse_args()
    if args.command == "verify":
        return verify()
    if args.command == "self-test":
        return self_test()
    return verify_changes(args.base)


if __name__ == "__main__":
    raise SystemExit(main())
