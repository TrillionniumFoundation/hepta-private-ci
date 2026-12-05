"""Keep committed learning.artifacts claims separate from execution evidence."""

from pathlib import Path

if __package__:
    from .runtime_codex_evidence import canonical, load_json
else:
    from runtime_codex_evidence import canonical, load_json

STATUS_PATH = "qualification/learning-artifacts/STATUS.json"
MAP_PATH = "docs/modules/learning.artifacts/IMPLEMENTATION_MAP.json"
QUALIFICATION_POLICY = {
    "requiredTaskCount": 10,
    "skippedAccepted": False,
    "historicalResultAccepted": False,
    "exactCommitAndTreeRequired": True,
    "cleanBeforeAndAfterRequired": True,
    "fixedCommandAndDeadlineRequired": True,
    "nonemptyTestsRequired": True,
    "exactFilteredRegressionRequired": True,
    "retainedLogBindingRequired": True,
    "workflowRunAndAttemptRequired": True,
    "sourceObjectBindingRequired": True,
    "receiptSchema": "hepta.learning-artifacts-exact-head-qualification.v2",
    "receiptArtifact": "learning-artifacts-exact-head-<sha>-<run>-<attempt>/qualification.json",
}


def verify_artifact_claim_state(root: Path, findings) -> None:
    """Validate declarations only; a successful result is never a test receipt."""
    try:
        implementation = load_json(root / MAP_PATH)
        status = load_json(root / STATUS_PATH)
    except (OSError, ValueError) as error:
        findings.add("artifact_claim_input", str(error))
        return
    if not isinstance(implementation, dict) or not isinstance(status, dict):
        findings.add("artifact_claim_input", "artifact declarations must be objects")
        return
    findings.require(
        implementation.get("module") == "learning.artifacts",
        "artifact_map_module",
        "wrong artifact implementation map",
    )
    boundary = implementation.get("claimBoundary")
    findings.require(
        isinstance(boundary, dict),
        "artifact_claim_boundary",
        "artifact claim boundary must be explicit",
    )
    if isinstance(boundary, dict):
        for key in (
            "productionImplementation",
            "productExecutionProved",
            "independentAcceptance",
            "activation",
            "release",
        ):
            findings.require(
                boundary.get(key) is False,
                "artifact_false_completion",
                f"source mapping may not self-certify {key}",
            )
    findings.require(
        implementation.get("productionImplementation") is False,
        "artifact_false_completion",
        "source mapping may not claim production implementation",
    )
    declarations = canonical(implementation)
    findings.require(
        b'"COMPLETE"' not in declarations and b'"complete"' not in declarations,
        "artifact_unified_complete",
        "source mapping may not declare a unified COMPLETE state",
    )
    findings.require(
        status.get("schema") == "hepta.learning-artifacts-qualification-status.v1",
        "artifact_status_schema",
        "unexpected artifact status schema",
    )
    findings.require(
        status.get("module") == "learning.artifacts",
        "artifact_status_module",
        "wrong artifact status module",
    )
    findings.require(
        status.get("unifiedComplete") is False,
        "artifact_unified_complete",
        "source status cannot claim unified completion",
    )
    dimensions = status.get("dimensions")
    findings.require(
        isinstance(dimensions, dict),
        "artifact_status_dimensions",
        "artifact qualification dimensions are missing",
    )
    if isinstance(dimensions, dict):
        findings.require(
            dimensions.get("sourceImplementation") == "implemented",
            "artifact_status_source",
            "source implementation must be explicit",
        )
        findings.require(
            dimensions.get("exactHeadQualification") == "pending_current_candidate",
            "artifact_status_exact_head",
            "committed status cannot pre-claim its own qualification",
        )
        findings.require(
            dimensions.get("referenceHost")
            == "authenticated_in_process_api_under_qualification",
            "artifact_reference_host_scope",
            "source qualification covers the in-process owner API",
        )
        for key in (
            "targetHostDurability",
            "productionActivation",
            "independentAcceptance",
            "release",
        ):
            findings.require(
                dimensions.get(key) == "external_not_established",
                "artifact_status_external",
                f"{key} must remain external",
            )
    policy = status.get("qualificationPolicy")
    findings.require(
        isinstance(policy, dict) and set(policy) == set(QUALIFICATION_POLICY),
        "artifact_qualification_policy",
        "the complete qualification policy must be declared",
    )
    if isinstance(policy, dict):
        for key, expected in QUALIFICATION_POLICY.items():
            value = policy.get(key)
            findings.require(
                type(value) is type(expected) and value == expected,
                "artifact_qualification_policy",
                f"qualification policy differs for {key}",
            )
    findings.require(
        (root / "scripts/hepta-learning-artifacts-qualification.py").is_file(),
        "artifact_receipt_tool_missing",
        "artifact qualification entry point is missing",
    )
