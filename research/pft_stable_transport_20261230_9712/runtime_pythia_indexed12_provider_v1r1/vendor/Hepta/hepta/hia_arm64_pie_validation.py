"""Explicit supplied Core/object/Android-PIE-function validation.

The original object proof remains nested with its false final/live flags.
No target code is loaded or executed, and this profile grants no authority.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import time

from . import hia_arm64_object_validation as object_validation
from .hia_arm64_object_format import Arm64ObjectUnsupported, MAX_OBJECT_BYTES
from .hia_arm64_pie_image import (
    Arm64PieImageUnsupported, MAX_FINAL_BYTES, TARGET, bind_arm64_scalar_pie_image,
)
from .hia_program import HIAProgramRejected

PROFILE = "hepta.hia.arm64-scalar-supplied-pie-function-semantics.v1"
SCHEMA = "hepta.hia.arm64-pie-function-validation.v1"
CHECKER_SOURCE_FILES = tuple(dict.fromkeys((
    *object_validation.CHECKER_SOURCE_FILES,
    "hia_arm64_pie_image.py", "hia_arm64_pie_validation.py",
)))
ASSUMPTIONS = (*object_validation.ASSUMPTIONS,
    "One nonnegative aligned nonwrapping load bias B, also admitted by the actual OS/CPU address space, applies to all declared PIE addresses. Numeric bounds do not prove platform address admissibility. LOAD mappings are private/COW; literal file pages may occur at different virtual addresses.",
    "The immutable PIE is mapped with its declared 4096-byte virtual-page separation, and the complete selected function remains unchanged and executable throughout the call.",
    "The loader follows the admitted RELA, DT_DEBUG and reserved GOT write formats, performs no extra executable-text modifications, and resolves the declared imports correctly. The loader, kernel, shared libraries and their initialization are not proved.",
    "An actual caller reaches a recorded BL, establishes the original scalar/stack/LR preconditions and no asynchronous action changes the live code or private stack. C reachability and argument setup are not proved.",
    "The admitted PC-independent scalar instruction relation applies at B plus function_virtual_address for every recorded legal B. Direct BL targets and return addresses acquire the same B.",
    "Only one complete function in supplied file bytes is bound: not startup, PLT, C main, eight-input completeness, an entire ABI/ISA or physical loaded memory.",
    "This profile does not authorize linking, loading, execution, adoption or any ARM Agent operation.")
_SCOPE = {
    "supplied_object_only": False, "supplied_pie_file": True, "re_emission_used": False,
    "whole_final_executable_semantics_proved": False, "loaded_image_checked": False,
    "runtime_mapping_permissions_checked": False, "native_execution_observed": False,
    "loader_implementation_proved": False, "caller_reachability_proved": False,
    "execution_authority_granted": False, "adopted": False,
    "whole_isa_proved": False, "whole_abi_proved": False,
    "fp_simd_proved": False, "lean_kernel_proved": False,
    "loaded_python_correspondence_proved": False, "mcp_arm_execution_enabled": False,
}


def _checker_identity(budget):
    object_validation._selection()
    files, root = {}, Path(__file__).resolve().parent
    for name in CHECKER_SOURCE_FILES:
        path = root / name
        if path.is_symlink():
            raise RuntimeError("PIE checker source must be an ordinary installed file")
        files[name] = object_validation.capture_regular(path, 8 * 1024 * 1024, budget)
    return {"files": files, "sha256": sha256(json.dumps(
        files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}


def _digest(data, maximum):
    return sha256(data).hexdigest() if type(data) is bytes and len(data) <= maximum else None



def _original_proof_join(nested, bound):
    """Only inspect the fresh report returned inside this call, not a supplied receipt."""
    expected = (
        ("caller_precondition_is_satisfiable", "sat"),
        ("stack_accesses_within_owned_initialized_frame", "unsat"),
        ("integer_callee_state_and_sp_preserved", "unsat"),
        ("complete_straight_line_returns_to_restored_lr", "unsat"),
        ("full_x0_equals_zero_extended_core_result", "unsat"),
    )
    claims = {"core_result_equivalent", "bounded_private_stack_only",
              "integer_callee_state_preserved", "finite_normal_return",
              "nonvacuous_caller_precondition"}
    rows = nested.get("obligations")
    if (nested.get("schema") != object_validation.SCHEMA
            or nested.get("profile") != object_validation.PROFILE
            or type(rows) is not list or len(rows) != 5
            or any((r.get("name"), r.get("expected"), r.get("result")) != (name, wanted, wanted)
                   for r, (name, wanted) in zip(rows, expected))
            or set(nested.get("claims", {})) != claims
            or any(nested["claims"][key] is not True for key in claims)
            or nested.get("scope", {}).get("supplied_object_only") is not True
            or any(nested.get("scope", {}).get(key) is not False for key in
                   ("native_execution_observed", "whole_abi_proved", "whole_isa_proved",
                    "lean_kernel_proved", "adopted"))):
        raise RuntimeError("the original five complete obligations and object-only claims differ")
    total = 0
    for row in rows:
        query = row.get("smt2")
        if type(query) is not str:
            raise RuntimeError("complete original SMT text is missing")
        raw = query.encode("utf-8")
        total += len(raw)
        if (not raw or row.get("bytes") != len(raw)
                or row.get("smt2_sha256") != sha256(raw).hexdigest()
                or type(row.get("timeout_ms")) is not int or row["timeout_ms"] <= 0):
            raise RuntimeError("original SMT text or timeout identity differs")
    machine = nested.get("machine", {})
    if (total > object_validation.MAX_QUERY_BYTES
            or not nested.get("checker_before") or nested["checker_before"] != nested.get("checker_after")
            or not nested.get("solver_before") or nested["solver_before"] != nested.get("solver_after")
            or machine.get("full_text_consumed") is not True
            or type(machine.get("instructions_executed")) is not int
            or machine["instructions_executed"] * 4 != len(bound.text)):
        raise RuntimeError("original checker/solver/full-text identity is incomplete")


def _validate(source, object_bytes, final_bytes, target, profile, budget, query_directory):
    result = {
        "schema": SCHEMA, "profile": PROFILE, "ok": False, "status": "unknown",
        "target": target, "timeout_ms": budget.timeout_ms, "scope": dict(_SCOPE),
        "assumptions": list(ASSUMPTIONS), "claims": {},
        "input_sha256": _digest(source, object_validation.MAX_CORE_BYTES),
        "object_sha256": _digest(object_bytes, MAX_OBJECT_BYTES),
        "final_image_sha256": _digest(final_bytes, MAX_FINAL_BYTES),
        "final_function_bytes_bound": False,
    }
    directory = None

    def progress():
        if directory is not None:
            diagnostic = dict(result, ok=False, status="partial_diagnostic", claims={},
                computed_ok=result["ok"], computed_status=result["status"],
                finality={"terminal": False, "requires_successful_owner_terminal": True})
            object_validation._save(directory / "validation.json", diagnostic)

    try:
        budget.check()
        if type(profile) is not str or profile != PROFILE:
            raise Arm64PieImageUnsupported("one exact explicit PIE-function proof profile is required")
        if type(target) is not str or target != TARGET:
            raise Arm64PieImageUnsupported("PIE-function proof supports only aarch64-linux-android")
        if type(budget.timeout_ms) is not int or budget.timeout_ms != 15000:
            raise Arm64PieImageUnsupported("this finite PIE profile requires the original 15000 ms total budget")
        if query_directory is not None:
            candidate = Path(query_directory)
            candidate.mkdir(parents=False, exist_ok=False)
            directory = candidate
            progress()
        result["checker_before"] = _checker_identity(budget)
        checked, function, _ = object_validation._core(source, budget)
        result["core_sha256"] = sha256(checked.canonical_bytes).hexdigest()
        bound = bind_arm64_scalar_pie_image(object_bytes, final_bytes, function["name"], target)
        budget.check()
        result["pie_binding"] = bound.binding
        result["final_function_bytes_bound"] = True
        # The same Budget object includes capture, binding, the original five
        # fresh solver obligations, recheck and report publication.
        nested = object_validation._validate(source, object_bytes, target, budget,
            None if directory is None else directory / "object")
        result["object_validation"] = nested
        result["object_query_directory"] = "object" if directory is not None else None
        budget.check()
        again = bind_arm64_scalar_pie_image(object_bytes, final_bytes, function["name"], target)
        if again != bound:
            raise RuntimeError("complete object/PIE function relation changed or differs from the semantic subject")
        result["checker_after"] = _checker_identity(budget)
        if result["checker_after"] != result["checker_before"]:
            raise RuntimeError("PIE checker source identity changed during validation")
        budget.check()
        if nested.get("ok") is True and nested.get("status") == "smt_validated_not_executed":
            if (nested.get("core_sha256") != result["core_sha256"]
                    or nested.get("input_sha256") != result["input_sha256"]
                    or nested.get("object_sha256") != result["object_sha256"]
                    or nested.get("object_binding") != bound.object_binding
                    or nested.get("target") != target
                    or nested.get("scope", {}).get("final_image_checked") is not False
                    or nested.get("scope", {}).get("loaded_image_checked") is not False):
                raise RuntimeError("original object proof identity or object-only scope differs")
            _original_proof_join(nested, bound)
            result.update(ok=True, status="pie_function_smt_validated_not_executed", claims={
                **nested["claims"], "same_complete_function_bytes": True,
                "unique_declared_rx_file_virtual_mapping": True,
                "all_described_dynamic_write_ranges_outside_rx": True,
                "direct_bl_encodings_target_the_bound_function": True,
                "conditional_uniform_load_bias_function_relation": True})
        else:
            result.update(status=nested.get("status", "unknown"),
                          error=nested.get("error", {"type": "ObjectProofNotEstablished",
                                                     "message": "original object proof did not pass"}))
        progress()
        budget.check()
    except Exception as exc:
        result.update(ok=False, claims={}, status=(
            "unsupported" if isinstance(exc, (Arm64PieImageUnsupported, Arm64ObjectUnsupported))
            else "rejected" if isinstance(exc, HIAProgramRejected) else "unknown"),
            error={"type": type(exc).__name__, "message": str(exc)})
    result["elapsed_seconds"] = time.monotonic() - budget.started
    try:
        progress()
        budget.check()
    except Exception as exc:
        result.update(ok=False, claims={}, status="unknown",
                      publication_error={"type": type(exc).__name__, "message": str(exc)})
        try:
            progress()
        except OSError:
            pass
    return result


def validate_arm64_pie_function(source, object_bytes, final_bytes, *,
                                  target, profile, timeout_ms=15000, query_directory=None):
    """Consume supplied bytes with one Budget and explicit loader assumptions.

    Successful return still needs a successful bounded owner terminal;
    diagnostics never approve a proof or authorize execution.
    """
    return _validate(source, object_bytes, final_bytes, target, profile,
                     object_validation.Budget(timeout_ms), query_directory)
