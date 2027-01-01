"""Subject-bound conclusions for the Agent verifier.

A status is meaningful only with its complete scope. This module describes the
existing checkers and checks retained bindings; it does not add a proof of those
checkers, the backend, or arbitrary native execution.
"""
from __future__ import annotations

from copy import deepcopy
import platform

from .hia_agent_store import digest, reject
from .hia_selfhost_shared_proof import (METHOD as SELFHOST_SHARED_METHOD,
    SERVICE_PROFILE as SELFHOST_SHARED_SERVICE_PROFILE, DOMAIN as SELFHOST_SHARED_DOMAIN,
    CHECKER as SELFHOST_SHARED_CHECKER, PROPERTY as SELFHOST_SHARED_PROPERTY)
from .hia_selfhost_leaf_proof import (METHOD as SELFHOST_LEAF_METHOD,
    SERVICE_PROFILE as SELFHOST_LEAF_SERVICE_PROFILE, DOMAIN as SELFHOST_LEAF_DOMAIN,
    CHECKER as SELFHOST_LEAF_CHECKER, PROPERTY as SELFHOST_LEAF_PROPERTY)
from .hia_arm64_object_proof import (METHOD as ARM64_OBJECT_METHOD,
    SERVICE_PROFILE as ARM64_OBJECT_SERVICE_PROFILE, DOMAIN as ARM64_OBJECT_DOMAIN,
    CHECKER as ARM64_OBJECT_CHECKER, PROPERTY as ARM64_OBJECT_PROPERTY)
from .hia_scalar_call_proof import (METHOD as SCALAR_CALL_METHOD,
    SERVICE_PROFILE as SCALAR_CALL_SERVICE_PROFILE, DOMAIN as SCALAR_CALL_DOMAIN,
    CHECKER as SCALAR_CALL_CHECKER, PROPERTY as SCALAR_CALL_PROPERTY)


from .hia_scalar_call_equivalence import (METHOD as SCALAR_CORE_METHOD,
    PROFILE as SCALAR_CORE_PROFILE, CHECKER as SCALAR_CORE_CHECKER,
    DOMAIN as SCALAR_CORE_DOMAIN, PROPERTY as SCALAR_CORE_PROPERTY)

PROOF_SCHEMA = "hepta.hia.agent.proof-result.v1"
PROVED_MEANING = (
    "The identified checker established this property for this exact subject "
    "within this profile and under these assumptions. Unproved obligations "
    "remain open; this status is neither global safety nor execution authority."
)
PROOF_FIELDS = (
    "subject", "property", "profile", "assumptions", "checker",
    "unproved_obligations",
)
SAFE_CORE_METHOD = "independent_safe_core_machine_validation"
SAFE_CORE_SERVICE_PROFILE = "hia.agent.safe-core.scalar-supplied-elf.x86_64.v1"
SAFE_CORE_DOMAIN = (
    SAFE_CORE_SERVICE_PROFILE + ": exact retained Core/object/final ELF; one unsigned scalar "
    "acyclic function, no borrowed or foreign entries. All-input return/abort refinement, "
    "modeled memory bounds, SysV saved state and termination under explicit caller/loader assumptions."
)

_CHECKERS = {
    "core_admission": "hepta.hia_program.verify_program",
    "canonical_core_identity": "hepta.hia_agent_service.HIAAgentService._behavior_equivalence",
    "finite_domain": "hepta.hia_agent_service.HIAAgentService._behavior_equivalence",
    "compositional_scalar_effect": "hepta.hia_optimization.verify_optimization",
    "context_budget_exhausted": "hepta.hia_agent_service.HIAAgentService._behavior_equivalence",
    "checked_explicit_machine_choices": "hepta.hia_machine_plan.preservation_checks",
    "canonical_lowering_unsupported": "hepta.hia_agent_service.HIAAgentService._hia_verify",
    "complete_native_rederivation": "hepta.hia_agent_service.HIAAgentService._compile",
    SAFE_CORE_METHOD: "hepta.hia_safe_core.validate_safe_core_artifact",
    SELFHOST_SHARED_METHOD: SELFHOST_SHARED_CHECKER,
    SELFHOST_LEAF_METHOD: SELFHOST_LEAF_CHECKER,
    ARM64_OBJECT_METHOD: ARM64_OBJECT_CHECKER,
    SCALAR_CALL_METHOD: SCALAR_CALL_CHECKER,
    SCALAR_CORE_METHOD: SCALAR_CORE_CHECKER,
}
_PROPERTIES = {
    "core_admission": "The installed whole-program verifier accepts these exact canonical Core bytes; this is an admission predicate, not a language soundness theorem.",
    "canonical_core_identity": "The admitted base and candidate have identical canonical Core bytes and are reflexively equivalent under the same Core semantics, including traps and modeled resources.",
    "finite_domain": "For every input in the declared pure acyclic scalar domain, base and candidate agree on return status, values, first trap and modeled Core resources.",
    "compositional_scalar_effect": "Within the qualified structural Core profile, base and candidate preserve scalar values, ordered effects, first traps and modeled resource traces; VM instruction ticks are excluded.",
    "context_budget_exhausted": "The base-to-candidate Core behavioral equivalence obligation requested before the frozen verification deadline.",
    "checked_explicit_machine_choices": "The exact Agent plan preserves the checked canonical CFG, scalar value lifetimes and path effects, conditional on correctness of the canonical lowering and encoder.",
    "canonical_lowering_unsupported": "The exact candidate's canonical lowering refines its Core semantics to the target machine; this profile has no checker establishing this property.",
    "complete_native_rederivation": "The retained native bytes and object identity equal complete reemission and linkage by the same installed implementation with the checked symbol and ABI inventory.",
    SAFE_CORE_METHOD: "For every input to the exact retained final ELF in the single-function unsigned scalar acyclic Safe Core profile, the independent Core/x86/ELF models establish return/abort refinement, modeled memory bounds, SysV saved-register/stack preservation and model termination, under the stated caller, loader and solver assumptions; no borrowed/foreign entry is admitted.",
    SELFHOST_SHARED_METHOD: SELFHOST_SHARED_PROPERTY,
    SELFHOST_LEAF_METHOD: SELFHOST_LEAF_PROPERTY,
    ARM64_OBJECT_METHOD: ARM64_OBJECT_PROPERTY,
    SCALAR_CALL_METHOD: SCALAR_CALL_PROPERTY,
    SCALAR_CORE_METHOD: SCALAR_CORE_PROPERTY,
}


