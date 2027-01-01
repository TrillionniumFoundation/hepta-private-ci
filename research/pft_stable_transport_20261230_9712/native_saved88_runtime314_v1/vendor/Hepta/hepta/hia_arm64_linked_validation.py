"""Explicit supplied Core/object/static-final-function validation.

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
from .hia_arm64_final_image import (
    Arm64FinalImageUnsupported, MAX_FINAL_BYTES, TARGET, bind_arm64_scalar_final_image,
)
from .hia_program import HIAProgramRejected

PROFILE = "hepta.hia.arm64-scalar-supplied-linked-function-semantics.v1"
SCHEMA = "hepta.hia.arm64-linked-function-validation.v1"
CHECKER_SOURCE_FILES = tuple(dict.fromkeys((
    *object_validation.CHECKER_SOURCE_FILES,
    "hia_arm64_final_image.py", "hia_arm64_linked_validation.py",
)))
ASSUMPTIONS = (*object_validation.ASSUMPTIONS,
    "One complete function interval in immutable static ELF bytes is bound; other executable instructions and startup are not proved.",
    "Declared ELF RX flags are file metadata, not an observation of actual loaded permissions or bytes.",
    "This profile does not authorize linking, loading, execution, adoption or any ARM Agent operation.")
_SCOPE = {
    "supplied_object_only": False, "re_emission_used": False,
    "whole_final_executable_semantics_proved": False, "loaded_image_checked": False,
    "runtime_mapping_permissions_checked": False, "native_execution_observed": False,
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
            raise RuntimeError("linked checker source must be an ordinary installed file")
        files[name] = object_validation.capture_regular(path, 8 * 1024 * 1024, budget)
    return {"files": files, "sha256": sha256(json.dumps(
        files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}


def _digest(data, maximum):
    return sha256(data).hexdigest() if type(data) is bytes and len(data) <= maximum else None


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
            raise Arm64FinalImageUnsupported("one exact explicit linked-function proof profile is required")
        if type(target) is not str or target != TARGET:
            raise Arm64FinalImageUnsupported("linked-function proof supports only aarch64-linux-android")
        if query_directory is not None:
            directory = Path(query_directory)
            directory.mkdir(parents=False, exist_ok=False)
            progress()
        result["checker_before"] = _checker_identity(budget)
        checked, function, _ = object_validation._core(source, budget)
        result["core_sha256"] = sha256(checked.canonical_bytes).hexdigest()
        bound = bind_arm64_scalar_final_image(object_bytes, final_bytes, function["name"], target)
        budget.check()
        result["linked_binding"] = bound.binding
        result["final_function_bytes_bound"] = True
        # The same Budget object includes capture, binding, the original five
        # fresh solver obligations, recheck and report publication.
        nested = object_validation._validate(source, object_bytes, target, budget,
            None if directory is None else directory / "object")
        result["object_validation"] = nested
        result["object_query_directory"] = "object" if directory is not None else None
        budget.check()
        again = bind_arm64_scalar_final_image(object_bytes, final_bytes, function["name"], target)
        if again != bound or nested.get("object_binding") != bound.object_binding:
            raise RuntimeError("complete object/final function relation changed or differs from the semantic subject")
        result["checker_after"] = _checker_identity(budget)
        if result["checker_after"] != result["checker_before"]:
            raise RuntimeError("linked checker source identity changed during validation")
        budget.check()
        if nested.get("ok") is True and nested.get("status") == "smt_validated_not_executed":
            if (nested.get("core_sha256") != result["core_sha256"]
                    or nested.get("input_sha256") != result["input_sha256"]
                    or nested.get("object_sha256") != result["object_sha256"]
                    or nested.get("target") != target
                    or nested.get("scope", {}).get("final_image_checked") is not False
                    or nested.get("scope", {}).get("loaded_image_checked") is not False):
                raise RuntimeError("original object proof identity or object-only scope differs")
            result.update(ok=True, status="linked_function_smt_validated_not_executed", claims={
                **nested["claims"], "same_complete_function_bytes": True,
                "unique_declared_rx_file_virtual_mapping": True})
        else:
            result.update(status=nested.get("status", "unknown"),
                          error=nested.get("error", {"type": "ObjectProofNotEstablished",
                                                     "message": "original object proof did not pass"}))
        progress()
        budget.check()
    except Exception as exc:
        result.update(ok=False, claims={}, status=(
            "unsupported" if isinstance(exc, (Arm64FinalImageUnsupported, Arm64ObjectUnsupported))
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


def validate_arm64_linked_function(source, object_bytes, final_bytes, *,
                                  target, profile, timeout_ms=15000, query_directory=None):
    """Consume supplied bytes with one original proof budget and explicit scope."""
    return _validate(source, object_bytes, final_bytes, target, profile,
                     object_validation.Budget(timeout_ms), query_directory)
