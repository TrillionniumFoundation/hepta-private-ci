"""Explicit v8 leaf comparison through an independently verified v7 projection.

This adapter has its own subject and proof scope. It never widens the legacy
v1-v7 whitelist or relabels a legacy receipt as a proof about submitted v8 bytes.
The projection argument and this Python implementation are trusted, not
machine-proved. Native bytes, calls, effects beyond trap and resources are open.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
import time

from . import hia_native_helpers as _native_helpers
from . import hia_translation_validation as _legacy
from .hia_program import HIAProgramRejected, MAX_BYTES, verify_program
from .hia_scalar_proof_contract import (
    _same_plain_json, _source_identity as _legacy_source_identity,
    same_scalar_proof_scope,
)

SCHEMA = "hepta.hia.v8-leaf-translation-validation.v1"
PROFILE = "hia.v8-leaf-v7-projection-return-traps.v1"
SCOPE_SCHEMA = "hepta.hia.v8-leaf-proof-scope.v1"
SOURCE_SCHEMA = "hepta.hia.program.v8"
PROJECTION_SCHEMA = "hepta.hia.program.v7"
PROJECTION_RULE = "verified-v8-public-scalar-leaf-to-v7-v1"
MAX_TIMEOUT_MS = _legacy.MAX_TIMEOUT_MS
_LABELS = ("before", "after")
_PROOF_CLAIMS = (
    "all_input_behavior_equivalence_proved",
    "first_trap_code_preserved",
    "original_counterexample_replayed",
)


class _Unknown(Exception):
    pass


def _require_hosted_admission():
    # Presence matters: some existing selectors treat an empty value as selected.
    # Do not consult an owner identity, which may read files or call owner.check().
    if _native_helpers._manifest_environment():
        raise _Unknown("native_manifest_selection_outside_v8_leaf_profile")
    if _native_helpers.native_helpers_scope_active():
        raise _Unknown("native_helper_scope_outside_v8_leaf_profile")


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _bytes_identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def _source_identity():
    # Reuse the existing dependency inventory, not its closed checker-name map.
    identity = _legacy_source_identity("validate_translation")
    identity[Path(__file__).name] = sha256(Path(__file__).read_bytes()).hexdigest()
    return dict(sorted(identity.items()))


def _remaining_ms(deadline_ns):
    _require_hosted_admission()
    remaining = (deadline_ns - time.monotonic_ns()) // 1_000_000
    if remaining < 1:
        raise _Unknown("proof_deadline_exhausted")
    return min(remaining, MAX_TIMEOUT_MS)


def _leaf(checked, function):
    _require_hosted_admission()
    document = checked.as_dict()
    if checked.structured_bytes is not None or document["schema"] != SOURCE_SCHEMA:
        raise _Unknown("input_outside_primitive_v8_profile")
    functions = {fn["name"]: fn for fn in document["functions"]}
    if function not in functions:
        raise _Unknown("missing_selected_function")
    if function not in checked.scalar_entrypoints:
        raise _Unknown("not_a_public_scalar_entrypoint")
    fn = functions[function]
    if "return_loans" in fn:
        raise _Unknown("return_loans_outside_v8_leaf_profile")
    if len(fn["blocks"]) != 1:
        raise _Unknown("multiple_blocks_outside_v8_leaf_profile")
    block = fn["blocks"][0]
    if block["id"] != fn["entry"] or block["params"] != fn["params"]:
        raise _Unknown("entry_shape_outside_v8_leaf_profile")
    if block["term"]["op"] not in {"ret", "trap"}:
        raise _Unknown("control_flow_outside_v8_leaf_profile")
    if any(op["op"] == "call" for op in block["ops"]):
        raise _Unknown("calls_outside_v8_leaf_profile")
    try:
        # Keeps the existing scalar types, opcodes, effects and symbolic caps.
        _legacy._profile(fn)
    except _legacy._OutsideProfile as error:
        raise _Unknown(str(error)) from error
    return document, fn


def _project(document, fn):
    _require_hosted_admission()
    expected = {"schema": PROJECTION_SCHEMA, "module": document["module"],
                "functions": [deepcopy(fn)], "exports": [fn["name"]]}
    submitted = _wire(expected)
    # Fresh full verification; the original v8 authority is never substituted.
    checked = verify_program(submitted)
    _require_hosted_admission()
    if (checked.structured_bytes is not None
            or not _same_plain_json(checked.as_dict(), expected)
            or not _same_plain_json(checked.as_dict()["functions"][0], fn)):
        raise _Unknown("projection_changed_selected_function")
    return checked


def _new_result(function, timeout_ms):
    return {
        "schema": SCHEMA, "profile": PROFILE, "proof_scope_schema": SCOPE_SCHEMA,
        "status": "unknown", "reason": None,
        "function": function if type(function) is str else None,
        "requested_timeout_ms": timeout_ms if type(timeout_ms) is int else None,
        "subject": {"kind": "submitted_primitive_v8_core_comparison",
                    "selection": "selected_public_scalar_leaf",
                    "function": function if type(function) is str else None,
                    "before": None, "after": None, "signature": None},
        "projection": {"rule": PROJECTION_RULE, "target_schema": PROJECTION_SCHEMA,
                       "before": None, "after": None},
        "verification": {"originals": {"before": False, "after": False},
                         "projections": {"before": False, "after": False}},
        "admission_policy": {
            "kind": "hosted_python_without_selected_native_helpers",
            "manifest_key_presence": "refuse_including_empty",
            "active_scope": "refuse_including_empty_worker_scope",
            "checks": "entry_phase_boundaries_and_final_return",
            "atomic_selection_lock_held": False,
        },
        "legacy_evidence": None, "counterexample": None,
        "claims": {
            "all_input_behavior_equivalence_proved": False,
            "first_trap_code_preserved": False,
            "original_counterexample_replayed": False,
            "projection_implementation_machine_proved": False,
            "core_to_native_refinement_proved": False,
            "whole_language_soundness_proved": False,
            "serialized_receipt_authorizes_execution": False,
        },
        "property": {
            "id": "v8_leaf_all_input_return_and_first_trap_equivalence",
            "statement": "For every argument tuple of the selected original v8 "
                         "scalar signature, both original functions return the "
                         "same values or raise the same first specified Core trap.",
        },
        "assumptions": [
            {"id": "typed_inputs", "statement": "The entire original v8 programs "
             "are reverified; the quantified inputs have their selected scalar signature."},
            {"id": "projection_domain", "statement": "One public block, no calls, "
             "no resource types, no return_loans field, and effects at most trap; "
             "the original function is copied without changing any field."},
            {"id": "projection_semantics", "statement": "Within this domain the "
             "v8 loan-return feature is unreachable and the scalar operations, "
             "types, order, return and first-trap observations have v7 semantics."},
            {"id": "hosted_admission", "statement": "No native manifest selector "
             "or helper scope is active at the checked boundaries. Selection must "
             "remain unchanged during each phase; the checks do not acquire an "
             "atomic selection lock. Selected-native admission is outside this profile."},
            {"id": "trusted_implementation", "statement": "The recorded Python "
             "admission, projection, checker and interpreter implementations and "
             "the identified solver are trusted; their correctness is not machine-proved."},
            {"id": "loaded_source", "statement": "Loaded code corresponds to the "
             "recorded source files, without concurrent code or solver tampering; "
             "source hashes do not attest loaded memory."},
            {"id": "point_of_use", "statement": "Rebind exact submitted bytes and "
             "recompute at use. A serialized receipt grants no execution authority."},
        ],
        "unproved_obligations": [
            "machine_checked_projection_and_checker_soundness",
            "calls_call_closures_and_other_exports",
            "v8_resource_capability_and_returned_loan_semantics",
            "typed_module_symbols_imports_effect_masks_and_frame_abi",
            "compilation_object_bytes_relocations_linking_loading_and_isa",
            "normal_return_totality",
            "physical_resources_vm_budgets_time_energy_and_performance",
            "concurrency_signals_faults_and_hostile_process_modification",
        ],
        "checker": {"name": "hepta.hia_v8_leaf_translation.validate_v8_leaf_translation",
                    "kind": "trusted_executable_projection_and_smt_checker",
                    "source_identity": None, "source_identity_sha256": None,
                    "source_stable": False,
                    "runtime": {"implementation": platform.python_implementation(),
                                "version": platform.python_version()},
                    "machine_checked_implementation": False},
        "execution_authority": False,
    }


def _unestablished(result, reason):
    result.update(status="unknown", reason=reason, counterexample=None)
    for key in _PROOF_CLAIMS:
        result["claims"][key] = False


def _finish(result, started_ns, deadline_ns, identity):
    try:
        _require_hosted_admission()
    except _Unknown as error:
        _unestablished(result, str(error))
    if identity is not None:
        try:
            result["checker"]["source_stable"] = identity == _source_identity()
        except (OSError, ValueError) as error:
            result["checker"]["source_identity_error"] = type(error).__name__
    if (result["status"] in {"proved", "disproved"}
            and not result["checker"]["source_stable"]):
        _unestablished(result, "checker_source_changed_or_unavailable")
    result["wall_ns"] = time.monotonic_ns() - started_ns
    if (deadline_ns is not None and time.monotonic_ns() >= deadline_ns
            and result["status"] in {"proved", "disproved"}):
        _unestablished(result, "proof_deadline_exhausted")
    # Source observation above must not let a newly selected owner promote a result.
    try:
        _require_hosted_admission()
    except _Unknown as error:
        _unestablished(result, str(error))
    if result["status"] != "proved":
        result["unproved_obligations"].append("requested_equivalence_property_not_established")
    return result


def _legacy_bound(evidence, projections, function, identity):
    _require_hosted_admission()
    if type(evidence) is not dict:
        return False
    expected = {"schema": _legacy.SCHEMA, "profile": _legacy.PROFILE,
                "function": function, "scope": "selected_public_scalar_function"}
    for label in _LABELS:
        expected[label + "_sha256"] = projections[label].sha256
        expected[label + "_input_sha256"] = projections[label].input_sha256
    if any(not _same_plain_json(evidence.get(key), value)
           for key, value in expected.items()):
        return False
    if (type(evidence.get("status")) is not str
            or evidence["status"] not in {"proved", "disproved", "unknown"}):
        return False
    if evidence["status"] in {"proved", "disproved"}:
        checker = evidence.get("checker")
        expected_source = {key: value for key, value in identity.items()
                           if key != Path(__file__).name}
        if (type(checker) is not dict
                or not _same_plain_json(checker.get("source_identity"), expected_source)
                or evidence.get("execution_authority") is not False):
            return False
        solver = evidence.get("solver")
        if (type(solver) is not dict or type(solver.get("identity")) is not dict
                or solver.get("result") != (
                    "unsat" if evidence["status"] == "proved" else "sat")):
            return False
        if evidence["status"] == "proved":
            claims = evidence.get("claims")
            if (type(claims) is not dict
                    or claims.get("all_input_behavior_equivalence_proved") is not True
                    or claims.get("first_trap_code_preserved") is not True):
                return False
    return True


def validate_v8_leaf_translation(before, after, *, function, timeout_ms=2000):
    """Compare explicit primitive-v8 bytes in the narrow leaf profile.

    The entire originals are verified before selection. Only a newly verified
    v7 projection goes to the legacy checker; its unmodified receipt remains
    nested evidence. timeout_ms is a cooperative total ceiling for this new
    adapter, including admission, proof and replay; the solver receives only
    the remaining whole milliseconds. A supervising process is still needed
    for enforced wall-time/resource cleanup. This adapter adds no producer, retry
    or target-code execution. This entry refuses all native manifest selectors
    and all helper scopes; it does not clear them or alter legacy selection policy.
    """
    started = time.monotonic_ns()
    result = _new_result(function, timeout_ms)
    identity = None
    try:
        _require_hosted_admission()
    except _Unknown as error:
        _unestablished(result, str(error))
        return _finish(result, started, None, identity)
    if type(timeout_ms) is not int or not 1 <= timeout_ms <= MAX_TIMEOUT_MS:
        result["reason"] = "invalid_proof_timeout"
        return _finish(result, started, None, identity)
    deadline = started + timeout_ms * 1_000_000
    if type(function) is not str or not 1 <= len(function) <= 128:
        result["reason"] = "explicit_function_required"
        return _finish(result, started, deadline, identity)
    submitted = {"before": before, "after": after}
    for label, raw in submitted.items():
        if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES:
            result["reason"] = label + "_requires_bounded_primitive_bytes"
            return _finish(result, started, deadline, identity)
        result["subject"][label] = {"submitted": _bytes_identity(raw),
                                     "canonical": None, "schema": None,
                                     "selected_function_sha256": None}
    try:
        identity = _source_identity()
        result["checker"]["source_identity"] = deepcopy(identity)
        result["checker"]["source_identity_sha256"] = sha256(_wire(identity)).hexdigest()
    except (OSError, ValueError) as error:
        result.update(reason="checker_source_unavailable", error_type=type(error).__name__)
        return _finish(result, started, deadline, identity)
    originals, documents, functions, projections = {}, {}, {}, {}
    try:
        # Full original admission precedes extraction on both sides.
        for label, raw in submitted.items():
            _remaining_ms(deadline)
            try:
                originals[label] = verify_program(raw)
            except HIAProgramRejected as error:
                result.update(reason="invalid_" + label + "_program",
                              validation_error={"code": error.code, "message": str(error)})
                return _finish(result, started, deadline, identity)
            _remaining_ms(deadline)
            checked = originals[label]
            result["verification"]["originals"][label] = True
            result["subject"][label].update(
                canonical=_bytes_identity(checked.canonical_bytes),
                schema=checked.as_dict()["schema"])
        for label in _LABELS:
            _remaining_ms(deadline)
            documents[label], functions[label] = _leaf(originals[label], function)
            result["subject"][label]["selected_function_sha256"] = sha256(
                _wire(functions[label])).hexdigest()
        if _legacy._signature(functions["before"]) != _legacy._signature(functions["after"]):
            raise _Unknown("signature_mismatch")
        result["subject"]["signature"] = {
            "parameters": [p["type"] for p in functions["before"]["params"]],
            "returns": deepcopy(functions["before"]["returns"]),
        }
        for label in _LABELS:
            _remaining_ms(deadline)
            projections[label] = _project(documents[label], functions[label])
            result["verification"]["projections"][label] = True
            result["projection"][label] = {
                "canonical": _bytes_identity(projections[label].canonical_bytes),
                "function_sha256": sha256(_wire(functions[label])).hexdigest(),
                "original_canonical_sha256": result["subject"][label]["canonical"]["sha256"],
                "function_unchanged": True, "independently_reverified": True,
            }
        remaining = _remaining_ms(deadline)
        evidence = _legacy.validate_translation(
            projections["before"].canonical_bytes, projections["after"].canonical_bytes,
            function=function, timeout_ms=remaining)
        result["legacy_evidence"] = deepcopy(evidence)
        _require_hosted_admission()
        if not _legacy_bound(evidence, projections, function, identity):
            raise _Unknown("legacy_evidence_not_bound_to_projection")
        _remaining_ms(deadline)
        if evidence["status"] == "unknown":
            result.update(reason="legacy_checker_unknown",
                          legacy_reason=evidence.get("reason"))
        elif evidence["status"] == "proved":
            result.update(status="proved", reason="v8_leaf_projection_difference_unsatisfiable")
            result["claims"]["all_input_behavior_equivalence_proved"] = True
            result["claims"]["first_trap_code_preserved"] = True
        else:
            example = evidence.get("counterexample")
            signature = result["subject"]["signature"]
            if (type(example) is not dict or type(example.get("arguments")) is not list
                    or not _same_plain_json(example.get("parameter_types"), signature["parameters"])
                    or len(example["arguments"]) != len(signature["parameters"])):
                raise _Unknown("legacy_counterexample_shape_mismatch")
            observed = {}
            for label in _LABELS:
                _remaining_ms(deadline)
                observed[label] = _legacy._execute_observation(
                    originals[label], function, example["arguments"])
                if not _same_plain_json(observed[label], example.get(label)):
                    raise _Unknown("original_counterexample_differs_from_projection")
            if _same_plain_json(observed["before"], observed["after"]):
                raise _Unknown("original_counterexample_does_not_distinguish")
            result.update(status="disproved", reason="original_v8_counterexample_replayed",
                          counterexample={"arguments": deepcopy(example["arguments"]),
                                          "parameter_types": deepcopy(signature["parameters"]),
                                          **observed})
            result["claims"]["original_counterexample_replayed"] = True
    except _Unknown as error:
        _unestablished(result, str(error))
    except HIAProgramRejected as error:
        _unestablished(result, "projection_or_original_replay_rejected")
        result["validation_error"] = {"code": error.code, "message": str(error)}
    return _finish(result, started, deadline, identity)


def _same_legacy_receipt(receipt, fresh, requested_timeout_ms):
    if type(receipt) is not dict or set(receipt) != set(fresh):
        return False
    if not same_scalar_proof_scope(receipt, fresh):
        return False
    # Remaining solver milliseconds vary with newly repeated admission work.
    # Every other old result field and its scope is still compared exactly.
    if not _same_plain_json({k: v for k, v in receipt.items() if k != "solver"},
                            {k: v for k, v in fresh.items() if k != "solver"}):
        return False
    left, right = receipt.get("solver"), fresh.get("solver")
    if type(left) is not dict or type(right) is not dict or set(left) != set(right):
        return False
    if (type(left.get("timeout_ms")) is not int
            or not 1 <= left["timeout_ms"] <= requested_timeout_ms):
        return False
    return _same_plain_json(
        {k: v for k, v in left.items() if k != "timeout_ms"},
        {k: v for k, v in right.items() if k != "timeout_ms"})


def verify_v8_leaf_translation_receipt(before, after, receipt, *, function=None, timeout_ms=2000):
    """Recompute one new proof over exact original bytes; return only fresh evidence."""
    if (type(receipt) is not dict or receipt.get("schema") != SCHEMA
            or receipt.get("status") != "proved"):
        raise HIAProgramRejected("unsupported v8 leaf proof receipt",
                                 "E_HIA_V8_LEAF_RECEIPT")
    requested = receipt.get("function") if function is None else function
    fresh = validate_v8_leaf_translation(before, after, function=requested,
                                         timeout_ms=timeout_ms)
    if fresh["status"] != "proved":
        raise HIAProgramRejected("v8 leaf proof could not be recomputed: " + str(fresh["reason"]),
                                 "E_HIA_V8_LEAF_UNPROVED")
    if set(receipt) != set(fresh):
        raise HIAProgramRejected("v8 leaf receipt fields differ from the recomputed contract",
                                 "E_HIA_V8_LEAF_RECEIPT")
    stable = {key: value for key, value in fresh.items()
              if key not in {"wall_ns", "legacy_evidence"}}
    received = {key: value for key, value in receipt.items()
                if key not in {"wall_ns", "legacy_evidence"}}
    if (not _same_plain_json(received, stable)
            or not _same_legacy_receipt(receipt.get("legacy_evidence"), fresh["legacy_evidence"],
                                        timeout_ms)):
        raise HIAProgramRejected("v8 leaf subject, projection or proof scope is stale or altered",
                                 "E_HIA_V8_LEAF_RECEIPT")
    return fresh