def _item(identity, statement):
    return {"id": identity, "statement": statement}


def _require(condition, message):
    if not condition:
        reject("E_HIA_PROOF_SCOPE", message, "verification")


def _safe_core_method(status, subject, evidence):
    """Consume the independent checker's exact identity and ordered obligations."""
    from .hia_safe_core import (ARTIFACT_PROFILE, ARTIFACT_PROPERTY, ARTIFACT_OBLIGATIONS,
        SCHEMA, CLAIMS, ASSUMPTIONS, LIMITS, UNPROVED_OBLIGATIONS, _checker_source_identity,
        _solver_identity)
    _require(evidence.get("method") == SAFE_CORE_METHOD and evidence.get("outcome") == status
             and evidence.get("profile") == ARTIFACT_PROFILE
             and evidence.get("service_profile") == SAFE_CORE_SERVICE_PROFILE,
             "independent machine checker conclusion or profile differs")
    binding = evidence.get("artifact_binding")
    _require(type(binding) is dict and binding.get("candidate_core_sha256") == subject["candidate_core_sha256"]
             and binding.get("native_artifact") == subject["native_artifact"]
             and binding.get("build_receipt") == subject["build_receipt"]
             and binding.get("final_image_sha256") == subject["native_artifact"]["sha256"]
             and type(binding.get("object_artifact")) is dict
             and binding["object_artifact"].get("sha256") == binding.get("object_sha256"),
             "independent machine evidence belongs to different retained build inputs")
    identity = _checker_source_identity()
    _require(evidence.get("source_identity") == identity and evidence.get("checker_sha256") == digest(identity),
             "independent consumer source closure differs")
    validation = evidence.get("validation")
    if validation is None:
        _require(status in {"unknown", "unsupported"} and type(evidence.get("reason")) is str
                 and evidence.get("solver") is None,
                 "no independent checker result can establish a machine proof or refutation")
        return SAFE_CORE_METHOD
    _require(type(validation) is dict and binding.get("output_kind") == "shared"
             and binding.get("foreign_buffer_exports") == []
             and type(binding.get("entry_symbols")) is list and len(binding["entry_symbols"]) == 1,
             "machine validation exceeds the Agent shared scalar profile")
    entry = binding["entry_symbols"][0]
    raw_subject = {"core_sha256": subject["candidate_core_sha256"], "input_sha256": binding.get("input_sha256"),
        "object_sha256": binding["object_sha256"], "final_image_sha256": binding["final_image_sha256"],
        "entry_symbol": entry, "foreign_buffer_exports": []}
    solver = evidence.get("solver")
    try:
        import importlib
        actual_solver = _solver_identity(importlib.import_module("z3"))
    except Exception:
        _require(False, "the retained machine solver identity cannot be re-established")
    _require(solver == actual_solver and validation.get("solver") == solver,
             "independent machine solver binding or native library differs")
    checker = {"name": _CHECKERS[SAFE_CORE_METHOD], "source_identity": identity,
               "solver": solver, "producer_reemission_used": False}
    _require(validation.get("schema") == SCHEMA and validation.get("profile") == ARTIFACT_PROFILE
             and validation.get("artifact_input_profile") == ARTIFACT_PROFILE
             and validation.get("validation_mode") == "independent_supplied_bytes"
             and validation.get("subject") == raw_subject
             and validation.get("property") == ARTIFACT_PROPERTY
             and validation.get("core_sha256") == raw_subject["core_sha256"]
             and validation.get("input_sha256") == raw_subject["input_sha256"]
             and validation.get("function") == entry and validation.get("foreign_buffer_exports") == []
             and validation.get("backend_implementation_sha256") is None
             and validation.get("source_identity") == identity and validation.get("checker") == checker
             and validation.get("assumptions") == ASSUMPTIONS and validation.get("limits") == LIMITS
             and validation.get("unproved_obligations") == UNPROVED_OBLIGATIONS,
             "raw machine checker scope or exact input identity differs")
    image = validation.get("image_binding")
    _require(type(image) is dict and image.get("object_sha256") == raw_subject["object_sha256"]
             and image.get("final_image_sha256") == raw_subject["final_image_sha256"]
             and image.get("entry_symbol") == entry,
             "raw object/final ELF binding differs")
    rows = validation.get("obligations")
    _require(type(rows) is list and 0 <= len(rows) <= len(ARTIFACT_OBLIGATIONS)
             and all(type(row) is dict for row in rows)
             and tuple((row.get("name"), row.get("expected")) for row in rows) == ARTIFACT_OBLIGATIONS[:len(rows)],
             "machine proof obligation order, names or expected outcomes differ")
    _require(all(type(row.get("query_sha256")) is str and len(row["query_sha256"]) == 64
                 and row.get("query_file") == f"{index:02d}-{row['name']}.smt2"
                 for index, row in enumerate(rows)), "machine proof lacks exact retained query identities")
    if status == "proved":
        _require(evidence.get("deadline_met") is True and "counterexample" not in evidence
                 and validation.get("ok") is True and validation.get("complete") is True
                 and validation.get("status") == "smt_validated" and validation.get("claims") == CLAIMS
                 and len(rows) == len(ARTIFACT_OBLIGATIONS)
                 and all(row.get("result") == row["expected"] for row in rows),
                 "incomplete, late or failing machine obligations cannot establish refinement")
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
                 "machine refutation lacks an actual violation counterexample")
    else:
        _require(status == "unknown" and type(evidence.get("reason")) is str
                 and (evidence.get("deadline_met") is False
                      or validation.get("complete") is False and validation.get("ok") is False
                         and validation.get("status") == "unknown"),
                 "machine checker failure cannot be upgraded to a completed result")
    return SAFE_CORE_METHOD


