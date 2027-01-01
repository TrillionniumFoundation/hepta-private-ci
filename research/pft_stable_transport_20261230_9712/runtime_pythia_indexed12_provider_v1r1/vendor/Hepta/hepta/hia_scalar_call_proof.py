"""Independent Agent receipt consumer for the explicit scalar-call profile.

This consumer does not load code or widen the old single-function profile.
The service separately rebinds the original Core, complete object/final bytes,
actual exported entry, call metadata and retained queries before consumption.
"""
from __future__ import annotations

import importlib

from .hia_agent_store import digest, reject

METHOD = "independent_scalar_call_supplied_elf_validation"
SERVICE_PROFILE = "hia.agent.safe-core.scalar-calls-supplied-elf.x86_64.v1"
CHECKER = "hepta.hia_safe_core.validate_safe_core_artifact"
DOMAIN = (
    SERVICE_PROFILE + ": exact retained primitive v8/v9 Core/object/final shared ELF; "
    "one explicit exported invocation, two to four reachable straight-line unsigned scalar "
    "functions and an acyclic call graph; no resources or foreign entries. All-input "
    "return/abort refinement, modeled memory bounds, saved SysV state and model termination "
    "under explicit caller/loader/solver assumptions."
)
PROPERTY = (
    "For every input to the exact retained final ELF, the independent Core/x86/ELF models "
    "establish refinement of the complete exported scalar-call invocation, exact nested "
    "return sites, modeled memory bounds and SysV preservation within the finite "
    "straight-line unsigned call DAG profile. No reusable external callee contract, "
    "resource, loop, recursive-call or whole-compiler theorem is established."
)


def _require(condition, message):
    if not condition:
        reject("E_HIA_PROOF_SCOPE", message, "verification")


