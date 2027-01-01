"""Strict receipt scope for the opt-in Agent selfhost scalar shared profile.

This consumes the independent checker's exact observations. It neither emits
code nor substitutes a retained receipt for a fresh requested validation.
"""
from __future__ import annotations

import importlib

from .hia_agent_store import digest, reject
from .hia_compiler_producer import SELFHOST_SCALAR_SHARED_DELIVERY

METHOD = "independent_selfhost_scalar_shared_validation"
SERVICE_PROFILE = "hia.agent.selfhost-pure-u8-scalar-shared.x86_64.v1"
DOMAIN = (SERVICE_PROFILE + ": exact retained primitive v8 Core/object/final ELF; one pure "
          "u8 argument/result and one straight-line Core block, zero imports/relocations. "
          "All-input complete-RAX refinement, modeled stack bounds and SysV preservation "
          "under the declared caller, loader, Python-model and solver assumptions.")
CHECKER = "hepta.hia_safe_core.validate_safe_core_artifact"
PROPERTY = ("For the exact retained selfhost scalar object and final ELF, the independent "
            "Core/x86/ELF models establish complete-RAX results for arbitrary input high bits, "
            "modeled memory bounds, SysV saved state and termination within the declared pure "
            "u8 body/wrapper profile. No imported-call, execution or adoption authority is granted.")


def require(condition, message):
    if not condition:
        reject("E_HIA_PROOF_SCOPE", message, "verification")


def assumptions():
    from .hia_safe_core import ASSUMPTIONS
    return [ASSUMPTIONS[0],
        "The conforming loader maps the checked closed zero-import ELF with the inspected permissions; no external call semantics are assumed.",
        ASSUMPTIONS[3], ASSUMPTIONS[5]]


def claims():
    from .hia_safe_core import CLAIMS
    return {**CLAIMS, "zero_imports_and_relocations": True,
            "one_internal_call_with_exact_body_wrapper_partition": True,
            "stack_accesses_checked_in_independent_model": True,
            "full_rax_result_normalized_for_arbitrary_argument_high_bits": True}


def consume(status, subject, evidence):
    from .hia_safe_core import (SELFHOST_SCALAR_ARTIFACT_PROFILE, ARTIFACT_PROPERTY,
        ARTIFACT_OBLIGATIONS, SCHEMA, LIMITS, UNPROVED_OBLIGATIONS,
        _checker_source_identity, _solver_identity)
    from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
    require(evidence.get("method") == METHOD and evidence.get("outcome") == status
            and evidence.get("profile") == SELFHOST_SCALAR_ARTIFACT_PROFILE
            and evidence.get("service_profile") == SERVICE_PROFILE
            and evidence.get("delivery_profile") == SELFHOST_SCALAR_SHARED_DELIVERY,
            "selfhost scalar checker conclusion or explicit profile differs")
    binding = evidence.get("artifact_binding")
    require(type(binding) is dict and binding.get("candidate_core_sha256") == subject["candidate_core_sha256"]
            and binding.get("native_artifact") == subject["native_artifact"]
            and binding.get("build_receipt") == subject["build_receipt"]
            and binding.get("final_image_sha256") == subject["native_artifact"]["sha256"]
            and type(binding.get("object_artifact")) is dict
            and binding["object_artifact"].get("sha256") == binding.get("object_sha256")
            and binding.get("delivery_profile") == SELFHOST_SCALAR_SHARED_DELIVERY
            and binding.get("artifact_layout") == SELFHOST_SCALAR_LAYOUT,
            "selfhost scalar proof belongs to different retained build inputs")
    validation = evidence.get("validation")
    if validation is not None:
        require(type(validation) is dict and binding.get("output_kind") == "shared"
                and binding.get("foreign_buffer_exports") == []
                and type(binding.get("entry_symbols")) is list and len(binding["entry_symbols"]) == 1,
                "selfhost scalar proof exceeds its shared single-entry scope")
    entry = None if validation is None else binding["entry_symbols"][0]
    raw_subject = None if validation is None else {"core_sha256": subject["candidate_core_sha256"], "input_sha256": binding.get("input_sha256"),
        "object_sha256": binding["object_sha256"], "final_image_sha256": binding["final_image_sha256"],
        "entry_symbol": entry, "foreign_buffer_exports": [], "artifact_layout": SELFHOST_SCALAR_LAYOUT}
    return _consume_raw_validation(status, raw_subject, evidence)


def consume_execution_validation(validation, raw_subject, *, deadline_met):
    """Check the fresh child result's complete scope, without granting load authority.

    The execution owner must call the semantic checker on the supplied bytes in
    that same child before this consumer. Retained data never skips that call.
    """
    from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
    require(type(validation) is dict and type(raw_subject) is dict
            and set(raw_subject) == {"core_sha256", "input_sha256", "object_sha256",
                "final_image_sha256", "entry_symbol", "foreign_buffer_exports", "artifact_layout"}
            and raw_subject["foreign_buffer_exports"] == []
            and raw_subject["artifact_layout"] == SELFHOST_SCALAR_LAYOUT,
            "execution validation requires the closed selfhost scalar subject")
    return _consume_raw_validation("proved", raw_subject, {
        "source_identity": validation.get("source_identity"),
        "checker_sha256": digest(validation.get("source_identity")),
        "solver": validation.get("solver"), "validation": validation, "deadline_met": deadline_met})