def proof_subject(record, target_profile):
    """Bind a selected Core/plan/native subject to exact programs and context."""
    return {
        **deepcopy(record["subject"]),
        "context": deepcopy(record["context"]),
        "target_profile": deepcopy(target_profile),
        "candidate": deepcopy(record["candidate"]),
        "candidate_core_sha256": record["candidate_core_sha256"],
        "base_program": deepcopy(record["base_program"]),
        "base_core_sha256": record["base_core_sha256"],
    }


def _method(claim, status, subject, evidence, *, arm64_budget=None):
    """Reject a conclusion that contradicts the retained checker's own result."""
    _require(type(evidence) is dict, "verification evidence must be a retained object")
    core = subject["candidate_core_sha256"]
    base = subject["base_core_sha256"]
    if claim == "core_admission":
        _require(status == "proved" and evidence.get("checker") == _CHECKERS["core_admission"]
                 and evidence.get("core_sha256") == core, "Core admission evidence differs")
        return "core_admission"
    if claim == "behavior_equivalence":
        _require(base is not None and subject["base_program"] is not None,
                 "equivalence lacks an exact base program")
        method = evidence.get("method")
        if method == SCALAR_CORE_METHOD:
            from .hia_scalar_call_equivalence import consume
            return consume(status, subject, evidence)
        if method == "canonical_core_identity":
            _require(status == "proved" and base == core
                     and evidence.get("base_sha256") == base
                     and evidence.get("candidate_sha256") == core
                     and evidence.get("all_inputs") is True, "Core identity evidence differs")
            return method
        if method == "finite_domain":
            checked, required = evidence.get("checked"), evidence.get("required")
            _require(type(checked) is int and type(required) is int
                     and 0 <= checked <= required <= 4096 and required > 0,
                     "finite-domain accounting differs")
            if status == "proved":
                _require(evidence.get("complete") is True and checked == required
                         and evidence.get("all_inputs_in_declared_widths") is True
                         and evidence.get("base_sha256") == base
                         and evidence.get("candidate_sha256") == core
                         and type(evidence.get("transcript_sha256")) is str,
                         "incomplete finite-domain evidence cannot prove equivalence")
            elif status == "refuted":
                _require("counterexample" in evidence and evidence.get("before") != evidence.get("after"),
                         "finite-domain refutation lacks a differing observation")
            else:
                _require(status == "unknown" and evidence.get("complete") is False
                         and "counterexample" not in evidence, "finite-domain status differs")
            return method
        if method == "context_budget_exhausted":
            _require(status == "unknown", "exhausted verification budget cannot prove equivalence")
            return method
        if evidence.get("schema") == "hepta.hia.optimization-verification.v1":
            from .hia_optimization import RESOURCE_V89_PROFILE, SCALAR_CFG_PROFILE, optimization_profiles
            mapping = {"verified": "proved", "rejected": "refuted",
                       "unknown": "unknown", "timeout": "unknown"}
            _require(status == mapping.get(evidence.get("status"))
                     and evidence.get("base_sha256") == base
                     and evidence.get("candidate_sha256") == core,
                     "compositional checker conclusion or program binding differs")
            if status == "proved":
                profiles = {row["profile"]: row for row in optimization_profiles()}
                chosen = evidence.get("profile")
                selection = evidence.get("core_profile_selection")
                _require(type(chosen) is str and chosen in profiles
                         and type(selection) is dict
                         and all(type(selection.get(side)) is dict
                                 and selection[side].get("profile") == chosen
                                 and selection[side].get("core_schema") in profiles[chosen]["core_schemas"]
                                 for side in ("base", "candidate"))
                         and selection["base"]["core_schema"] == selection["candidate"]["core_schema"],
                         "compositional proof lacks matching qualified Core profile admissions")
                _require(type(evidence.get("checker_sha256")) is str
                         and type(evidence.get("solver")) is dict
                         and type(evidence.get("claims")) is dict
                         and evidence["claims"].get("core_scalar_effect_equivalence_checked") is True
                         and type(evidence.get("resource_delta")) is dict
                         and evidence["resource_delta"].get("resource_trace_equivalence_checked") is True
                         and type(evidence.get("obligations")) is list
                         and len(evidence["obligations"]) > 0
                         and all(type(item) is dict and item.get("result") == "unsat" for item in evidence["obligations"]),
                         "compositional proof lacks its identified solver or discharged obligations")
                if chosen == SCALAR_CFG_PROFILE:
                    for side in ("base", "candidate"):
                        admitted = selection[side]
                        order, graph = admitted.get("callee_order"), admitted.get("call_graph")
                        _require(type(admitted.get("resource_values")) is int
                                 and admitted["resource_values"] == 0
                                 and type(admitted.get("returned_loans")) is int
                                 and admitted["returned_loans"] == 0
                                 and type(order) is list and all(type(name) is str for name in order)
                                 and type(graph) is dict and set(order) == set(graph)
                                 and len(order) == len(graph),
                                 "modern scalar proof lacks its resource-free call admission")
                    _require(evidence["claims"].get("scalar_only_cfg_composition_checked") is True
                             and evidence["claims"].get("acyclic_scalar_call_composition_checked") is True
                             and evidence["claims"].get("returned_loan_optimization_proved") is False
                             and evidence["claims"].get("word_memory_optimization_proved") is False,
                             "modern scalar proof claims differ from its admitted scope")
                elif chosen == RESOURCE_V89_PROFILE:
                    from .hia_optimization_models import (
                        BARRIER_RULES, MODEL_SCHEMA, WORD_OPS, word_model_obligation_names,
                    )
                    model = evidence.get("resource_model")
                    _require(type(model) is dict and model.get("schema") == MODEL_SCHEMA
                             and model.get("core_schema") == selection["base"]["core_schema"]
                             and all(selection[side].get("resource_model") == model
                                     for side in ("base", "candidate"))
                             and type(model.get("barriers")) is dict
                             and all(name in BARRIER_RULES and BARRIER_RULES[name] == rule
                                     for name, rule in model["barriers"].items())
                             and type(model.get("returned_loan_contracts")) is list
                             and len(model["returned_loan_contracts"]) > 0
                             and model.get("resource_rewrites_supported") is False
                             and model.get("implementation_refinement_proved") is False
                             and model.get("word_operations") == sorted(set(model["barriers"]) & WORD_OPS),
                             "modern resource proof lacks its matching closed barrier relation")
                    queries = evidence.get("model_obligations")
                    _require(type(queries) is list
                             and all(type(row) is dict and row.get("result") == "unsat" for row in queries)
                             and [row.get("model") for row in queries] == word_model_obligation_names(model["word_operations"])
                             and evidence["claims"].get("closed_barrier_models_checked") is True
                             and evidence["claims"].get("returned_loan_contracts_preserved") is True
                             and evidence["claims"].get("resource_operation_rewrites_proved") is False
                             and evidence["claims"].get("backend_refinement_proved") is False
                             and evidence["claims"].get("native_execution_qualified") is False
                             and evidence["claims"].get("whole_language_soundness_proved") is False
                             and evidence["claims"].get("termination_proved") is False
                             and evidence["claims"].get("word_memory_model_relations_checked") is bool(queries),
                             "modern resource proof lacks its discharged word/loan obligations")
            return "compositional_scalar_effect"
        _require(False, "unrecognized behavioral equivalence evidence")
    if claim == "lowering_refinement":
        if subject["kind"] == "native_artifact":
            if evidence.get("method") == SCALAR_CALL_METHOD:
                from .hia_scalar_call_proof import consume
                return consume(status, subject, evidence)
            if evidence.get("method") == SELFHOST_LEAF_METHOD:
                from .hia_selfhost_leaf_proof import consume
                return consume(status, subject, evidence)
            if evidence.get("method") == ARM64_OBJECT_METHOD:
                from .hia_arm64_object_proof import consume
                return consume(status, subject, evidence, budget=arm64_budget)
            if evidence.get("method") == SELFHOST_SHARED_METHOD:
                from .hia_selfhost_shared_proof import consume
                return consume(status, subject, evidence)
            return _safe_core_method(status, subject, evidence)
        if subject["kind"] == "canonical_lowering":
            _require(status == "unsupported" and type(evidence.get("reason")) is str,
                     "canonical lowering cannot gain an unsupported refinement proof")
            return "canonical_lowering_unsupported"
        _require(subject["kind"] == "agent_machine_plan" and status == "proved"
                 and evidence.get("method") == "checked_explicit_machine_choices"
                 and evidence.get("core_sha256") == core
                 and type(evidence.get("plan")) is dict
                 and evidence["plan"].get("core_sha256") == core,
                 "conditional machine-plan evidence differs")
        return "checked_explicit_machine_choices"
    if claim == "encoding_check":
        _require(subject["kind"] == "native_artifact"
                 and evidence.get("method") == "complete_native_rederivation"
                 and evidence.get("actual_sha256") == subject["native_artifact"]["sha256"],
                 "encoding evidence belongs to a different native subject")
        _require(type(evidence.get("bytes_equal")) is bool and type(evidence.get("object_identity_equal")) is bool,
                 "encoding evidence lacks complete byte/object comparisons")
        equal = evidence["bytes_equal"] and evidence["object_identity_equal"]
        _require(status == ("proved" if equal else "refuted"),
                 "encoding conclusion differs from the actual byte/object comparison")
        return "complete_native_rederivation"
    _require(False, "unknown proof property")


