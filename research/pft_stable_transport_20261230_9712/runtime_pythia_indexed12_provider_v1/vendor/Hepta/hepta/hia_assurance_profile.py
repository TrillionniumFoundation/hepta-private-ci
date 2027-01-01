"""Discovery for the existing, bounded proof-and-load acceptance chain.

This profile adds no execution authority and no new tool argument. A client
selects it with an ordinary objective.v1 artifact; the installed execution
owner still decides which finite Core/machine domain can be admitted.
"""

PROFILE = "hia-checked-release-v1"
REQUIRED_CLAIMS = ("core_admission", "behavior_equivalence", "lowering_refinement")


def release_objective():
    """A conservative acceptance preset, without a performance-superiority claim."""
    return {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
            "required_claims": list(REQUIRED_CLAIMS), "allow_unchanged": True,
            "min_improvement_ratio": 0.0}


def has_release_claims(objective):
    return set(REQUIRED_CLAIMS) <= set(objective["required_claims"])


def release_description(*, installation, backend_profile, execution_profile,
                        core_validation_profile, native_validation_profile):
    available = execution_profile is not None
    return {"schema": "hepta.hia.agent.checked-release.v1", "profile": PROFILE,
        "available": available, "installation": installation,
        "backend_profile": backend_profile, "execution_profile": execution_profile,
        "core_validation_profile": core_validation_profile if available else None,
        "native_validation_profile": native_validation_profile if available else None,
        "required_claims": list(REQUIRED_CLAIMS),
        "selection": {
            "tool": "hia_context", "argument": "objective",
            "resource": "checked_release_objective" if available else None,
            "rule": "all required claims in an objective.v1 artifact under this installed checked execution profile",
            "context_manifest_field": "acceptance_profile",
            "custom_metrics_and_cost_policy_allowed": True,
            "operator_execution_selection_required": True},
        "obligations": {
            "core_admission": "exact candidate Core admitted under the installed language profile",
            "baseline_equivalence": "proved relation to the actual evaluation baseline, including unchanged Core reflexivity",
            "native_refinement": "independent proof for the exact candidate final artifact and build receipt; conditional machine-plan preservation is insufficient",
            "loaded_bytes": "both evaluation images require fresh final-byte proof and complete RX observations before and after calls in their owned child",
            "adoption": "reconsume exact original proof queries, execution subjects and load observations before slot mutation",
            "future_calls": "each lease invocation repeats fresh proof and loaded-byte checks; a retained receipt grants no execution authority"},
        "failure_policy": "missing, refuted, unknown, unsupported, stale, mismatched or incomplete evidence cannot satisfy a required obligation",
        "scope": "only the finite domain of the selected backend and validation profiles; all other domains remain unsupported",
        "unavailable_reason": (None if available else
            "select an existing checked scalar-call or selfhost scalar execution owner at worker installation; an objective cannot enable it"),
        "claims": {"whole_language_soundness_proved": False,
            "checker_implementation_correctness_proved": False,
            "hardware_or_host_correctness_proved": False,
            "absolute_safety_proved": False,
            "performance_superiority_proved": False,
            "execution_authority_granted": False}}