def _consume_raw_validation(status, raw_subject, evidence):
    from .hia_safe_core import (SELFHOST_SCALAR_ARTIFACT_PROFILE, ARTIFACT_PROPERTY,
        ARTIFACT_OBLIGATIONS, SCHEMA, LIMITS, UNPROVED_OBLIGATIONS,
        _checker_source_identity, _solver_identity)
    from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
    identity = _checker_source_identity()
    require(evidence.get("source_identity") == identity and evidence.get("checker_sha256") == digest(identity),
            "independent scalar checker source closure differs")
    validation = evidence.get("validation")
    if validation is None:
        require(status in {"unknown", "unsupported"} and type(evidence.get("reason")) is str
                and evidence.get("solver") is None,
                "absent validation cannot establish a selfhost scalar proof")
        return METHOD
    entry = raw_subject["entry_symbol"]
    try:
        actual_solver = _solver_identity(importlib.import_module("z3"))
    except Exception:
        require(False, "the retained scalar solver identity cannot be re-established")
    solver = evidence.get("solver")
    require(solver == actual_solver and validation.get("solver") == solver,
            "selfhost scalar solver binding or native library differs")
    checker = {"name": CHECKER, "source_identity": identity, "solver": solver, "producer_reemission_used": False}
    require(validation.get("schema") == SCHEMA and validation.get("profile") == SELFHOST_SCALAR_ARTIFACT_PROFILE
            and validation.get("artifact_input_profile") == SELFHOST_SCALAR_ARTIFACT_PROFILE
            and validation.get("validation_mode") == "independent_supplied_bytes"
            and validation.get("subject") == raw_subject and validation.get("property") == ARTIFACT_PROPERTY
            and validation.get("core_schema") == "hepta.hia.program.v8"
            and validation.get("core_sha256") == raw_subject["core_sha256"]
            and validation.get("input_sha256") == raw_subject["input_sha256"]
            and validation.get("function") == entry and validation.get("foreign_buffer_exports") == []
            and validation.get("backend_implementation_sha256") is None
            and validation.get("source_identity") == identity and validation.get("checker") == checker
            and validation.get("assumptions") == assumptions() and validation.get("limits") == LIMITS
            and validation.get("unproved_obligations") == UNPROVED_OBLIGATIONS,
            "raw selfhost scalar checker scope or exact input identity differs")
    image = validation.get("image_binding")
    require(type(image) is dict and image.get("object_sha256") == raw_subject["object_sha256"]
            and image.get("final_image_sha256") == raw_subject["final_image_sha256"]
            and image.get("entry_symbol") == entry and image.get("layout") == SELFHOST_SCALAR_LAYOUT
            and image.get("dynamic_imports") == [] and image.get("relocations") == [],
            "raw selfhost body/wrapper object/final binding differs")
    rows = validation.get("obligations")
    require(type(rows) is list and 0 <= len(rows) <= len(ARTIFACT_OBLIGATIONS)
            and all(type(row) is dict for row in rows)
            and tuple((row.get("name"), row.get("expected")) for row in rows) == ARTIFACT_OBLIGATIONS[:len(rows)],
            "selfhost scalar proof obligation inventory differs")
    require(all(type(row.get("query_sha256")) is str and len(row["query_sha256"]) == 64
                and row.get("query_file") == f"{index:02d}-{row['name']}.smt2"
                for index, row in enumerate(rows)), "selfhost scalar proof lacks original query identities")
    if status == "proved":
        require(evidence.get("deadline_met") is True and "counterexample" not in evidence
                and validation.get("ok") is True and validation.get("complete") is True
                and validation.get("status") == "smt_validated" and validation.get("claims") == claims()
                and len(rows) == len(ARTIFACT_OBLIGATIONS)
                and all(row.get("result") == row["expected"] for row in rows),
                "late, incomplete or failing selfhost obligations cannot establish refinement")
    elif status == "refuted":
        counterexample = evidence.get("counterexample")
        require(evidence.get("deadline_met") is True and validation.get("ok") is False
                and validation.get("complete") is False and validation.get("status") == "refuted"
                and validation.get("claims") == {} and len(rows) >= 2
                and all(row.get("result") == row["expected"] for row in rows[:-1])
                and rows[-1].get("result") == "sat" and rows[-1]["expected"] == "unsat"
                and type(counterexample) is dict and counterexample.get("obligation") == rows[-1]["name"]
                and type(counterexample.get("abi_words")) is list and type(counterexample.get("initial_rsp")) is int,
                "selfhost scalar refutation lacks its original violation")
    else:
        require(status == "unknown" and type(evidence.get("reason")) is str
                and (evidence.get("deadline_met") is False or validation.get("complete") is False
                     and validation.get("ok") is False and validation.get("status") == "unknown"),
                "selfhost scalar validation failure cannot become a completed proof")
    return METHOD