def proof_result(*, claim, status, domain, subject, profile, installation, evidence, arm64_budget=None):
    """Produce a self-contained description, never upgrade checker conclusions."""
    method = _method(claim, status, subject, evidence, arm64_budget=arm64_budget)
    assumptions = [
        _item("identified_checker_execution", "The identified Python runtime, checker source and hashing implementation execute their specified checks faithfully."),
    ]
    obligations = [
        _item("checker_soundness", "No machine-checked soundness proof of the Python checker, its models or optional solver is supplied."),
        _item("whole_language_soundness", "No safety theorem for the complete HIA language or arbitrary programs is established."),
        _item("core_to_machine_refinement", "No independent semantic refinement from this Core to actual executed machine instructions is established by this check."),
        _item("abi_ffi_loading", "Native caller validity, ABI/FFI implementations, loader mapping, symbol interposition and external memory liveness are not proved."),
        _item("native_resources", "Native stack, heap, wall-time and process resource bounds, including exhaustion behavior, are not proved."),
        _item("termination_outside_profile", "Termination outside the checker's stated domain is not established."),
        _item("concurrency_and_side_channels", "Concurrency, signals, hardware faults, timing and side-channel properties are not established."),
    ]
    if claim == "behavior_equivalence":
        assumptions.append(_item("same_core_environment", "Both programs use the same declared Core semantics and external-effect/allocation environment; this does not prove a deployed environment implements that model."))
    if method == SCALAR_CORE_METHOD:
        _require(domain == SCALAR_CORE_DOMAIN, "scalar Core equivalence domain differs")
        assumptions.extend([
            _item("closed_nontrapping_call_profile", "Both exact primitive v8/v9 programs are in the selected unsigned, single-export, straight-line direct-call profile with no checked/trapping operations or resources. Shared symbolic arguments are bound by ABI position; neither path coverage nor inputs are assumed away."),
            _item("identified_smt_solver", "The identified pinned Z3 binding and native library correctly decide every retained complete bit-vector query."),
        ])
        obligations.extend([
            _item("baseline_specification_authority", "Equivalence to the exact retained baseline does not establish that its behavior implements a human requirement or an independently supplied specification."),
            _item("execution_cost_equivalence", "VM instruction counts, stack layout and native execution costs are not Core equivalence observables; optimization benefit requires separate complete-cost evidence."),
        ])
    if method == "finite_domain":
        assumptions.append(_item("complete_finite_domain", "The input domain is the complete declared-width domain of the checked pure scalar acyclic functions, limited to 12 input bits and 4096 enumerated cases; the reference interpreter defines the observations."))
    if method == "compositional_scalar_effect":
        from .hia_optimization import RESOURCE_CFG_PROFILE, RESOURCE_V89_PROFILE, SCALAR_CFG_PROFILE
        chosen = evidence.get("profile")
        if chosen == SCALAR_CFG_PROFILE:
            structural = ("The explicit primitive Core v8/v9 scalar profile requires scalar-only "
                          "typed functions and CFG values, null returned-loan contracts and only trap "
                          "effects. It preserves signatures, CFG edges and ordered calls, and checks "
                          "every body in an acyclic call graph from callees to callers. Returned loans "
                          "and word memory are outside this proof.")
            obligations.append(_item("scalar_cfg_termination", "Loop block correspondence and an acyclic call graph do not prove loop termination, VM budget-stop equivalence or native stack/resource bounds."))
        elif chosen == RESOURCE_CFG_PROFILE:
            structural = ("The qualified primitive Core v1-v7 profile requires identical signatures, "
                          "CFG edges and ordered resource/call operations; corresponding effects "
                          "share the same modeled state.")
        elif chosen == RESOURCE_V89_PROFILE:
            from .hia_optimization import optimization_profiles
            scope = next(row["scope"] for row in optimization_profiles() if row["profile"] == chosen)
            _require(domain == evidence.get("domain") == scope,
                     "modern resource equivalence domain differs from its exact profile")
            structural = ("The explicit primitive Core v8/v9 resource relation preserves exact signatures, "
                          "CFG edges, formal returned-loan origins and the closed ordered resource/call "
                          "skeleton. Corresponding owner roots, bytes, loan graphs and allocation outcomes "
                          "are coupled. Word operations additionally replay complete unsigned-u64 bounds, "
                          "byte-order and failed-store heap relations; resource operations are not rewritten.")
            obligations.extend([
                _item("resource_model_implementation", "The array/loan relation and finite model checks do not prove the whole Core verifier, heap implementation or native backend correct."),
                _item("resource_cfg_termination", "Correspondence of finite CFG/call prefixes does not prove termination, VM budget-stop equivalence or native stack bounds."),
            ])
        else:
            structural = "No qualified structural Core profile has been admitted; no structural equivalence conclusion is established."
        assumptions.extend([
            _item("structural_correspondence", structural),
            _item("identified_smt_solver", "When solving is performed, the identified pinned Z3 binding and native library correctly decide the retained bit-vector obligations."),
        ])
        obligations.append(_item("vm_tick_preservation", "VM instruction tick counts and native execution costs are not equivalence observables in this structural profile."))
    if method == "checked_explicit_machine_choices":
        assumptions.extend([
            _item("canonical_lowering_correctness", "The canonical Core lowering implements Core semantics."),
            _item("encoder_and_relocation_correctness", "The x86 encoder and relocation machinery implement their declared instructions."),
        ])
        obligations.append(_item("canonical_lowering_correctness", "The canonical lowering and encoder assumptions are not discharged by checking explicit machine choices."))
    if method == "complete_native_rederivation":
        assumptions.append(_item("same_implementation_rederivation", "The retained Core/plan is rechecked and emitted with the same identified lowering, encoder and linkage implementation; matching bytes can preserve a common implementation defect."))
        obligations.append(_item("independent_encoding_semantics", "Reemission equality is not an independent decoder/ISA semantics check or a verified backend."))
    if method in {SAFE_CORE_METHOD, SCALAR_CALL_METHOD}:
        from .hia_safe_core import ASSUMPTIONS
        _require(domain == (SCALAR_CALL_DOMAIN if method == SCALAR_CALL_METHOD else SAFE_CORE_DOMAIN),
                 "independent machine proof domain differs")
        assumptions.extend(_item("safe_core_assumption_" + str(index), statement)
                           for index, statement in enumerate(ASSUMPTIONS))
        if method == SCALAR_CALL_METHOD:
            assumptions.append(_item("agent_scalar_call_projection", "This explicitly selected profile proves only the complete exported invocation of two to four reachable straight-line unsigned scalar functions, an acyclic call graph and an empty foreign manifest. It establishes no independent external callee ABI contract, resource or loop theorem. Other claims and the default single-function profile remain separate."))
        else:
            assumptions.append(_item("agent_scalar_projection", "The Agent path admits only the final shared ELF of one unsigned scalar acyclic function and an empty foreign export manifest; the broader raw checker's borrowed-range support is not exposed here."))
        obligations = [item for item in obligations
                       if item["id"] not in {"core_to_machine_refinement", "abi_ffi_loading", "native_resources"}]
        obligations.extend([
            _item("complete_hardware_isa_refinement", "The independent Core/x86/ELF models are trusted; their refinement to the complete hardware ISA and actual CPU behavior is not kernel-proved."),
            _item("caller_ffi_loader_validity", "Modeled SysV saved state, stack alignment and memory bounds are checked; real caller validity, stack liveness, loader mapping, abort resolution and absence of hostile interposition remain assumptions."),
            _item("resources_outside_machine_model", "The model admits a live 16 KiB stack and acyclic execution; real stack exhaustion, heap/process resources, wall time and native execution costs are not proved."),
            _item("distinct_native_trap_codes", "Native traps are observed as nonreturning abort; preservation of individual HIA trap codes is not established."),
        ])
    if method == SELFHOST_SHARED_METHOD:
        from .hia_selfhost_shared_proof import assumptions as scalar_assumptions
        _require(domain == SELFHOST_SHARED_DOMAIN, "selfhost scalar proof domain differs")
        assumptions.extend(_item("selfhost_scalar_assumption_" + str(index), statement)
                           for index, statement in enumerate(scalar_assumptions()))
        assumptions.append(_item("agent_selfhost_scalar_projection", "This explicit delivery profile admits only one pure primitive-v8 u8 parameter/result, one straight-line Core block and the checked zero-import body/wrapper ELF. This proof alone grants no execution or adoption authority; the separately selected execution profile still requires fresh same-child proof and loaded-byte binding."))
        obligations = [item for item in obligations
                       if item["id"] not in {"core_to_machine_refinement", "abi_ffi_loading", "native_resources"}]
        obligations.extend([
            _item("complete_hardware_isa_refinement", "The independent Python Core/x86/ELF models and Z3 remain assumptions; no kernel-checked complete-ISA refinement is supplied."),
            _item("caller_ffi_loader_validity", "The model checks full RAX, saved state and stack accesses. Real caller stack liveness, FFI/loader behavior and actual loaded bytes require separate observations."),
            _item("resources_outside_machine_model", "The caller supplies a live 16 KiB stack. Real exhaustion, process resources, wall time, concurrency and side channels remain outside the model."),
        ])
    if method == SELFHOST_LEAF_METHOD:
        from .hia_selfhost_leaf_proof import assumptions as leaf_assumptions
        _require(domain == SELFHOST_LEAF_DOMAIN, "selfhost scalar leaf proof domain differs")
        assumptions.extend(_item("selfhost_leaf_assumption_" + str(index), statement)
                           for index, statement in enumerate(leaf_assumptions()))
        assumptions.append(_item("agent_selfhost_leaf_projection", "One explicit primitive-v8 pure-u8 function, one straight-line block and exact retained wrapperless LEAF_LAYOUT bytes. This receipt grants no execution or adoption authority."))
        obligations = [item for item in obligations
                       if item["id"] not in {"core_to_machine_refinement", "abi_ffi_loading", "native_resources"}]
        obligations.extend([
            _item("complete_hardware_isa_refinement", "The independent Python Core/x86/ELF models and pinned Z3 remain trusted; no complete-ISA/checker refinement theorem is supplied."),
            _item("caller_ffi_loader_validity", "The model checks full RAX, preserved state and no explicit stack or caller-memory accesses. Actual caller/FFI/loader correspondence and loaded bytes require separate observations."),
            _item("resources_outside_machine_model", "Caller stack liveness, resource exhaustion, wall time, concurrency and side channels remain outside the model."),
        ])
    if method == ARM64_OBJECT_METHOD:
        from .hia_arm64_object_validation import ASSUMPTIONS
        _require(domain == ARM64_OBJECT_DOMAIN, "ARM scalar supplied-object domain differs")
        assumptions.extend(_item("arm64_scalar_assumption_" + str(index), statement)
                           for index, statement in enumerate(ASSUMPTIONS))
        obligations = [item for item in obligations
                       if item["id"] not in {"core_to_machine_refinement", "abi_ffi_loading", "native_resources"}]
        obligations.extend([
            _item("complete_hardware_isa_refinement", "Independent Python A64/Core/object models and pinned Z3 remain trusted; no complete hardware ISA or kernel-checked soundness theorem is supplied."),
            _item("actual_caller_loader_and_integer_abi", "The modeled integer saved state and private frame are checked. A valid live caller stack, actual executable mappings, final/loaded bytes, FP/SIMD and the remaining platform ABI are not proved."),
            _item("resources_outside_machine_model", "The caller provides a live 576-byte private stack region. Real exhaustion, process resources, timing, signals and concurrency are outside this finite object model."),
        ])
    if status != "proved":
        obligations.append(_item("requested_property", "The requested property is not established; this result is " + status + " and cannot satisfy a required proof."))

    solver = evidence.get("solver") if method in {"compositional_scalar_effect", SAFE_CORE_METHOD, SCALAR_CALL_METHOD, SCALAR_CORE_METHOD, SELFHOST_SHARED_METHOD, SELFHOST_LEAF_METHOD, ARM64_OBJECT_METHOD} else None
    solver_fields = ("name", "version", "binding_sha256", "library_sha256")
    _require(solver is None or type(solver) is dict and all(type(solver.get(key)) is str for key in solver_fields),
             "solver identity is incomplete")
    solver_identity = None if solver is None else {key: solver[key] for key in solver_fields}
    return {
        "schema": PROOF_SCHEMA, "claim": claim, "status": status, "domain": domain,
        "subject": deepcopy(subject),
        "property": {"id": claim, "statement": _PROPERTIES[method]},
        "profile": deepcopy(profile), "validator": deepcopy(profile),
        "assumptions": assumptions,
        "checker": {
            "name": _CHECKERS[method], "method": method,
            "installation": deepcopy(installation),
            "native_selection_sha256": digest({
                "schema": "hepta.hia.agent.proof-native-selection.v1",
                "native_helpers_sha256": installation.get("native_helpers_sha256"),
            }),
            "python": {"implementation": platform.python_implementation(), "version": platform.python_version()},
            "auxiliary_checker_sha256": evidence.get("checker_sha256") if method in {"compositional_scalar_effect", SAFE_CORE_METHOD, SCALAR_CALL_METHOD, SCALAR_CORE_METHOD, SELFHOST_SHARED_METHOD, SELFHOST_LEAF_METHOD, ARM64_OBJECT_METHOD} else None,
            "solver": solver_identity,
        },
        "unproved_obligations": obligations,
        "global_safety_proved": False, "execution_authority_granted": False,
    }


