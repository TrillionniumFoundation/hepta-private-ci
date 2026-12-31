"""Discover the scalar-call checker and any explicitly issued Agent profile.

Without an issued Agent profile this describes only the library/checkout
checker. Discovery never invokes a solver, compiler, loader or native image.
"""
from __future__ import annotations

from .hia_safe_core import (
    ARTIFACT_OBLIGATIONS, ARTIFACT_PROPERTY, ASSUMPTIONS, PINNED_Z3_VERSION,
    SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_LAYOUT, SCALAR_CALL_LIMITS,
    SCALAR_CALL_OPERATIONS, UNPROVED_OBLIGATIONS, WIDTHS_V2,
    _checker_source_identity,
)


def scalar_call_validation_description(*, agent_profile=None):
    """Return fresh, source-bound metadata; this is not a proof receipt."""
    result = {
        "schema": "hepta.hia.safe-core.scalar-calls.discovery.v1",
        "artifact_profile": SCALAR_CALL_ARTIFACT_PROFILE,
        "available_via_hia_verify": False,
        "available_via_python_api": True,
        "available_via_source_tree_cli": True,
        "proof_receipt_consumable_via_hia_evaluate_or_hia_adopt": False,
        "execution_authority_granted": False,
        "whole_language_soundness_proved": False,
        "selection": {"profile_version": 2, "artifact_layout": SCALAR_CALL_LAYOUT},
        "scope": {
            "core_schemas": ["hepta.hia.program.v8", "hepta.hia.program.v9"],
            "primitive_core_required": True, "explicit_exported_entries": 1,
            "minimum_functions": 2, "all_functions_reachable": True,
            "acyclic_call_graph_required": True, "blocks_per_function": 1,
            "returns_per_function": 1, "value_types": sorted(WIDTHS_V2),
            "allowed_declared_effects": ["trap"],
            "operations": sorted(SCALAR_CALL_OPERATIONS | {"call"}),
            "operation_constraints": {
                "int.shr.checked": "u64 value/result and a preceding function-local literal u64 count 32 only",
            },
            "constant_u64_shr32_machine_scope": (
                "Exact SHR RAX,CL bytes in a scalar-call proof using the restricted Core operation; "
                "every executed effective count must simplify to 32. Only existing unsigned/equality "
                "ZF/CF observations are modeled; OF/SF/PF/AF observations remain unsupported."
            ),
            "terminators": ["ret", "trap"],
            "proved_subject": "complete exported invocation; no reusable external callee contract",
        },
        "limits": dict(SCALAR_CALL_LIMITS),
        "property": ARTIFACT_PROPERTY,
        "obligations": [{"name": name, "expected": expected}
                        for name, expected in ARTIFACT_OBLIGATIONS],
        "assumptions": list(ASSUMPTIONS),
        "unproved_obligations": [dict(row) for row in UNPROVED_OBLIGATIONS],
        "excluded": ["source branches", "loops", "recursive calls", "multiple results",
                     "borrowed or owned memory", "signed integers", "floating point",
                     "SIMD", "concurrency"],
        "checker": {
            "name": "hepta.hia_safe_core.validate_safe_core_artifact",
            "source_identity": _checker_source_identity(),
            "producer_reemission_used": False,
            "required_solver": {"name": "Z3", "version": PINNED_Z3_VERSION},
        },
        "python_api": {
            "module": "hepta.hia_safe_core", "callable": "validate_safe_core_artifact",
            "positional_inputs": ["original_core", "object_bytes", "final_bytes"],
            "required_keyword_arguments": {"profile_version": 2,
                                           "artifact_layout": SCALAR_CALL_LAYOUT},
            "inputs": "exact original primitive Core and supplied object/final ELF bytes",
        },
        "source_tree_cli": {
            "requires_source_checkout": True,
            "argv_template": ["python3", "-B", "tools/check_hia_safe_core.py",
                "--source", "<source.hepta>", "--object", "<candidate.o>",
                "--image", "<candidate.so>", "--profile-version", "2",
                "--artifact-layout", SCALAR_CALL_LAYOUT, "--output", "<new-output-directory>"],
            "successful_status": "smt_validated_not_executed",
        },
        "remaining_tool_integration": (
            "A distinct explicit Agent selection, true exported-entry binding and independent "
            "receipt consumer are still required. The existing hia_verify single-function "
            "profile and its receipt boundary remain unchanged."
        ),
    }
    if agent_profile is not None:
        from copy import deepcopy
        from .hia_scalar_call_proof import METHOD, SERVICE_PROFILE
        result.update(
            available_via_hia_verify=True,
            proof_receipt_consumable_via_hia_evaluate_or_hia_adopt=True,
            agent_method=METHOD, agent_service_profile=SERVICE_PROFILE,
            agent_validation_profile=deepcopy(agent_profile),
            hia_verify_selection={"validation_profile": deepcopy(agent_profile),
                                  "claims": ["lowering_refinement"],
                                  "subject_kind": "native_artifact", "base_program": None},
            receipt_consumption=("The issued exact native proof is independently consumed on replay, "
                "evaluation and adoption. A frozen objective must require lowering_refinement to demand "
                "that claim. Ordinary build, ownership, evaluation and slot gates remain necessary; "
                "the proof receipt alone grants no execution authority."),
            remaining_tool_integration=("Resources, loops, recursive calls, independently callable internal "
                "callee contracts and changed v8/v9 call-program equivalence remain outside this profile. "
                "The default single-function validation profile and default objective remain unchanged."),
        )
    return result