def consume(status, subject, evidence):
    from .hia_safe_core import (
        ARTIFACT_PROPERTY, ARTIFACT_OBLIGATIONS, ASSUMPTIONS, CLAIMS, SCHEMA,
        SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_LAYOUT, SCALAR_CALL_LIMITS,
        UNPROVED_OBLIGATIONS, _checker_source_identity, _solver_identity,
    )
    _require(evidence.get("method") == METHOD and evidence.get("outcome") == status
             and evidence.get("profile") == SCALAR_CALL_ARTIFACT_PROFILE
             and evidence.get("service_profile") == SERVICE_PROFILE,
             "scalar-call checker conclusion or explicit profile differs")
    binding = evidence.get("artifact_binding")
    _require(type(binding) is dict and set(binding) == {
        "candidate_core_sha256", "input_sha256", "native_artifact", "build_receipt",
        "object_artifact", "object_sha256", "final_image_sha256", "output_kind",
        "entry_symbols", "foreign_buffer_exports", "function_symbols", "artifact_layout"}
        and binding.get("candidate_core_sha256") == subject["candidate_core_sha256"]
        and binding.get("native_artifact") == subject["native_artifact"]
        and binding.get("build_receipt") == subject["build_receipt"]
        and binding.get("final_image_sha256") == subject["native_artifact"]["sha256"]
        and type(binding.get("object_artifact")) is dict
        and binding["object_artifact"].get("sha256") == binding.get("object_sha256")
        and binding.get("artifact_layout") == SCALAR_CALL_LAYOUT,
        "scalar-call evidence belongs to different retained native inputs")
    identity = _checker_source_identity()
    _require(evidence.get("source_identity") == identity
             and evidence.get("checker_sha256") == digest(identity),
             "scalar-call checker source identity differs")
    validation = evidence.get("validation")
    if validation is None:
        _require(status in {"unknown", "unsupported"} and type(evidence.get("reason")) is str
                 and evidence.get("solver") is None,
                 "absent scalar-call validation cannot prove or refute refinement")
        return METHOD
    entries, functions = binding.get("entry_symbols"), binding.get("function_symbols")
    _require(type(validation) is dict and binding.get("output_kind") == "shared"
             and binding.get("foreign_buffer_exports") == []
             and type(entries) is list and len(entries) == 1 and type(entries[0]) is str
             and type(functions) is list and 2 <= len(functions) <= 4
             and all(type(name) is str for name in functions)
             and len(set(functions)) == len(functions) and entries[0] in functions,
             "scalar-call evidence exceeds its exported-entry or function scope")
    entry = entries[0]
    raw_subject = {
        "core_sha256": subject["candidate_core_sha256"], "input_sha256": binding["input_sha256"],
        "object_sha256": binding["object_sha256"], "final_image_sha256": binding["final_image_sha256"],
        "entry_symbol": entry, "foreign_buffer_exports": [], "artifact_layout": SCALAR_CALL_LAYOUT,
    }
    solver = evidence.get("solver")
    try:
        actual_solver = _solver_identity(importlib.import_module("z3"))
    except Exception:
        _require(False, "the scalar-call solver identity cannot be re-established")
    _require(solver == actual_solver and validation.get("solver") == solver,
             "scalar-call solver binding or native library differs")
    checker = {"name": CHECKER, "source_identity": identity, "solver": solver,
               "producer_reemission_used": False}
    _require(validation.get("schema") == SCHEMA
             and validation.get("profile") == SCALAR_CALL_ARTIFACT_PROFILE
             and validation.get("artifact_input_profile") == SCALAR_CALL_ARTIFACT_PROFILE
             and validation.get("validation_mode") == "independent_supplied_bytes"
             and validation.get("subject") == raw_subject
             and validation.get("property") == ARTIFACT_PROPERTY
             and validation.get("core_sha256") == raw_subject["core_sha256"]
             and validation.get("input_sha256") == raw_subject["input_sha256"]
             and validation.get("core_schema") in {"hepta.hia.program.v8", "hepta.hia.program.v9"}
             and validation.get("function") == entry and validation.get("foreign_buffer_exports") == []
             and validation.get("backend_implementation_sha256") is None
             and validation.get("source_identity") == identity and validation.get("checker") == checker
             and validation.get("assumptions") == ASSUMPTIONS
             and validation.get("limits") == SCALAR_CALL_LIMITS
             and validation.get("unproved_obligations") == UNPROVED_OBLIGATIONS,
             "raw scalar-call scope or exact input identity differs")
    calls, image = validation.get("scalar_call_profile"), validation.get("image_binding")
    _require(type(calls) is dict and calls.get("entry") == entry and calls.get("functions") == functions
             and type(image) is dict and image.get("object_sha256") == raw_subject["object_sha256"]
             and image.get("final_image_sha256") == raw_subject["final_image_sha256"]
             and image.get("entry_symbol") == entry,
             "scalar-call metadata or complete object/final binding differs")
    rows = validation.get("obligations")
    _require(type(rows) is list and 0 <= len(rows) <= len(ARTIFACT_OBLIGATIONS)
             and all(type(row) is dict for row in rows)
             and tuple((row.get("name"), row.get("expected")) for row in rows) == ARTIFACT_OBLIGATIONS[:len(rows)],
             "scalar-call obligation order, names or expected outcomes differ")
    _require(all(type(row.get("query_sha256")) is str and len(row["query_sha256"]) == 64
                 and row.get("query_file") == f"{index:02d}-{row['name']}.smt2"
                 for index, row in enumerate(rows)), "scalar-call queries lack retained identities")
    complete_claims = {**CLAIMS, "straight_line_unsigned_call_dag_refinement_checked": True,
        "repeated_shared_callee_calls_checked": True, "exact_nested_call_return_sites_checked": True,
        "recursive_calls_proved": False, "branching_function_calls_proved": False,
        "looping_function_calls_proved": False}
    if status == "proved":
        _require(evidence.get("deadline_met") is True and "counterexample" not in evidence
                 and validation.get("ok") is True and validation.get("complete") is True
                 and validation.get("status") == "smt_validated" and validation.get("claims") == complete_claims
                 and len(rows) == len(ARTIFACT_OBLIGATIONS)
                 and all(row.get("result") == row["expected"] for row in rows),
                 "incomplete, late or failing scalar-call obligations cannot establish refinement")
    elif status == "refuted":
        counterexample = evidence.get("counterexample")
        _require(evidence.get("deadline_met") is True and validation.get("ok") is False
                 and validation.get("complete") is False and validation.get("status") == "refuted"
                 and validation.get("claims") == {} and len(rows) >= 2
                 and all(row.get("result") == row["expected"] for row in rows[:-1])
                 and rows[-1].get("result") == "sat" and rows[-1]["expected"] == "unsat"
                 and type(counterexample) is dict and counterexample.get("obligation") == rows[-1]["name"]
                 and type(counterexample.get("abi_words")) is list
                 and type(counterexample.get("initial_rsp")) is int,
                 "scalar-call refutation lacks the actual violation counterexample")
    else:
        _require(status == "unknown" and type(evidence.get("reason")) is str
                 and (evidence.get("deadline_met") is False
                      or validation.get("complete") is False and validation.get("ok") is False
                         and validation.get("status") == "unknown"),
                 "scalar-call failure cannot be upgraded to a completed proof")
    return METHOD