def assumptions_document(result):
    return {
        "schema": "hepta.hia.agent.proof-assumptions.v1",
        "subject": result["subject"], "property": result["property"],
        "profile": result["profile"], "checker": result["checker"],
        "assumptions": result["assumptions"], "assumptions_proved_here": False,
        "universal_core_to_machine_refinement_proved": False,
    }


def proof_contract_description():
    return {
        "schema": PROOF_SCHEMA, "proved_meaning": PROVED_MEANING,
        "required_scope_fields": list(PROOF_FIELDS),
        "all_statuses_require_scope": True,
        "unscoped_legacy_receipts_accepted": False,
        "sample_tests_are_proofs": False,
        "global_safety_proved": False, "execution_authority_granted": False,
        "encoding_check": "Same-implementation byte/object rederivation, not independent semantic validation.",
        "independent_native_refinement": {"method": SAFE_CORE_METHOD, "profile": SAFE_CORE_SERVICE_PROFILE,
            "domain": SAFE_CORE_DOMAIN, "retained_object_required": True,
            "producer_reemission_used": False, "whole_language_refinement": False},
        "explicit_scalar_call_native_refinement": {"method": SCALAR_CALL_METHOD,
            "profile": SCALAR_CALL_SERVICE_PROFILE, "domain": SCALAR_CALL_DOMAIN,
            "explicit_validation_profile_required": True, "retained_object_required": True,
            "producer_reemission_used": False, "whole_language_refinement": False,
            "proof_grants_execution_or_adoption": False},
        "independent_selfhost_scalar_refinement": {"method": SELFHOST_SHARED_METHOD,
            "profile": SELFHOST_SHARED_SERVICE_PROFILE, "domain": SELFHOST_SHARED_DOMAIN,
            "retained_object_required": True, "producer_reemission_used": False,
            "whole_language_refinement": False, "execution_or_adoption_enabled": False},
        "independent_selfhost_scalar_leaf_refinement": {
            "method": SELFHOST_LEAF_METHOD, "profile": SELFHOST_LEAF_SERVICE_PROFILE,
            "domain": SELFHOST_LEAF_DOMAIN, "retained_object_required": True,
            "producer_reemission_used": False, "whole_language_refinement": False,
            "proof_grants_execution_or_adoption": False},
        "optional_arm64_supplied_object_refinement": {"method": ARM64_OBJECT_METHOD,
            "profile": ARM64_OBJECT_SERVICE_PROFILE, "domain": ARM64_OBJECT_DOMAIN,
            "explicit_administrator_proof_selection_required": True,
            "retained_object_and_owned_cli_terminal_required": True,
            "producer_reemission_used": False, "whole_language_refinement": False,
            "execution_or_adoption_enabled": False},
        "explicit_scalar_call_core_equivalence": {"method": SCALAR_CORE_METHOD,
            "profile": SCALAR_CORE_PROFILE, "domain": SCALAR_CORE_DOMAIN,
            "existing_claim": "behavior_equivalence", "exact_baseline_required": True,
            "selected_scalar_execution_only": True, "shared_symbolic_inputs": True,
            "raw_queries_retained": True, "native_execution": False,
            "proof_grants_execution_or_adoption": False},
        "receipt_consumption": "Recheck exact subject/profile/checker, retained evidence conclusion and assumptions before satisfying any required claim.",
    }
