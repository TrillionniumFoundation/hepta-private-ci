"""Implemented HIA tool domain: explicit Agent decisions, direct native bytes.

The caller supplies context and candidate choices. This service does not search,
rank, fold, inline or invoke an optimizer implicitly. Its mutable state belongs
to the administrator-configured runtime authority, not a model-supplied user ID.
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import itertools
import json
import os
from pathlib import Path
import platform
import signal
import sqlite3
import tempfile
import time
import uuid

from .hia_agent_contract import (VERSION, ROOT, COST_POLICY_SCHEMA, OBJECTIVE_SCHEMA,
    PLAN_SCHEMA, SCALAR_LEAF_PLAN_SCHEMA, WORKLOAD_SCHEMA, TYPED_COMPILE_WORKLOAD_SCHEMA,
    catalog, installation_manifest, validate)
from .hia_agent_store import (AgentRejected, AgentStore, capture_path, digest, keys,
    reject, uint64, wire, decode_data, _agent_resource_path)
from .hia_program import HIAProgramRejected, verify_program
from .hia_program_tools import decode_json
from .hia_proof_contract import (PROOF_SCHEMA, PROVED_MEANING, proof_subject, proof_result,
    assumptions_document, proof_contract_description, SAFE_CORE_METHOD, SAFE_CORE_DOMAIN,
    SAFE_CORE_SERVICE_PROFILE, SELFHOST_SHARED_METHOD, SELFHOST_SHARED_SERVICE_PROFILE,
    SELFHOST_SHARED_DOMAIN)
from .hia_compiler_producer import (SELFHOST_SCALAR_SHARED_DELIVERY, SELFHOST_SCALAR_SHARED_EXECUTION,
    SELFHOST_SCALAR_LEAF_DELIVERY, SELFHOST_SCALAR_LEAF_EXECUTION)
from .hia_selfhost_leaf_proof import METHOD as SELFHOST_LEAF_METHOD
from .hia_scalar_call_proof import (METHOD as SCALAR_CALL_METHOD,
    SERVICE_PROFILE as SCALAR_CALL_SERVICE_PROFILE, DOMAIN as SCALAR_CALL_DOMAIN)
from .hia_word64_proof import (METHOD as WORD64_METHOD,
    SERVICE_PROFILE as WORD64_SERVICE_PROFILE, DOMAIN as WORD64_DOMAIN)
from .hia_hosted_scalar_producer import (
    selected_hosted_scalar_producer, JSON_CORE_NATIVE_OWNER_PROFILE,
    JSON_CORE_NATIVE_OWNER_PROFILES, POSITION_CORE_NATIVE_OWNER_PROFILE,
)
from .hia_typed_workspace_producer import (
    selected_typed_workspace_producer, PROFILE as TYPED_WORKSPACE_PROFILE,
    INPUT_FORMATS as TYPED_WORKSPACE_INPUT_FORMATS,
)

from .hia_complete_pipeline_producer import (
    selected_complete_pipeline_producer, PROFILE as COMPLETE_PIPELINE_SOURCE_PROFILE,
)


def _admit_raw_core_artifact(raw, ref, caller, *, with_source_map=False, with_complete_source_map=False):
    """Preserve the two original caller gates; retain bytes through Core decode."""
    if type(with_complete_source_map) is not bool or (with_complete_source_map and not with_source_map):
        raise TypeError("complete metadata must accompany the original position mapping")
    from .hia_native_helpers import (
        core_json_arm64_composition_selected, raw_core_artifact_intake_scope,
    )

    def admit_program(value):
        try:
            return verify_program(value)
        except HIAProgramRejected as exc:
            # Match assembly imports at this verification boundary only. The
            # same exception class also represents runtime and proof failures.
            if not hasattr(exc, "phase"):
                exc.phase = "core_verification"
            from .hia_diagnostics import core_rejection
            exc.pending_core_diagnostic = core_rejection(exc, raw, source_artifact=ref)
            raise

    from .hia_producer_scope_state import MODULE_CORE_JSON_OWNER
    module_owner = None
    if MODULE_CORE_JSON_OWNER.get() is not None:
        from .hia_module_core_json_intake import selected_owner
        module_owner = selected_owner()
        intake_scope = module_owner.raw_scope
    elif core_json_arm64_composition_selected():
        intake_scope = raw_core_artifact_intake_scope
    else:
        checked = admit_program(decode_json(raw))
        if with_complete_source_map:
            return checked, None, None, None
        return (checked, None, None) if with_source_map else (checked, None)
    mapping_bytes = None
    complete_mapping = None
    with intake_scope(raw, artifact_ref=ref, caller=caller) as intake:
        # Keep the editing/API 128-depth gate first. Do not retry a failed
        # native parse through the hosted parser to obtain a different message.
        with intake.phase("edit_decode"):
            decoded = decode_json(raw)
            submitted_schema = decoded.get("schema") if type(decoded) is dict else None
            del decoded
        with intake.phase("core_verify"):
            checked = admit_program(raw)
        if module_owner is not None:
            from .hia_module_compiler_v9_producer import require
            require(checked.structured_bytes is None and type(submitted_schema) is str
                and submitted_schema in {"hepta.hia.program.v8", "hepta.hia.program.v9"},
                "selected current-module producer requires explicit primitive Core v8 or v9")
        from .hia_core_json_intake_native import POSITION_PROFILE
        if with_source_map and intake.binding.profile == POSITION_PROFILE:
            mapping_bytes = intake.mapping_bytes(checked, raw, ref["uri"])
            if with_complete_source_map:
                from .hia_complete_source_map import CompleteSourceMapUnavailable
                from .hia_context_source_map import _complete_mapping_bytes_for_live_intake
                try:
                    complete_mapping = {
                        "status": "complete",
                        "payload": _complete_mapping_bytes_for_live_intake(intake, checked, raw, ref["uri"]),
                    }
                except CompleteSourceMapUnavailable as failure:
                    complete_mapping = {
                        "status": "unavailable", "complete": False, "reason": str(failure)[:4096],
                    }
        observation = intake.finish(
            checked.canonical_bytes, primitive_document=checked.structured_bytes is None)
    if with_complete_source_map:
        return checked, observation, mapping_bytes, complete_mapping
    return ((checked, observation, mapping_bytes) if with_source_map
            else (checked, observation))


def _now():
    return datetime.now(timezone.utc).isoformat()


def _signatures(program, foreign_buffer_exports=()):
    from .hia_program_native import WIDTHS
    from .hia_native_byte_abi import normalize_exports
    from .hia_agent_buffers import PROFILE as BUFFER_PROFILE
    document = program.as_dict()
    signatures = {fn["name"]: {"params": [p["type"] for p in fn["params"]],
                         "returns": fn["returns"]}
            for fn in document["functions"] if fn["name"] in program.scalar_entrypoints
            and all(p["type"] in set(WIDTHS) | {"bool"} for p in fn["params"])
            and len(fn["returns"]) <= 1
            and all(typ in set(WIDTHS) | {"bool", "unit"} for typ in fn["returns"])}
    exports = dict(normalize_exports(foreign_buffer_exports, program))
    for fn in document["functions"]:
        if fn["name"] in exports:
            signatures[fn["name"]] = {"params": [p["type"] for p in fn["params"]],
                "returns": fn["returns"], "abi": BUFFER_PROFILE,
                "max_buffer_bytes": exports[fn["name"]]}
    return signatures


def _vm_observation(program, case, *, steps=1_000_000, heap=16 * 1024 * 1024,
                    foreign_buffer_exports=()):
    from .hia_program_runtime import execute_program, HIAProgramBudgetExceeded, HIAProgramTrap
    if case["function"] in dict(foreign_buffer_exports):
        from .hia_agent_buffers import reference_observation
        return reference_observation(program, case, foreign_buffer_exports,
                                     steps=10_000_000, heap=heap)
    try:
        result = execute_program(program, case["function"], case["arguments"],
                                 max_steps=steps, max_heap_bytes=heap)
    except HIAProgramTrap as exc:
        return {"status": "trapped", "trap_code": exc.code, "ledger": exc.report}
    except HIAProgramBudgetExceeded as exc:
        return {"status": "budget_exceeded", "budget_code": exc.code, "ledger": exc.report}
    return {"status": "returned", "values": result["values"], "ledger": result}


def _value_observation(observation):
    value = ({"status": "returned", "values": observation["values"]}
             if observation["status"] == "returned" else {"status": observation["status"]})
    if "buffers" in observation:
        value["buffers"] = observation["buffers"]
    return value

class HIAAgentService:
    def _hosted_scalar_proof(self):
        return self.hosted_scalar is not None and self.hosted_scalar.proof_profile is not None

    def _selfhost_shared(self):
        return (self.producer is not None
                and self.producer.delivery_profile == SELFHOST_SCALAR_SHARED_DELIVERY)

    def _selfhost_leaf(self):
        return (self.producer is not None
                and self.producer.delivery_profile == SELFHOST_SCALAR_LEAF_DELIVERY)

    def _scalar_delivery(self):
        return self._selfhost_shared() or self._selfhost_leaf()

    def _selfhost_execution(self):
        return ((self._selfhost_shared()
                and self.producer.execution_profile == SELFHOST_SCALAR_SHARED_EXECUTION)
                or (self._selfhost_leaf()
                and self.producer.execution_profile == SELFHOST_SCALAR_LEAF_EXECUTION))

    def _checked_execution(self):
        return self.scalar_call_execution is not None or self._selfhost_execution()

    def _execution_field(self):
        return "scalar_call_execution_profile" if self.scalar_call_execution is not None else "selfhost_execution_profile"

    def _execution_profile(self):
        return self.scalar_call_execution if self.scalar_call_execution is not None else (self.producer.execution_profile if self._selfhost_execution() else None)

    def _build_implementation_identity(self):
        if self.scalar_call_execution is not None or self.linux_owned is not None:
            from .hia_program_native import _implementation_hash
            return _implementation_hash()
        return self.identities["backend_sha256"]

    def _execution_owner(self):
        if self.scalar_call_execution is not None:
            from . import hia_agent_scalar_call_execution
            return hia_agent_scalar_call_execution
        if self._selfhost_leaf():
            from . import hia_agent_leaf_execution
            return hia_agent_leaf_execution
        from . import hia_agent_selfhost_execution
        return hia_agent_selfhost_execution

    def _hosted_scalar_fields(self):
        if self.hosted_scalar is None:
            return {}
        producer = self.hosted_scalar.description()
        result = {"hosted_scalar_object_profile": producer["profile"],
                  "target_triple": producer["target"], "object_format": producer["format"]}
        if self.hosted_scalar.owner_profile is not None:
            result["hosted_scalar_object_owner_profile"] = self.hosted_scalar.owner_profile
        if self._hosted_scalar_proof():
            result["hosted_scalar_object_proof_profile"] = self.hosted_scalar.proof_profile
        return result

    def _hosted_scalar_fields_match(self, value):
        expected = self._hosted_scalar_fields()
        return all((name in value) == (name in expected)
                   and (name not in expected or value[name] == expected[name])
                   for name in ("hosted_scalar_object_profile", "hosted_scalar_object_proof_profile",
                                "hosted_scalar_object_owner_profile", "target_triple", "object_format"))

    def _hosted_proof_fields(self):
        # An owner marker records selection only, including a Core-only result.
        if not self._hosted_scalar_proof() and not (
                self.hosted_scalar is not None and self.hosted_scalar.owner_profile is not None):
            return {}
        return {name: value for name, value in self._hosted_scalar_fields().items()
                if name != "hosted_scalar_object_profile"}

    def _selected_proof_fields(self):
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import selection_fields
            return selection_fields(self)
        if self.typed_workspace is not None:
            from .hia_typed_workspace_agent import selection_fields
            return selection_fields(self)
        return self._hosted_proof_fields()

    def _module_object_only(self):
        return getattr(getattr(self, "producer", None), "object_only_runtime", False)

    def _reject_hosted_execution(self):
        if self._module_object_only():
            reject("E_HIA_MODULE_V9_PROFILE",
                   "current v9 module objects do not enable evaluation, adoption, rollback, slots or target execution",
                   "execution")
        if self.complete_pipeline_source is not None:
            reject("E_HIA_COMPLETE_PIPELINE_PROFILE",
                   "complete source pipeline objects do not enable evaluation, adoption, rollback, slots or target execution",
                   "execution")
        if self.typed_workspace is not None:
            reject("E_HIA_TYPED_WORKSPACE_PROFILE",
                   "Typed workspace ELF delivery does not enable evaluation, adoption, rollback or slot execution",
                   "execution")
        if self.hosted_scalar is not None:
            reject("E_HIA_HOSTED_SCALAR_PROFILE",
                   "hosted ARM64 objects do not enable evaluation, adoption, rollback or slot execution",
                   "execution")

    def _installation_identity(self):
        from .hia_linux_owned_scope import selected_linux_owned_execution
        selected = selected_linux_owned_execution()
        if selected is not None:
            return installation_manifest(execution_mode=selected.mode)
        return installation_manifest()

    def _journal_request_binding(self, tool, arguments):
        """Bind explicit producer selection without changing the request owner.

        Default callers retain the original two-field digest input. For an
        explicit selfhost execution selection, a changed backend conflicts
        with an existing key; its historical record is retained, not reissued.
        """
        if tool == "hia_describe" and type(arguments) is dict and "observation_key" in arguments:
            value = arguments["observation_key"]
            # Identifier regexes ending in '$' may admit a trailing newline.
            # The observation owner must bind one complete ASCII identifier.
            if not (type(value) is str and 1 <= len(value) <= 192 and value.isascii()
                    and value[0].isalnum()
                    and all(char.isalnum() or char in "_.:/-" for char in value)):
                reject("E_HIA_OBSERVATION_KEY", "observation_key must be a complete ASCII identifier of 1-192 characters")
        binding = {"tool": tool, "arguments": arguments}
        if getattr(self, "linux_owned", None) is not None:
            binding["linux_owned_backend"] = self.identities["backend_sha256"]
        elif self.hosted_scalar is not None:
            binding["hosted_scalar_backend"] = self.identities["backend_sha256"]
        elif self.complete_pipeline_source is not None:
            binding["complete_pipeline_source_backend"] = self.identities["backend_sha256"]
        elif self.typed_workspace is not None:
            binding["typed_workspace_backend"] = self.identities["backend_sha256"]
        elif self.scalar_call_execution is not None:
            binding["scalar_call_execution_backend"] = self.identities["backend_sha256"]
        elif self._module_object_only():
            binding["current_v9_module_backend"] = self.identities["backend_sha256"]
        elif self._selfhost_execution():
            binding["selfhost_execution_backend"] = self.identities["backend_sha256"]
        return binding

    def _check_journal_replay_identity(self):
        from .hia_native_helpers import native_helpers_identity
        if native_helpers_identity().get("native_helpers_sha256") != self.identities.get("native_helpers_sha256"):
            reject("E_HIA_IMPLEMENTATION_STALE", "native helper bundle differs before retained replay")
        if (getattr(self, "linux_owned", None) is not None
                or self.complete_pipeline_source is not None or self.hosted_scalar is not None or self.typed_workspace is not None
                or self._module_object_only() or self._checked_execution()) and self._installation_identity() != self.identities:
            reject("E_HIA_IMPLEMENTATION_STALE", "installed selected producer changed before retained replay")

    def __init__(self, state_root, *, artifact_roots=(), evaluation_window=None, evaluation_progress=None):
        self._evaluation_window, self._evaluation_progress = evaluation_window, evaluation_progress
        if evaluation_window is not None or evaluation_progress is not None:
            from .hia_evaluation_window import EvaluationWindow
            from .hia_evaluation_progress import Progress
            if type(evaluation_window) is not EvaluationWindow or type(evaluation_progress) is not Progress:
                reject("E_HIA_EVALUATION_CLOCK", "paired internal evaluation owners required")
        from .hia_linux_owned_scope import selected_linux_owned_execution, require_existing_namespace
        self.linux_owned = selected_linux_owned_execution()
        if self.linux_owned is not None:
            if Path(state_root) != self.linux_owned.state_root:
                reject("E_HIA_OWNED_NAMESPACE", "service root differs from its fixed operator selection")
            if self.linux_owned.access == "observe_only":
                require_existing_namespace(state_root)
        from .hia_macos_scalar_scope import selected_macos_scalar_execution
        self._macos = None
        macos = selected_macos_scalar_execution()
        if macos is not None:
            from .hia_macos_scalar_agent import MacOSScalarAgent
            self._macos = MacOSScalarAgent(self, state_root, artifact_roots, macos)
            return
        from .hia_compiler_producer import selected_compiler_producer
        self.producer = selected_compiler_producer()
        from .hia_scalar_call_execution_scope import selected_scalar_call_execution
        self.scalar_call_execution = selected_scalar_call_execution()
        self.hosted_scalar = selected_hosted_scalar_producer()
        self.typed_workspace = selected_typed_workspace_producer()
        self.complete_pipeline_source = selected_complete_pipeline_producer()
        if self.complete_pipeline_source is not None:
            self.complete_pipeline_source.check_selection()
            if any(value is not None for value in (
                    self.producer, self.hosted_scalar, self.typed_workspace)):
                reject("E_HIA_COMPLETE_PIPELINE_PROFILE",
                       "complete pipeline requires an exclusive source-export service selection")
        if self.typed_workspace is not None:
            self.typed_workspace.check_selection()
        if self.hosted_scalar is not None:
            self.hosted_scalar.check_selection()
        from .hia_candidate_budget_native import selected_candidate_budget, NativeCandidateBudgetStore
        from .hia_slot_ledger_native import selected_slot_ledger, NativeSlotLedgerStore
        from .hia_slot_result_native import selected_slot_result
        self._slot_result = selected_slot_result()
        candidate_budget_image = selected_candidate_budget()
        slot_ledger_image = selected_slot_ledger()
        self.catalog, self.catalog_sha256 = catalog(
            execution_mode=self.linux_owned.mode if self.linux_owned is not None else None)
        self.tools = {t["name"]: t for t in self.catalog["tools"]}
        self.identities = self._installation_identity()
        if self.linux_owned is not None and self.linux_owned.access == "observe_only":
            from .hia_linux_owned_scope import existing_discovery_store, open_existing_observation_store
            self._candidate_budget = self._slot_ledger = None
            self.artifact_roots = tuple(Path(root).absolute().resolve(strict=True) for root in artifact_roots)
            artifact_roots = self.artifact_roots
            if any(not root.is_dir() for root in self.artifact_roots):
                reject("E_HIA_PROFILE", "configured artifact roots must be directories")
            with existing_discovery_store(state_root) as existing:
                self.store = existing
                self._profiles()
            # Ordinary request/cost journaling remains the original service
            # behavior after complete existing discovery has been admitted.
        self.store = (open_existing_observation_store(state_root)
                      if self.linux_owned is not None and self.linux_owned.access == "observe_only"
                      else AgentStore(state_root))
        self._candidate_budget = None
        self._slot_ledger = None
        try:
            self._candidate_budget = (NativeCandidateBudgetStore(self.store, candidate_budget_image)
                                      if candidate_budget_image is not None else None)
            self._slot_ledger = (NativeSlotLedgerStore(self.store, slot_ledger_image)
                                 if slot_ledger_image is not None else None)
            self.artifact_roots = tuple(Path(root).absolute().resolve(strict=True) for root in artifact_roots)
            if any(not root.is_dir() for root in self.artifact_roots):
                reject("E_HIA_PROFILE", "configured artifact roots must be directories")
            self._profiles()
        except BaseException as error:
            cleanups = ([self._candidate_budget.close] if self._candidate_budget is not None else [])
            for cleanup in [*cleanups, self.store.close]:
                try:
                    cleanup()
                except BaseException as failure:
                    error.add_note('service construction cleanup failed: ' + type(failure).__name__)
            raise

    def close(self):
        if self._macos is not None:
            return self._macos.close()
        try:
            if self._candidate_budget is not None:
                self._candidate_budget.close()
        finally:
            self.store.close()

    def _profiles(self):
        from .hia_program_native import TARGET, PROFILE, SUPPORTED_OPCODES, CORE_SCHEMAS, IMPORTS
        from .hia_schema import schema_registry
        from .hia_safe_core import ARTIFACT_PROFILE, LIMITS
        common = {"implementation": self.identities, "catalog_sha256": self.catalog_sha256}
        bodies = {
            "compiler": {**common, "schema": "hepta.hia.agent.compiler-profile.v1",
                "backend": "hia-direct", "implicit_profitability_optimizer": False,
                "llvm_codegen": False, "external_assembler": False},
            "target": {"schema": "hepta.hia.agent.target-profile.v1", "triple": TARGET,
                "isa": "x86-64", "abi": "SysV AMD64 LP64 scalar entries; opt-in synchronous borrowed-byte snapshots",
                "operating_system": "Linux", "max_memory_bytes": str(4 * 1024**3),
                "min_memory_bytes": str(64 * 1024**2), "features": ["baseline-x86-64"]},
            "backend": {**common, "schema": "hepta.hia.agent.backend-profile.v1", "profile": PROFILE,
                "target": TARGET, "core_schemas": sorted(CORE_SCHEMAS), "opcodes": sorted(SUPPORTED_OPCODES),
                "runtime_imports": sorted(IMPORTS), "external_abi": "v1 integer/bool scalar inputs and at most one scalar/unit result; v2 explicit readbuf/mutbuf snapshots and one u32 result",
                "borrowed_byte_snapshots": {"workload_schema": "hepta.hia.agent.workload.v2",
                    "profile": "hepta.hia.agent.borrowed-byte-snapshots.v1",
                    "max_buffer_bytes": 1048576, "max_workload_buffer_bytes": 33554432,
                    "pointer_authority": "child-owned distinct synchronous allocations; caller supplies bytes only",
                    "observation": "all external bytes on return and confirmed abort; fresh initial bytes on every repetition",
                    "reference_limits": {"max_steps": 10000000, "max_heap_bytes": 16777216, "max_call_depth": 256},
                    "independent_native_refinement": "unsupported"},
                "max_stack_frame_bytes": 65536, "max_exports": 128,
                "object_emission_external_tool": False, "shared_linker": "GNU ld only",
                "native_resource_limits": "disposable child wall/CPU/address-space limits; no VM tick guarantee",
                "universal_backend_refinement_proved": False, "self_hosted": False},
            "artifact": {"schema": "hepta.hia.agent.artifact-profile.v1", "inline_utf8_characters": 65536,
                "max_path_bytes": 8 * 1024**2, "path_root_count": len(self.artifact_roots),
                "path_roots_sha256": digest([str(root) for root in self.artifact_roots]),
                "symlink_capture": False, "path_authority": "administrator configured roots only"},
            "validation": {**common, "schema": "hepta.hia.agent.validation-profile.v1",
                "core_admission": "existing whole-program verifier",
                "behavior_equivalence": ["exact Core identity", "exhaustive pure acyclic scalar domain with at most 12 input bits",
                    "optional existing pinned-Z3 structural scalar/effect profile"],
                "canonical_core_to_machine_refinement": "unsupported",
                "independent_native_refinement": {"method": SAFE_CORE_METHOD,
                    "profile": SAFE_CORE_SERVICE_PROFILE, "artifact_profile": ARTIFACT_PROFILE,
                    "output_kind": "shared", "entry_abi": "one unsigned scalar acyclic function; no borrowed or foreign entries",
                    "foreign_buffer_exports": [], "limits": dict(LIMITS),
                    "inputs": "the exact retained build object, final ELF and canonical Core; no reemission",
                    "proof_scope": SAFE_CORE_DOMAIN},
                "machine_plan_refinement": "separately checked layout, scratch-register, scalar register-lifetime, explicit compact frame and exact encoding choices relative to assumed-correct canonical lowering",
                "encoding_check": "rederive entire object and linked image; validate retained identities and ABI",
                "sample_tests_are_proofs": False, "proof_result_schema": PROOF_SCHEMA,
                "proved_meaning": PROVED_MEANING, "unscoped_legacy_receipts_accepted": False},
            "lowering": {**common, "schema": "hepta.hia.agent.lowering-profile.v1",
                "rules": "fixed stack slots; fixed scratch registers; source block order; explicit control transfers",
                "selection_authority": "semantic implementation only", "profitability_passes": []},
            "plan": {**common, "schema": "hepta.hia.agent.plan-profile.v1", "plan_schema": PLAN_SCHEMA,
                "supported_schemas": [item["properties"]["schema"]["const"] for item in PLAN_SCHEMA["oneOf"]],
                "choices": "v1 block permutation; v2 block/function permutation, r10/r11 bijection, exact immediate encodings and bounded function alignment; v3 checked scalar assignments to rbx/r12-r15 and explicit register-only CMOV selection; v4 also admits r8/r9 scalar values only in whole functions within the fixed leaf opcode/type profile, with no returning calls or implicit r8/r9 writes and with checked inclusive lifetimes; v5 explicitly omits register-only scalar value slots while preserving auxiliary areas, stack probing, alignment and ABI",
                "preserved": ["original Core", "checked scalar value locations", "logical operation and effect order within each block", "entry and CFG edges", "public ABI"],
                "unchecked_bytes": False, "automatic_layout_search": False},
        }
        if self.producer is not None:
            producer = self.producer.description()
            bodies["compiler"].update(backend="hia-selfhost", producer=producer)
            bodies["backend"] = {**common, "schema": "hepta.hia.agent.backend-profile.v1",
                "profile": producer["profile"], "target": producer["target"], "producer": producer,
                "core_schemas": list(getattr(self.producer, "core_schemas", ("hepta.hia.program.v8",))),
                "structured_inputs": False,
                "output_kinds": ["object"], "codegen_kinds": ["canonical"],
                "external_abi": "0..16 non-unit scalar parameters; zero or one scalar/unit result",
                "max_exports": 128, "runtime_imports": ["calloc", "free"],
                "foreign_buffer_exports": False, "machine_plans": False,
                "object_emission_external_tool": True,
                "object_emission_tool": "operator-pinned HIA selfhost compiler",
                "external_assembler_used": False, "shared_linker": None,
                "hosted_admission_and_publication": True, "self_hosted": True,
                "whole_native_delivery_qualified": False, "whole_worker_self_hosted": False,
                "universal_backend_refinement_proved": False}
            if self._module_object_only():
                bodies["backend"].update(evaluate_supported=False, adopt_supported=False,
                    rollback_supported=False, slot_status_supported=False, slot_invocation_supported=False)
            if getattr(self.producer, "native_core_admission", False):
                bodies["backend"].update(native_core_admission=True,
                    primitive_core_declaration_and_body_policy_owner="HIA",
                    hosted_primitive_core_declaration_and_body_policy=False,
                    hosted_boundaries=producer["native_core_installation"]["scope"]["hosted_boundaries"])
                bodies["validation"]["core_admission"] = (
                    "actual selected HIA whole primitive Core admission; strict decoding, snapshots, "
                    "normalization and VerifiedProgram custody remain hosted")
            if self._module_json_intake():
                bodies["backend"].update(native_raw_core_json_intake=True,
                    private_json_owner_descriptor_sha256=producer["native_json_installation"]["private_json_owner_descriptor_sha256"],
                    json_environment_selectors=False,
                    hosted_boundaries=producer["native_json_installation"]["scope"]["hosted_boundaries"])
                bodies["validation"].update(
                    core_admission="actual private raw-artifact HIA JSON decode/canonicalization and primitive Core entry; foreign objects, integer conversion and custody remain hosted",
                    retained_raw_intake_is_not_parser_refinement_proof=True)
                bodies["lowering"].update(raw_core_intake_callers=["agent_program", "agent_candidate_import"],
                    raw_core_intake_limits={"bytes": 8388608, "nodes": 262144, "edit_depth": 128, "core_depth": 64},
                    owner_selection_implies_admission_execution=False, raw_intake_does_not_inherit_public_dict_history=True)
            bodies["lowering"].update(
                rules="explicit operator-pinned bounded selfhost compiler; canonical object only",
                producer=producer, inspection="unsupported")
            bodies["plan"].update(supported_schemas=[], choices="unsupported by the selected selfhost producer")
            bodies["validation"]["machine_plan_refinement"] = "unsupported by the selected selfhost producer"
            bodies["validation"]["encoding_check"] = "rerun the same pinned selfhost producer and compare the entire retained object; this is not a compiler-correctness proof"
            bodies["validation"]["independent_native_refinement"].update(
                available=False, reason="the selected producer emits objects; this proof profile requires shared images")
            if self._selfhost_shared():
                from .hia_selfhost_scalar_shared import PROFILE as DELIVERY_PROFILE
                from .hia_safe_core import SELFHOST_SCALAR_ARTIFACT_PROFILE
                bodies["backend"].update(profile=DELIVERY_PROFILE, output_kinds=["shared"],
                    external_abi="exactly one pure u8 argument/result; complete RAX normalized",
                    max_exports=1, runtime_imports=[], shared_linker="GNU ld only",
                    core_scope="primitive v8; one straight-line block; const, wrapping add/sub/mul and bitwise operations",
                    delivery_profile=SELFHOST_SCALAR_SHARED_DELIVERY,
                    evaluate_supported=False, adopt_supported=False,
                    fresh_independent_proof_before_publication=True)
                bodies["lowering"].update(rules="operator-pinned native selfhost object; closed zero-import shared linkage; fresh supplied-byte validation before publication")
                bodies["validation"]["encoding_check"] = "rerun the same pinned compiler and linker and compare the complete retained object and final image; this is not independent semantic refinement"
                bodies["validation"]["independent_native_refinement"] = {
                    "available": True, "method": SELFHOST_SHARED_METHOD,
                    "profile": SELFHOST_SHARED_SERVICE_PROFILE, "artifact_profile": SELFHOST_SCALAR_ARTIFACT_PROFILE,
                    "output_kind": "shared", "entry_abi": "one pure primitive-v8 u8 argument/result and one Core block",
                    "foreign_buffer_exports": [], "limits": dict(LIMITS),
                    "inputs": "exact retained actual selfhost object, final ELF and Core; fresh proof without reemission",
                    "proof_scope": SELFHOST_SHARED_DOMAIN, "evaluation_or_adoption_enabled": False}
                if self._selfhost_execution():
                    bodies["backend"].update(execution_profile=SELFHOST_SCALAR_SHARED_EXECUTION,
                        evaluate_supported=True, adopt_supported=True,
                        execution_authority="operator selection plus same-child fresh supplied-byte proof and sealed complete-RX binding",
                        execution_abi="complete u64 RAX; one logical u8 argument/result; no external buffers",
                        future_calls="each lease invocation repeats proof/load binding within its own existing native call cap")
                    bodies["validation"]["independent_native_refinement"]["evaluation_or_adoption_enabled"] = True
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import profile_bodies
            profile_bodies(self, bodies)
        if self.hosted_scalar is not None:
            producer = self.hosted_scalar.description()
            bodies["compiler"].update(producer=producer)
            bodies["target"].update(triple=producer["target"], isa="AArch64",
                abi="0..6 unsigned register scalars and one unsigned scalar result; no FP/SIMD or whole-ABI proof",
                operating_system="macOS" if producer["format"] == "MACHO64" else "Android",
                features=["finite-scalar-aarch64"], target_hardware_observed=False)
            bodies["backend"] = {**common, "schema": "hepta.hia.agent.backend-profile.v1",
                "profile": producer["profile"], "target": producer["target"], "producer": producer,
                "core_schemas": producer["core_schemas"], "opcodes": producer["opcodes"],
                "scalar_types": producer["scalar_types"], "functions": 1, "blocks": 1,
                "max_parameters": 6, "max_operations": 64, "max_exports": 1,
                "output_kinds": ["object"], "object_format": producer["format"],
                "codegen_kinds": ["canonical"], "runtime_imports": [],
                "foreign_buffer_exports": False, "machine_plans": False,
                "object_emission_external_tool": False, "shared_linker": None,
                "hosted_admission_and_publication": True, "self_hosted": False,
                "whole_worker_self_hosted": False, "whole_native_delivery_qualified": False,
                "universal_backend_refinement_proved": False,
                "evaluate_supported": False, "adopt_supported": False, "rollback_supported": False}
            bodies["lowering"].update(
                rules="finite hosted ARM64 scalar lowerer; fixed stack slots and canonical object only",
                producer=producer, inspection="unsupported")
            if self.hosted_scalar.owner_profile is not None:
                bodies["backend"].update(
                    hosted_scalar_object_owner_profile=self.hosted_scalar.owner_profile,
                    host_native_owners=True, native_owner_host="linux-x86_64-lp64",
                    whole_backend_self_hosted=False)
                bodies["lowering"].update(
                    rules="selected HIA whole-function scalar lowerer and HIA object container; hosted Core admission, marshalling and publication",
                    owner_selection_implies_execution_or_proof=False)
            bodies["plan"].update(supported_schemas=[], choices="unsupported by the selected hosted ARM64 object producer")
            bodies["validation"] = {**common, "schema": "hepta.hia.agent.validation-profile.v1",
                "core_admission": "existing whole-program verifier plus the finite ARM64 scalar profile",
                "supported_claims": ["core_admission"], "supported_subjects": ["core"],
                "behavior_equivalence": "unsupported", "canonical_core_to_machine_refinement": "unsupported",
                "independent_native_refinement": {"available": False, "reason": "no ARM machine-code proof is supplied by this adapter"},
                "machine_plan_refinement": "unsupported", "encoding_check": "unsupported",
                "unsupported_claim_policy": "reject the entire request without a proof result",
                "sample_tests_are_proofs": False, "proof_result_schema": PROOF_SCHEMA,
                "proved_meaning": PROVED_MEANING, "unscoped_legacy_receipts_accepted": False}
            if self.hosted_scalar.owner_profile is not None:
                bodies["validation"].update(
                    hosted_scalar_object_owner_profile=self.hosted_scalar.owner_profile,
                    selected_owner_is_machine_proof=False)
            from .hia_hosted_scalar_producer import CORE_NATIVE_OWNER_PROFILE
            if self.hosted_scalar.owner_profile == CORE_NATIVE_OWNER_PROFILE:
                bodies["backend"].update(
                    hosted_admission_and_publication=False,
                    native_core_admission=True,
                    hosted_decoding_marshalling_target_checks_and_publication=True)
                bodies["lowering"].update(
                    rules="selected HIA Core admission, whole-function scalar lowerer and object container; hosted decoding, target-domain checks, marshalling and publication",
                    owner_selection_implies_admission_execution=False)
                bodies["validation"].update(
                    core_admission="actual selected HIA primitive Core admission followed by the finite hosted ARM64 target-domain check",
                    core_admission_observation="successful entry for this exact canonical Core and all three current owners; durable replay returns the original observation",
                    core_admission_is_machine_refinement=False)
            if self.hosted_scalar.owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES:
                bodies["backend"].update(
                    hosted_admission_and_publication=False,
                    native_core_admission=True,
                    native_raw_core_json_intake=True,
                    native_scalar_packet_from_canonical_core=True,
                    hosted_envelopes_dict_snapshots_ffi_target_checks_and_publication=True)
                bodies["lowering"].update(
                    rules="explicit raw-artifact JSON decode/canonicalize and primitive Core admission, then native packet construction from the same canonical Core, whole-function lowering and container; hosted Agent envelopes, public dict snapshots, target-domain checks, FFI buffers and publication",
                    raw_core_intake_callers=["agent_program", "agent_candidate_import"],
                    raw_core_intake_limits={"bytes": 8388608, "nodes": 262144,
                                            "edit_depth": 128, "core_depth": 64},
                    owner_selection_implies_admission_execution=False,
                    raw_intake_does_not_inherit_public_dict_history=True)
                bodies["validation"].update(
                    core_admission="actual raw-artifact intake and selected HIA primitive Core admission, followed by the finite hosted ARM64 target-domain check",
                    core_admission_observation="fresh canonical Core entry; separate original raw intake binds decoder/canonicalizer/Core completion to all six owners",
                    retained_raw_intake_is_not_parser_refinement_proof=True,
                    core_admission_is_machine_refinement=False)
                if self.hosted_scalar.owner_profile == POSITION_CORE_NATIVE_OWNER_PROFILE:
                    bodies["backend"].update(native_same_call_json_positions=True)
                    bodies["lowering"].update(
                        source_mapping="original Core submitted-decode arena; copied before the six-owner intake closes",
                        source_mapping_replay=False, seventh_position_owner=False)
            if self._hosted_scalar_proof():
                from .hia_arm64_object_proof import METHOD, PROFILE, SERVICE_PROFILE, DOMAIN
                bodies["validation"].update(
                    hosted_scalar_object_proof_profile=PROFILE,
                    supported_claims=["core_admission", "lowering_refinement"],
                    supported_subjects=["core", "native_artifact"],
                    independent_native_refinement={"available": True, "method": METHOD,
                        "profile": SERVICE_PROFILE, "artifact_profile": PROFILE,
                        "target": producer["target"], "object_format": producer["format"],
                        "scope": DOMAIN, "claims_per_native_request": ["lowering_refinement"],
                        "maximum_owned_cli_timeout_ms": 15000,
                        "recommended_context_timeout_ms": 60000,
                        "raw_owner_and_queries_retained": True, "producer_reemission_used": False,
                        "target_execution_observed": False, "execution_authority_granted": False})
        if self.typed_workspace is not None:
            producer = self.typed_workspace.description()
            bodies["compiler"].update(backend="hia-native-typed-modules", producer=producer)
            bodies["target"].update(triple=producer["target_triple"],
                abi="HIA internal sixteen-byte scalar slots; linked entry is a zero-argument scalar public export",
                operating_system="Linux", features=["finite-typed-scalar-modules-x86-64"])
            bodies["backend"] = {**common, "schema": "hepta.hia.agent.backend-profile.v1",
                "profile": producer["profile"], "target": producer["target_triple"],
                "producer": producer, "core_schemas": ["hepta.hia.program.v8"],
                "workspace_schema": "hepta.hia.core-workspace.v1",
                "candidate_import_format": "core-workspace-json.v1",
                "module_interface_workspace_schema": "hepta.hia.module-workspace.v1",
                "candidate_import_formats": producer["candidate_import_formats"],
                "workspace_schemas": producer["workspace_schemas"],
                "declared_module_interfaces": {
                    "format": "module-workspace-json.v1",
                    "schema": "hepta.hia.module-workspace.v1",
                    "comparison": "exact ordered primitive types, effects and returned-loan positions from the same graph observation",
                    "source_retention": "original wrapper, deterministic legacy projection, original interface receipt and complete Typed build files",
                    "import_selects_owner": False,
                    "adds_execution_authority": False},
                "workload_schema": "hepta.hia.agent.compile-only-workload.v1",
                "output_kinds": ["executable"], "object_format": "elf",
                "codegen_kinds": ["canonical"], "runtime_imports": [],
                "max_modules": 64, "max_parameter_slots": 16,
                "whole_workspace_core_admission": "existing whole-program checker over real linked definitions",
                "source_framing": "hosted mechanical framing of actual admitted per-module bodies; imports remain declarations",
                "type_interface_match": "actual HIA object signatures and complete HIA linker symbol matching",
                "native_images": producer["native_images"],
                "compiler_sha256": producer["compiler_sha256"],
                "foreign_buffer_exports": False, "machine_plans": False,
                "object_emission_external_tool": False, "external_assembler_used": False,
                "linker": "operator-pinned HIA ELF static linker",
                "evaluate_supported": False, "adopt_supported": False,
                "rollback_supported": False, "slot_invocation_supported": False,
                "selection_implies_native_entry": False,
                "whole_worker_self_hosted": False, "whole_native_delivery_qualified": False,
                "universal_backend_refinement_proved": False}
            bodies["lowering"].update(
                rules="fresh native graph plus exact retained canonical Core, real per-module HIA objects and HIA ELF linkage",
                producer=producer, inspection="unsupported",
                module_object_profile=producer["module_object_profile"],
                unchanged_source_tree_builder_guards=True,
                no_failure_fallback=True, target_execution_enabled=False)
            bodies["plan"].update(supported_schemas=[], choices="unsupported by the selected Typed workspace producer")
            bodies["validation"] = {**common, "schema": "hepta.hia.agent.validation-profile.v1",
                "supported_claims": ["core_admission"], "supported_subjects": ["core"],
                "core_admission": "actual native workspace graph followed by the existing whole-program checker and finite Typed framing/entry checks",
                "retained_inputs": "issued original workspace, canonical Core, entry, graph receipt and complete installed three-owner binding",
                "behavior_equivalence": "unsupported", "machine_plan_refinement": "unsupported",
                "encoding_check": "unsupported", "canonical_core_to_machine_refinement": "unsupported",
                "independent_native_refinement": {"available": False,
                    "reason": "existing v1-v7 and ARM/shared proof profiles do not prove Typed cross-module ELF"},
                "sample_tests_are_proofs": False, "proof_result_schema": PROOF_SCHEMA,
                "proved_meaning": PROVED_MEANING, "unscoped_legacy_receipts_accepted": False}
        if (self.producer is None and self.hosted_scalar is None
                and self.typed_workspace is None and self.complete_pipeline_source is None):
            from .hia_safe_core import SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_LIMITS
            bodies["validation_scalar_calls"] = {
                **common, "schema": "hepta.hia.agent.scalar-call-validation-profile.v1",
                "method": SCALAR_CALL_METHOD, "service_profile": SCALAR_CALL_SERVICE_PROFILE,
                "artifact_profile": SCALAR_CALL_ARTIFACT_PROFILE,
                "claims": ["lowering_refinement"], "subject_kind": "native_artifact",
                "output_kind": "shared", "base_program": None,
                "limits": dict(SCALAR_CALL_LIMITS), "proof_scope": SCALAR_CALL_DOMAIN,
                "true_explicit_export_required": True, "producer_reemission_used": False,
                "proof_result_schema": PROOF_SCHEMA, "proved_meaning": PROVED_MEANING,
                "execution_authority_granted": False, "default_validation_profile_changed": False,
                "receipt_consumption": "exact retained bytes and queries; same explicit profile on replay, evaluation and adoption",
            }
        if (self.producer is None and self.hosted_scalar is None
                and self.typed_workspace is None and self.complete_pipeline_source is None
                and self.scalar_call_execution is None):
            from .hia_word64_proof import profile_body, call_profile_body
            bodies["validation_word64"] = {**profile_body(common),
                "proof_result_schema": PROOF_SCHEMA, "proved_meaning": PROVED_MEANING}
            bodies["validation_word64_calls"] = {**call_profile_body(common),
                "proof_result_schema": PROOF_SCHEMA, "proved_meaning": PROVED_MEANING}
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import profile_bodies
            bodies.update(profile_bodies(self, common))
            bodies["target"].update(triple="x86_64-unknown-linux-gnu",
                abi="x86-64 ELF scalar object only; generated object is not executed",
                operating_system="Linux", features=["complete-source-pipeline-object"])
            bodies["lowering"].update(
                rules="public complete source pipeline after actual Core admission",
                producer=self.complete_pipeline_source.description(), inspection="unsupported",
                no_failure_fallback=True, target_execution_enabled=False)
            bodies["plan"].update(supported_schemas=[], choices="unsupported by the complete source pipeline")
            bodies["validation"].update(proof_result_schema=PROOF_SCHEMA, proved_meaning=PROVED_MEANING)
        if self._checked_execution():
            bodies["validation"]["changed_Core_acceptance"] = {
                "required_claim": "behavior_equivalence", "exact_actual_baseline_required": True,
                "entries": ["hia_evaluate", "hia_adopt"], "objective_cannot_disable": True,
                "same_canonical_Core_keeps_original_claims": True}
        if self.scalar_call_execution is not None:
            from .hia_safe_core import SCALAR_CALL_OPERATIONS, SCALAR_CALL_LIMITS
            from .hia_scalar_call_execution_scope import checked_encoding_identity
            from .hia_scalar_call_equivalence import METHOD as CORE_EQ_METHOD, DOMAIN as CORE_EQ_DOMAIN
            encoding = checked_encoding_identity()
            if encoding is not None:
                bodies["backend"]["machine_encoding"] = encoding
            bodies["validation"].update(scalar_call_core_equivalence={
                "method": CORE_EQ_METHOD, "domain": CORE_EQ_DOMAIN,
                "claim": "behavior_equivalence", "subject_kind": "core",
                "exact_base_program_required": True, "required_for_changed_Core": True,
                "raw_SMT2_retained": True, "machine_refinement_is_separate": True})
            bodies["backend"].pop("borrowed_byte_snapshots")
            bodies["target"].update(abi="SysV AMD64 LP64 unsigned scalar call DAG; complete RAX observed; no foreign buffers")
            bodies["plan"].update(supported_schemas=[], choices="explicit plans are outside the selected scalar-call execution profile")
            bodies["backend"].update(execution_profile=self.scalar_call_execution,
                output_kinds=["shared"], codegen_kinds=["canonical"],
                core_schemas=["hepta.hia.program.v8", "hepta.hia.program.v9"], max_exports=1,
                opcodes=sorted((SCALAR_CALL_OPERATIONS - {"int.add.checked", "int.sub.checked"}) | {"call"}),
                external_abi="at most six unsigned scalar/bool arguments and one unsigned scalar/bool result; full RAX",
                max_stack_frame_bytes=SCALAR_CALL_LIMITS["stack_bytes"], limits=dict(SCALAR_CALL_LIMITS),
                execution_scope="primitive v8/v9; two to four reachable unsigned scalar functions; single-block acyclic calls; no trap effects",
                execution_authority="operator selection plus fresh original SMT and complete RX observations in each owned child",
                future_calls="each lease repeats all original proof obligations before load and before/after calls within the unchanged native cap",
                retained_receipt_authorizes_execution=False,
                full_rax_observed=True, foreign_buffer_exports=False)
        if self.linux_owned is not None:
            from .hia_linux_owned_profile import EXECUTION_PROFILE, declaration
            bodies["linux_owned"] = {**common, "schema": EXECUTION_PROFILE,
                "declaration": declaration(), "operator_binding": self.linux_owned.session_binding(),
                "context_grants_authority": False, "request_arguments_grant_authority": False}
        self.profiles, self.profile_artifacts = {}, {}
        for name, body in bodies.items():
            ref, artifact = self.store.profile("hia-" + name + "-v1", body)
            self.profiles[name], self.profile_artifacts[name] = ref, artifact
        # Publish the exact bytes whose digest binds every request. A client
        # projection of JSON Schema (for example an opaque allOf type) is not
        # a substitute for the complete server-side input/output contract.
        from .hia_agent_contract import _catalog_filename
        filename = _catalog_filename(self.linux_owned.mode if self.linux_owned is not None else None)
        catalog_bytes = _agent_resource_path("docs/" + filename).read_bytes()
        if sha256(catalog_bytes).hexdigest() != self.catalog_sha256:
            reject("E_HIA_CATALOG_STALE", "tool catalog changed before discovery publication")
        self.resources = {
            "tool_catalog": self.store.put(catalog_bytes, "discovery"),
            "schema_registry": self.store.json(schema_registry(), "discovery"),
            "workload_schema": self.store.json(TYPED_COMPILE_WORKLOAD_SCHEMA if (self.complete_pipeline_source is not None or self.typed_workspace is not None)
                                                else WORKLOAD_SCHEMA, "discovery"),
            "objective_schema": self.store.json(OBJECTIVE_SCHEMA, "discovery"),
            "cost_policy_schema": self.store.json(COST_POLICY_SCHEMA, "discovery"),
            "plan_schema": self.store.json(
                SCALAR_LEAF_PLAN_SCHEMA if self._selfhost_leaf() else PLAN_SCHEMA, "discovery"),
            "proof_contract": self.store.json(proof_contract_description(), "discovery"),
        }
        from .hia_assurance_profile import PROFILE as RELEASE_PROFILE, release_description, release_objective
        release = release_description(installation=self.identities,
            backend_profile=self.profiles["backend"], execution_profile=self._execution_profile(),
            core_validation_profile=self.profiles["validation"],
            native_validation_profile=self.profiles.get("validation_scalar_calls", self.profiles["validation"])
                if self.scalar_call_execution is not None else self.profiles["validation"])
        if self._checked_execution():
            self.profiles["checked_release"], self.profile_artifacts["checked_release"] = self.store.profile(
                RELEASE_PROFILE, release)
            self.resources["checked_release"] = self.profile_artifacts["checked_release"]
            self.resources["checked_release_objective"] = self.store.json(release_objective(), "discovery")
        else:
            self.resources["checked_release"] = self.store.json(release, "discovery")
        from .hia_language_registry import language_registry, selected_capabilities
        registry = language_registry()
        self.resources["language_registry"] = self.store.json(registry, "discovery")
        for name, filename in (("assembly_grammar", "HIA_AGENT_ASSEMBLY.md"),
                               ("core_language", "HIA_PROGRAM.md"),
                               ("language_registry_guide", "HIA_LANGUAGE_REGISTRY.md"),
                               ("module_interfaces_guide", "HIA_MODULE_INTERFACES.md"),
                               ("module_packages_guide", "HIA_MODULE_PACKAGES.md"),
                               ("scalar_cfg_optimization_guide", "HIA_SCALAR_CFG_OPTIMIZATION_V8_V9.md"),
                               ("resource_cfg_optimization_guide", "HIA_V89_COMPOSITIONAL_OPTIMIZATION.md"),
                               ("machine_plan_guide", "HIA_AGENT_MACHINE_PLANS.md"),
                               ("proof_contract_guide", "HIA_AGENT_PROOF_RESULTS.md"),
                               ("machine_validation_guide", "HIA_SAFE_CORE_MACHINE_VALIDATION.md"),
                               ("scalar_call_validation_guide", "HIA_SAFE_CORE_SCALAR_CALLS_V1.md"),
                               ("scalar_call_execution_guide", "HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md"),
                               ("buffer_lifecycle_guide", "HIA_AGENT_BUFFER_LIFECYCLE.md"),
                               ("macro_policy_guide", "HIA_AGENT_MACRO_POLICY.md"),
                               ("byte_bootstrap_guide", "HIA_DIRECT_BYTE_BOOTSTRAP.md"),
                               ("self_hosting_core_guide", "HIA_SELF_HOSTING_CORE.md"),
                               ("self_hosting_core_support", "HIA_SELFHOST_CORE_SUPPORT.json"),
                               ("typed_scalar_modules_guide", "HIA_TYPED_SCALAR_MODULES_V1.md")):
            self.resources[name] = self.store.put(_agent_resource_path("docs/" + filename).read_bytes(), "discovery")
        from .hia_safe_core_discovery import (scalar_call_validation_description,
            borrowed_word64_validation_description, borrowed_word64_call_validation_description)
        self.resources["scalar_call_validation"] = self.store.json({
            **scalar_call_validation_description(agent_profile=self.profiles.get("validation_scalar_calls")),
            "guide": self.resources["scalar_call_validation_guide"],
            "agent_validation_profile_artifact": self.profile_artifacts.get("validation_scalar_calls"),
        }, "discovery")
        self.resources["borrowed_word64_validation"] = self.store.json({
            **borrowed_word64_validation_description(agent_profile=self.profiles.get("validation_word64")),
            "guide": self.resources["machine_validation_guide"],
            "agent_validation_profile_artifact": self.profile_artifacts.get("validation_word64"),
        }, "discovery")
        self.resources["borrowed_word64_call_validation"] = self.store.json({
            **borrowed_word64_call_validation_description(agent_profile=self.profiles.get("validation_word64_calls")),
            "guide": self.resources["machine_validation_guide"],
            "agent_validation_profile_artifact": self.profile_artifacts.get("validation_word64_calls"),
        }, "discovery")
        if self._scalar_delivery():
            guide = ("docs/HIA_AGENT_SELFHOST_SCALAR_LEAF_V1.md" if self._selfhost_leaf()
                     else "docs/HIA_AGENT_SELFHOST_SHARED_V1.md")
            self.resources["selfhost_shared_guide"] = self.store.put(
                _agent_resource_path(guide).read_bytes(), "discovery")
        if self.hosted_scalar is not None:
            self.resources["hosted_arm64_object_guide"] = self.store.put(
                _agent_resource_path("docs/HIA_AGENT_ARM64_OBJECT_V1.md").read_bytes(), "discovery")
        if self._hosted_scalar_proof():
            self.resources["hosted_arm64_object_proof_guide"] = self.store.put(
                _agent_resource_path("docs/HIA_AGENT_ARM64_OBJECT_PROOF_V1.md").read_bytes(), "discovery")
        if self.hosted_scalar is not None and self.hosted_scalar.owner_profile is not None:
            self.resources["native_arm64_owner_guide"] = self.store.put(
                _agent_resource_path("docs/HIA_ARM64_NATIVE_SCALAR_LOWERING.md").read_bytes(), "discovery")
        if self.typed_workspace is not None:
            self.resources["typed_workspace_elf_guide"] = self.store.put(
                _agent_resource_path("docs/HIA_AGENT_TYPED_WORKSPACE_ELF_V1.md").read_bytes(), "discovery")
        from .hia_agent_macro_discovery import macro_policy_guidance
        self.resources["macro_policy"] = self.store.json(macro_policy_guidance(self.identities), "discovery")
        if self.complete_pipeline_source is not None:
            examples = self._examples("hepta.hia.program.v8")
            del examples["assembly"]
            examples["workload"] = {"schema": "hepta.hia.agent.compile-only-workload.v1", "entry": "identity"}
            examples["objective"]["required_claims"] = ["core_admission"]
            examples["objective"]["require_net_benefit"] = False
            examples["candidate_import_format"] = "core-json"
            examples["target_executed"] = False
        elif self.typed_workspace is not None:
            from .hia_typed_workspace_agent import discovery_examples
            examples = discovery_examples()
        elif self.scalar_call_execution is not None:
            from .hia_agent_scalar_call_service import discovery_examples
            examples = discovery_examples()
        else:
            examples = self._examples("hepta.hia.program.v8" if self.producer is not None or
                                      self.hosted_scalar is not None else "hepta.hia.program.v6")
        if self.hosted_scalar is not None:
            examples["objective"]["required_claims"] = ["core_admission"]
        if self._checked_execution():
            examples["objective"] = release_objective()
        self.resources["examples"] = self.store.json(examples, "discovery")
        self.resources["verification_examples"] = self.store.json(self._verification_examples(), "discovery")
        self.resources["diagnostics"] = self.store.json({"schema": "hepta.hia.agent.diagnostics.v1",
            "phases": ["admission", "context", "verification", "codegen", "execution", "adoption"],
            "codes": {"E_HIA_SCHEMA": "repair the named input field", "E_HIA_CONTEXT_STALE": "rediscover installed source and create a new context",
                "E_HIA_REQUEST_CONFLICT": "same key belongs to different arguments", "E_HIA_REQUEST_UNKNOWN": "observe the original runtime job; never relaunch",
                "E_HIA_ARTIFACT_IDENTITY": "use the complete issued reference", "E_HIA_MACHINE_PLAN": "read plan_schema and supply only checked Core-bound machine choices",
                "E_HIA_CLAIM_REQUIRED": "requested acceptance proof has no exact qualifying retained receipt",
                "E_HIA_COMPLETE_PIPELINE_PROFILE": "read issued backend and examples; only primitive-v8 Core, Core admission and complete-pipeline object delivery are available",
                "E_HIA_PROFILE": ("use the issued complete pipeline source profile; no Agent manifest or local root is accepted" if self.complete_pipeline_source is not None else
                                  "use the issued Typed workspace profile and read typed_workspace_elf_guide; component profile strings are not backend references"
                                  if self.typed_workspace is not None else
                                  "use only an issued backend profile; typed_scalar_modules_guide describes a separate source-tree component, not an available Agent backend"),
                "E_HIA_TYPED_WORKSPACE_PROFILE": "read the selected profile; only a compile-only workspace context, retained canonical Core admission and unexecuted ELF delivery are available",
                "E_HIA_PROOF_SCOPE": "rerun verification with a fresh request key; proof scope or retained checker conclusion is missing or differs",
                "E_HIA_GENERATION_STALE": "inspect current slot through the authorized consumer; use a fresh conditional request"}}, "discovery")
        cold_start = ["read tool_catalog for complete inputSchema/outputSchema; its exact bytes hash to catalog_sha256",
            "read verification_examples for request shapes; replace every unissued example reference with the indicated actual result",
            "read assembly_grammar/core_language and an exact opcode catalog",
            "retain workload, objective and cost-policy JSON as artifacts", "freeze context using discovered profiles",
            "import or patch an explicit Core candidate", "verify requested claims for the exact subject"]
        if self.complete_pipeline_source is not None:
            cold_start = [
                "read the complete tool_catalog, issued profiles and examples; the operator alone chooses source export, pipeline and cold originals",
                "retain primitive-v8 Core JSON and compile-only-workload.v1 naming one scalar export",
                "freeze baseline_program=null, artifact_bytes/Core-admission objective and explicit costs",
                "import core-json; the service retains original Core, closed workspace, source context and complete source/cold/manifest/executable originals",
                "verify only core_admission; this does not execute the pipeline or prove machine refinement",
                "emit a canonical object through build_core_pipeline_object; retain both original core.o and workspace.receipt.json",
                "the outer receipt preserves inner limitations and actual capture metadata; inner stderr bodies are not fabricated",
                "replay checks complete retained originals and fresh selection without recompiling",
                "evaluate, adopt, rollback, slots, lowering inspection and generated-object execution remain unavailable"]
        elif self.typed_workspace is not None:
            cold_start = [
                "read tool_catalog and typed_workspace_elf_guide; use only the issued compiler/target/backend/lowering/validation references",
                "read examples; retain the original core-workspace.v1 or declared module-workspace.v1 bytes as an input artifact",
                "retain compile-only-workload.v1 with a public zero-argument scalar function entry; workspace.entry names its module",
                "retain an artifact_bytes/Core-admission objective and explicit cost policy; unknown external costs remain null",
                "freeze a compile-only context with baseline_program=null; no cases, fake execution baseline or target execution is involved",
                "import the matching core-workspace-json.v1 or module-workspace-json.v1 format; the candidate is canonical Core plus separately retained service-issued workspace/entry/graph/installation metadata",
                "module-workspace-json.v1 checks declared contracts through that same graph; retain the original wrapper separately from its deterministic legacy projection",
                "verify only Core admission with subject.kind=core and base_program=null; this is not Typed machine refinement or an extension of the old v1-v7 proof profile",
                "emit output_kind=executable with canonical lowering and its exact Core receipt; keep all original module source/packet/object files, raw build.json and final ELF",
                "completed emit replay checks original content and current three-owner binding without reissuing object or linker entries",
                "evaluation, adoption, rollback, slot invocation, arbitrary object inputs and ELF execution are refused"]
        elif self.hosted_scalar is not None:
            if self.hosted_scalar.owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES:
                cold_start += [
                    "read native_arm64_owner_guide and retain all six selected native identities and their common compiler SHA256",
                    "raw Core artifacts enter the editing depth-128 decoder gate and the Core depth-64 decode/canonicalize/detach/admission chain; retain the exact input reference and original completion observation",
                    "public dict/Program inputs, Agent envelopes, assembly and patch orchestration retain hosted responsibilities; six mapped images alone imply no entry",
                    "emit canonical objects through native packet construction after Core admission, whole-function lowering and container; keep the original raw intake and actual builder receipt",
                    "replay validates retained original observations against their raw/canonical bytes and the current selection; it does not reissue byte production or independent proof",
                    ("verify lowering_refinement only through the separately selected supplied-object proof profile"
                     if self._hosted_scalar_proof() else
                     "ARM machine refinement is unavailable without the separate proof profile"),
                    "no ARM target execution, evaluation, adoption or rollback is provided"]
            elif self.hosted_scalar.owner_profile == CORE_NATIVE_OWNER_PROFILE:
                cold_start += [
                    "read native_arm64_owner_guide and retain all three selected native owner identities and their common compiler SHA256",
                    "Core admission invokes the selected HIA Core owner for exact canonical input; it does not invoke lower_packet or wrap and does not prove machine code",
                    "emit a canonical object through the selected HIA Core, whole-function lowering and container owners; keep the actual input-bound Core observation and public builder receipt",
                    "durable replay preserves the original receipt and Core observation; retained Core may be revalidated, but byte owners and proof are not reissued",
                    ("verify lowering_refinement on the retained object through the separately selected ARM proof profile"
                     if self._hosted_scalar_proof() else
                     "ARM machine refinement is unavailable without the separate administrator proof profile"),
                    "the worker does not execute ARM target bytes; evaluation, adoption and rollback are unavailable"]
            elif self.hosted_scalar.owner_profile is not None:
                cold_start += ["read native_arm64_owner_guide and retain both selected native owner identities",
                    "Core-admission results identify the selected owner but do not invoke it or prove machine code",
                    "emit a canonical object through the two selected HIA owners; keep the actual public builder receipt",
                    ("verify lowering_refinement on the retained object through the separately selected ARM proof profile"
                     if self._hosted_scalar_proof() else
                     "ARM machine refinement is unavailable without the separate administrator proof profile"),
                    "the worker does not execute ARM target bytes; evaluation, adoption and rollback are unavailable"]
            else:
                cold_start += ["import the discovered finite primitive-v8 scalar Core example",
                    "verify Core admission only; ARM encoding, equivalence and machine refinement are unsupported",
                    "emit a canonical object for the administrator-selected target; retain exact object and build receipt",
                    "this worker does not link or execute the target object; evaluation, adoption and rollback are unavailable"]
        elif self._selfhost_leaf():
            cold_start += [
                "read selfhost_shared_guide and the separate scalar-leaf plan_schema",
                "retain one explicit v1 register plan for each exact primitive-v8 pure-u8 Core",
                "emit each shared image with codegen.kind=explicit_scalar_leaf and its issued plan artifact",
                "verify exact emitted native refinement; native HIA plan admission is separate from final-byte proof",
                ("evaluate/adopt only with qualifying evidence; each future lease repeats proof/load/RAX checks"
                 if self._selfhost_execution() else "delivery alone does not enable evaluate/adopt/lease execution"),
                "retain missing model/discovery costs as null; strict net-benefit policy still requires complete costs"]
        elif self.scalar_call_execution is not None:
            cold_start += ["read scalar_call_execution_guide and the issued explicit backend execution profile",
                "import finite nontrapping unsigned scalar-call Core; emit canonical shared images with immutable execution subjects",
                "if candidate Core differs, verify behavior_equivalence with the exact baseline and a Core subject through validation; workload agreement and machine refinement do not satisfy this obligation",
                "verify exact lowering_refinement through validation_scalar_calls; receipts do not authorize a future load",
                "evaluate both images within the original owner and aggregate budget; each child proves before loading and observes complete RX before/after calls",
                "adopt with exact retained evidence and expected generation/epoch; every future lease repeats fresh proof and observation"]
        elif self.producer is None:
            cold_start += ["emit using canonical lowering or a checked explicit machine plan",
                "verify actual encoding and, when admitted, independent native refinement",
                "evaluate baseline and candidate on the entire frozen workload",
                "adopt only with qualifying receipts and expected generation/epoch"]
        elif self._selfhost_execution():
            cold_start += ["read backend execution_profile and the separate execution selection in selfhost_shared_guide",
                "import a pure primitive-v8 u8 baseline, then freeze its comparison context and candidate",
                "emit both shared images and retain their complete issued execution subjects",
                "verify the frozen acceptance claims including exact native refinement when requested",
                "evaluate both images under the entire frozen workload; every load performs fresh proof and complete RX/full-RAX binding",
                "adopt only with qualifying evidence and expected generation/epoch; every future lease load proves afresh",
                "retain unknown costs as null; require_net_benefit=true still refuses without the complete economic ledger"]
        elif self._selfhost_shared():
            cold_start += ["import an explicit pure primitive-v8 u8-to-u8 straight-line Core candidate",
                "emit shared through the selected native compiler; publication requires fresh independent supplied-byte validation",
                "verify lowering_refinement on the exact retained object/final subject for a fresh scoped proof",
                "retain separate object and linked receipts; evaluation and adoption are unavailable in this profile"]
        else:
            schemas = "/".join(value.rsplit(".", 1)[-1] for value in
                               getattr(self.producer, "core_schemas", ("hepta.hia.program.v8",)))
            cold_start += ["import explicit primitive " + schemas + " Core with scalar exports; emit a canonical object",
                "verify encoding by rerunning the same operator-pinned producer",
                "retain the object and producer-bound build receipt; this profile does not support shared evaluation or adoption"]
        if self._selfhost_execution():
            cold_start += ["if candidate canonical Core differs, prove behavior_equivalence against the actual baseline before evaluate/adopt; the selected checked execution requires this even when omitted from the objective"]
        if self._checked_execution():
            cold_start += ["read checked_release and use checked_release_objective as hia_context.objective for the bounded release gate; its context manifest records acceptance_profile",
                "retain separate Core admission, exact baseline equivalence (including reflexivity), and exact native refinement receipts; a machine-plan preservation receipt cannot replace native refinement in this profile"]
        selfhost_delivery_only = self.producer is not None and not self._selfhost_execution()
        self.manifest = self.store.json({"schema": "hepta.hia.agent.manifest.v1",
            "status": "implemented_bounded_profiles", "catalog_sha256": self.catalog_sha256,
            "installation": self.identities, "profiles": self.profiles,
            "profile_manifests": self.profile_artifacts, "resources": self.resources,
            "selected_capabilities": selected_capabilities(registry=registry, bodies=bodies,
                profiles=self.profiles, profile_artifacts=self.profile_artifacts,
                target_execution_permitted=not (self.complete_pipeline_source is not None
                    or self.typed_workspace is not None or self.hosted_scalar is not None
                    or selfhost_delivery_only)),
            "cold_start": cold_start,
            "execution_authority": "administrator-installed runtime provider, never supplied context",
            "cold_start_learning_or_net_benefit_proved": False,
            "consumer_api": ("unexecuted complete-pipeline object and original receipt only; no execution or installation" if self.complete_pipeline_source is not None
                             else "unexecuted Typed ELF artifact only; no slot or execution consumer is enabled" if self.typed_workspace is not None
                             else "separate external object consumer; this profile offers no slot execution" if self.hosted_scalar is not None
                             else "unexecuted selfhost artifact only; no slot or execution consumer is enabled" if selfhost_delivery_only
                             else "hia_owned_slot and hia_owned_observe under the fixed operator scope" if self.linux_owned is not None
                             else "HIAAgentService.acquire_slot/invoke_lease/release_slot"),
            "initial_slot": ("unavailable in the complete pipeline source object profile" if self.complete_pipeline_source is not None
                             else "unavailable in the compile-only Typed workspace profile" if self.typed_workspace is not None
                             else "unavailable in the hosted ARM64 object profile" if self.hosted_scalar is not None
                              else "unavailable in the selected selfhost delivery profile" if selfhost_delivery_only
                             else "expected 0/0 retains the evaluation baseline at generation 0; candidate starts generation 1"),
            "unknown_external_costs": "null and incomplete, never inferred as zero"}, "discovery")

    @staticmethod
    def _examples(schema="hepta.hia.program.v6"):
        from .hia_agent_assembly import assemble_program, render_assembly
        params = [{"name": "value", "type": "u8"}]
        document = {"schema": schema, "module": "discovery_identity",
            "functions": [{"name": "identity", "params": params, "returns": ["u8"], "effects": [],
                "entry": "entry", "blocks": [{"id": "entry", "params": params, "ops": [],
                    "term": {"op": "ret", "values": ["value"]}}]}]}
        program = verify_program(document)
        assembly = render_assembly(program)
        if assemble_program(assembly).sha256 != program.sha256:
            raise RuntimeError("discovery example does not round-trip")
        return {"schema": "hepta.hia.agent.examples.v1", "core": program.as_dict(),
                "assembly": assembly, "wrong_reference": "Returning an undefined value fails whole-program admission.",
                "workload": {"schema": "hepta.hia.agent.workload.v1", "cases": [
                    {"function": "identity", "arguments": [23], "expected": {"status": "returned", "values": [23]}}],
                    "warmup_iterations": 0, "repetitions": 1},
                "objective": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                    "required_claims": ["core_admission", "encoding_check"], "allow_unchanged": True,
                    "min_improvement_ratio": 0.0},
                "cost_policy": {"schema": "hepta.hia.agent.cost-policy.v1", "external_costs": {
                    "model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
                    "external_costs_complete": False, "expected_invocations": "0"}}

    def _verification_examples(self):
        def artifact(name):
            return {"id": "unissued-example-" + name, "sha256": "0" * 64,
                    "uri": "hia://artifacts/unissued-example-" + name}

        common = {"catalog_sha256": self.catalog_sha256,
            "context": {"id": "unissued-example-context", "sha256": "0" * 64},
            "candidate": artifact("candidate"), "base_program": None,
            "validation_profile": self.profiles["validation"]}
        bindings = {"/request_key": "a unique key for this request; retain it for accepted/unknown recovery",
            "/context": "hia_context.result.context",
            "/candidate": "hia_candidate.result.candidate for the candidate being checked"}
        if self.complete_pipeline_source is not None:
            arguments = {**common, "request_key": "replace-example-pipeline-core-request-key",
                          "subject": {"kind": "core"}, "claims": ["core_admission"]}
            validate(arguments, self.tools["hia_verify"]["inputSchema"], "verification_examples.pipeline_core")
            return {"schema": "hepta.hia.agent.verification-request-examples.v1", "tool": "hia_verify",
                "input_schema_resource": self.resources["tool_catalog"],
                "example_references_issued": False, "execution_authority_granted": False,
                "instructions": "Replace references with actual issued complete-pipeline context and candidate results.",
                "examples": {"pipeline_core": {"arguments": arguments, "bindings": bindings,
                    "scope": "Whole-Core admission and closed workspace framing; no native entry or machine-refinement proof."}}}
        if self.typed_workspace is not None:
            arguments = {**common, "request_key": "replace-example-typed-core-request-key",
                         "subject": {"kind": "core"}, "claims": ["core_admission"]}
            validate(arguments, self.tools["hia_verify"]["inputSchema"], "verification_examples.typed_core")
            return {"schema": "hepta.hia.agent.verification-request-examples.v1", "tool": "hia_verify",
                "input_schema_resource": self.resources["tool_catalog"],
                "example_references_issued": False, "execution_authority_granted": False,
                "instructions": "Replace the unissued context and candidate references with actual Typed workspace results. No encoding, equivalence or machine-refinement claim is offered.",
                "examples": {"typed_core": {"arguments": arguments, "bindings": bindings,
                    "scope": "Fresh graph/Core admission of the original workspace and exact canonical candidate; no object/linker execution or Typed machine-code proof."}}}
        examples = {
            "canonical_lowering": {
                "arguments": {**common, "request_key": "replace-example-canonical-request-key",
                    "subject": {"kind": "canonical_lowering", "backend_profile": self.profiles["backend"],
                                "lowering_profile": self.profiles["lowering"]},
                    "claims": ["core_admission", "lowering_refinement"]},
                "bindings": dict(bindings),
                "scope": "A valid request shape; canonical whole-Core lowering refinement is unsupported in the current validation profile."},
            "core_equivalence": {
                "arguments": {**common, "request_key": "replace-example-equivalence-request-key",
                    "base_program": artifact("baseline"), "subject": {"kind": "core"},
                    "claims": ["core_admission", "behavior_equivalence"]},
                "bindings": {**bindings, "/base_program": "hia_candidate.result.candidate for the baseline"},
                "scope": "Behavior equivalence requires the exact non-null baseline; Core admission alone does not prove equivalence."},
            "emitted_native": {
                "arguments": {**common, "request_key": "replace-example-native-request-key",
                    "subject": {"kind": "native_artifact", "backend_profile": self.profiles["backend"],
                                "native_artifact": artifact("native"), "build_receipt": artifact("build-receipt")},
                    "claims": ["encoding_check", "lowering_refinement"]},
                "bindings": {**bindings, "/subject/native_artifact": "hia_emit.result.native_artifact",
                    "/subject/build_receipt": "hia_emit.result.build_receipt from that same candidate/context build"},
                "scope": "Encoding rederivation and independent native refinement are distinct checks; the latter requires the discovered shared-only Safe Core profile."},
        }
        if self.scalar_call_execution is not None:
            examples = {
                "core_admission": {"arguments": {**common, "request_key": "replace-example-call-core-key",
                    "subject": {"kind": "core"}, "claims": ["core_admission"]},
                    "bindings": dict(bindings), "scope": "Original Core admission; no machine claim."},
                "core_equivalence": {"arguments": {**common,
                    "request_key": "replace-example-call-equivalence-key",
                    "base_program": artifact("baseline"), "subject": {"kind": "core"},
                    "claims": ["core_admission", "behavior_equivalence"]},
                    "bindings": {**bindings, "/base_program": "hia_candidate.result.candidate for the actual evaluation baseline"},
                    "scope": "Changed scalar-call Core requires this separate all-input baseline relation before evaluation or adoption; the exact same Core uses reflexivity. Native refinement remains a distinct obligation."},
                "scalar_call_refinement": {"arguments": {**common, "request_key": "replace-example-call-proof-key",
                    "validation_profile": self.profiles["validation_scalar_calls"],
                    "subject": {"kind": "native_artifact", "backend_profile": self.profiles["backend"],
                        "native_artifact": artifact("native"), "build_receipt": artifact("build-receipt")},
                    "claims": ["lowering_refinement"]},
                    "bindings": {**bindings, "/subject/native_artifact": "hia_emit.result.native_artifact",
                        "/subject/build_receipt": "hia_emit.result.build_receipt from the same build"},
                    "scope": "Fresh supplied-byte scalar-call model check. Evaluation and each future lease still repeat proof and whole RX observation in their owned child."}}
        elif self.hosted_scalar is not None:
            examples = {"core_admission": {
                "arguments": {**common, "request_key": "replace-example-core-admission-request-key",
                    "subject": {"kind": "core"}, "claims": ["core_admission"]},
                "bindings": dict(bindings),
                "scope": "Admission of the finite Core only. ARM encoding, equivalence and machine refinement requests are refused."}}
            if self._hosted_scalar_proof():
                examples["core_admission"]["scope"] = "Admission of the exact finite Core; no native claim."
                examples["supplied_arm64_object"] = {
                    "arguments": {**common, "request_key": "replace-example-arm64-object-proof-request-key",
                        "subject": {"kind": "native_artifact", "backend_profile": self.profiles["backend"],
                            "native_artifact": artifact("native"), "build_receipt": artifact("build-receipt")},
                        "claims": ["lowering_refinement"]},
                    "bindings": {**bindings, "/subject/native_artifact": "hia_emit.result.native_artifact",
                        "/subject/build_receipt": "hia_emit.result.build_receipt for the same candidate/context/target"},
                    "scope": "Explicit opt-in only: independent supplied scalar object model through an owned installed CLI. Encoding, behavior, final/loaded bytes and execution remain unsupported."}
        elif self.producer is not None and not self._scalar_delivery():
            examples["emitted_native"]["arguments"]["claims"] = ["encoding_check"]
            examples["emitted_native"]["scope"] = "Rerun the same operator-pinned selfhost producer and compare the complete object. Independent shared-image refinement is unsupported by this object-only profile."
        elif self._selfhost_execution():
            examples["emitted_native"]["scope"] = "Encoding rederivation and a fresh independent pure-u8 selfhost supplied-byte proof are distinct. The separately selected execution profile requires fresh same-child proof and live-byte binding on every load; this verification example alone grants no execution authority."
        elif self._scalar_delivery():
            examples["emitted_native"]["scope"] = "Encoding rederivation and a fresh independent pure-u8 selfhost supplied-byte proof are distinct. Evaluation and adoption remain unavailable."
        if "validation_word64" in self.profiles:
            examples["word64_refinement"] = {
                "arguments": {**common, "request_key": "replace-example-word64-proof-key",
                    "validation_profile": self.profiles["validation_word64"],
                    "subject": {"kind": "native_artifact", "backend_profile": self.profiles["backend"],
                        "native_artifact": artifact("native"), "build_receipt": artifact("build-receipt")},
                    "claims": ["lowering_refinement"]},
                "bindings": {**bindings, "/subject/native_artifact": "hia_emit.result.native_artifact",
                    "/subject/build_receipt": "hia_emit.result.build_receipt from the same frozen context"},
                "scope": "Explicit primitive-v9 profile3: exact object/final shared ELF and frozen workload foreign origin. The original caller assumptions, ordinary evaluation/ownership gates and absence of receipt execution authority remain."}
        if "validation_word64_calls" in self.profiles:
            examples["word64_call_refinement"] = {
                "arguments": {**common, "request_key": "replace-example-word64-call-proof-key",
                    "validation_profile": self.profiles["validation_word64_calls"],
                    "subject": {"kind": "native_artifact", "backend_profile": self.profiles["backend"],
                        "native_artifact": artifact("native"), "build_receipt": artifact("build-receipt")},
                    "claims": ["lowering_refinement"]},
                "bindings": {**bindings, "/subject/native_artifact": "hia_emit.result.native_artifact",
                    "/subject/build_receipt": "hia_emit.result.build_receipt from the same frozen context"},
                "scope": "Explicit bounded primitive-v9 borrowed-word64 call DAG; exact complete Core, foreign entry, signatures/effects and ELF-decoded function ranges. The single-function and default profiles remain distinct."}
        for name, example in examples.items():
            validate(example["arguments"], self.tools["hia_verify"]["inputSchema"],
                     "verification_examples." + name)
        return {"schema": "hepta.hia.agent.verification-request-examples.v1", "tool": "hia_verify",
            "input_schema_resource": self.resources["tool_catalog"],
            "example_references_issued": False, "execution_authority_granted": False,
            "instructions": "These are schema-valid request templates, not issued context/artifact references or proof results. Replace every JSON-pointer binding with the complete actual value. Validate with the discovered tool_catalog; never weaken oneOf/allOf or infer an execution permission from schema validity.",
            "examples": examples}

    def _error(self, request_id, exc):
        code = getattr(exc, "code", "E_HIA_REJECTED")
        if type(code) is not str:
            code = "E_HIA_REJECTED"
        details = getattr(exc, "details_artifact", None)
        if getattr(exc, "pending_slot_snapshot", None) is not None:
            # A failed CAS rolls back its effect transaction first. Publish the
            # diagnostic afterwards so its issued reference remains readable.
            details = self.store.json(exc.pending_slot_snapshot, "slot-snapshot")
        elif getattr(exc, "pending_assembly_diagnostic", None) is not None:
            # Publish after the failed candidate transaction rolls back. The
            # existing details reference is readable and durably replayable.
            from .hia_diagnostics import publish_assembly_rejection
            details = publish_assembly_rejection(self.store, exc.pending_assembly_diagnostic)
        elif getattr(exc, "pending_core_diagnostic", None) is not None:
            from .hia_diagnostics import publish_assembly_rejection
            details = publish_assembly_rejection(self.store, exc.pending_core_diagnostic)
        return {"contract_version": VERSION, "request_id": request_id, "status": "rejected",
            "error": {"code": code[:128], "phase": getattr(exc, "phase", "admission"),
                "message": str(exc)[:4096] or type(exc).__name__,
                "retry_action": getattr(exc, "retry_action", "correct_input"),
                "details_artifact": details}}

    def call(self, tool, arguments):
        from .hia_linux_owned_scope import selected_linux_owned_execution
        try:
            selected_owned = selected_linux_owned_execution()
            if selected_owned is not self.linux_owned:
                reject("E_HIA_OWNED_PROFILE", "owned scope differs from this service")
            if selected_owned is not None:
                selected_owned.authorize(tool)
        except ValueError as error:
            return self._error("unadmitted-" + uuid.uuid4().hex, error)
        if self._macos is not None:
            return self._macos.call(tool, arguments)
        from .hia_compiler_producer import selected_compiler_producer
        if (selected_compiler_producer() is not self.producer or
                selected_hosted_scalar_producer() is not self.hosted_scalar or
                selected_typed_workspace_producer() is not self.typed_workspace or
                selected_complete_pipeline_producer() is not self.complete_pipeline_source):
            return self._error("unadmitted-" + uuid.uuid4().hex,
                AgentRejected("E_HIA_PROFILE", "compiler producer scope differs from this service"))
        if self.producer is not None and getattr(self.producer, "native_core_admission", False):
            try:
                self.producer.check_selection()
            except ValueError as error:
                return self._error("unadmitted-" + uuid.uuid4().hex, error)
        if self.hosted_scalar is not None:
            try:
                self.hosted_scalar.check_selection()
            except ValueError as error:
                return self._error("unadmitted-" + uuid.uuid4().hex, error)
        if self.typed_workspace is not None:
            try:
                self.typed_workspace.check_selection()
            except ValueError as error:
                return self._error("unadmitted-" + uuid.uuid4().hex, error)
        if self.complete_pipeline_source is not None:
            try:
                self.complete_pipeline_source.check_selection()
            except ValueError as error:
                return self._error("unadmitted-" + uuid.uuid4().hex, error)
        selected = os.environ.get('HEPTA_HIA_AGENT_JOURNAL_MANIFEST')
        if selected:
            from .hia_agent_journal_native import call_with_native_journal
            return call_with_native_journal(self, tool, arguments, selected)
        return self._reference_call(tool, arguments)

    def _reference_call(self, tool, arguments):
        started = time.monotonic_ns()
        request_id = "unadmitted-" + uuid.uuid4().hex
        key, reserved, context_id, response = None, False, None, None
        try:
            # Snapshot before inspecting any mutable producer dictionaries.
            arguments = decode_data(wire(arguments))
            request_digest = digest(self._journal_request_binding(tool, arguments))
            request_id = "r-" + request_digest
            if tool == "hia_resource_read":
                keys(arguments, ("uri",), ("max_bytes",), "resource read")
                arguments = {"catalog_sha256": self.catalog_sha256,
                    "artifact": self.store.resolve_uri(arguments["uri"]),
                    "max_bytes": arguments.get("max_bytes", 65536)}
                tool = "hia_read"
            if tool not in self.tools:
                reject("E_HIA_TOOL", "unknown HIA tool")
            # A syntactically valid key is claimed even when later validation
            # rejects the request. Changed retry arguments cannot reuse it.
            observation = (tool == "hia_describe" and type(arguments) is dict
                           and "observation_key" in arguments)
            candidate_field = "observation_key" if observation else "request_key"
            candidate_key = arguments.get(candidate_field) if type(arguments) is dict else None
            if type(candidate_key) is str and 1 <= len(candidate_key) <= 192:
                key = digest({"tool": tool,
                              "observation_key" if observation else "key": candidate_key})
                with self.store.transaction():
                    previous = self.store.db.execute("SELECT * FROM requests WHERE key=?", (key,)).fetchone()
                    if previous is not None:
                        if previous["digest"] != request_digest:
                            reject("E_HIA_REQUEST_CONFLICT", "request key is already bound to different arguments")
                        if previous["state"] == "completed":
                            cached = decode_data(previous["response"])
                            self._check_journal_replay_identity()
                            if tool == "hia_verify" and cached.get("status") == "completed":
                                self._replay_verification(cached, arguments)
                            if (self._module_object_only() and tool == "hia_emit"
                                    and cached.get("status") == "completed"):
                                result = cached["result"]
                                if (result.get("candidate") != arguments.get("candidate")
                                        or result.get("backend_profile") != self.profiles["backend"]
                                        or result.get("target_profile") != self.profiles["target"]
                                        or result.get("codegen_backend") != self.producer.codegen_backend):
                                    reject("E_HIA_RECEIPT_BINDING", "cached object differs from the current v9 module producer")
                                retained = self._build_inputs(result["build_receipt"],
                                    arguments["context"], result["native_artifact"])[0]
                                if (retained["codegen"] != arguments["codegen"]
                                        or retained["output_kind"] != arguments["output_kind"]
                                        or retained["verification_receipts"] != arguments["verification_receipts"]):
                                    reject("E_HIA_RECEIPT_BINDING", "cached current-module object differs from its original request")
                            if (self.hosted_scalar is not None and tool == "hia_emit"
                                    and cached.get("status") == "completed"):
                                result = cached["result"]
                                if (result.get("candidate") != arguments.get("candidate") or
                                        result.get("backend_profile") != self.profiles["backend"] or
                                        result.get("target_profile") != self.profiles["target"] or
                                        result.get("codegen_backend") != self.hosted_scalar.codegen_backend or
                                        not self._hosted_scalar_fields_match(result)):
                                    reject("E_HIA_RECEIPT_BINDING", "cached object differs from the selected hosted producer")
                                self._build_inputs(result["build_receipt"], arguments["context"], result["native_artifact"])
                            if (self.complete_pipeline_source is not None and cached.get("status") == "completed"):
                                from .hia_complete_pipeline_agent import replay
                                replay(self, tool, cached["result"], arguments)
                            if (self.typed_workspace is not None and cached.get("status") == "completed"):
                                from .hia_typed_workspace_agent import (
                                    candidate_inputs, read_build, selection_fields,
                                )
                                result = cached["result"]
                                if tool == "hia_candidate":
                                    retained = candidate_inputs(self, result["candidate"],
                                        arguments["context"], fresh_admission=False)
                                    if (arguments["change"]["kind"] != "import"
                                            or arguments["change"].get("format") != retained["input_format"]
                                            or retained["source_artifact"] != arguments["change"]["source"]):
                                        reject("E_HIA_RECEIPT_BINDING", "cached Typed candidate differs from its original workspace")
                                elif tool == "hia_emit":
                                    if (result.get("candidate") != arguments["candidate"]
                                            or result.get("backend_profile") != self.profiles["backend"]
                                            or result.get("target_profile") != self.profiles["target"]
                                            or result.get("codegen_backend") != self.typed_workspace.codegen_backend
                                            or any(result.get(name) != value for name, value in selection_fields(self).items())):
                                        reject("E_HIA_RECEIPT_BINDING", "cached Typed ELF differs from the selected producer")
                                    retained = read_build(self, result["build_receipt"], arguments["context"],
                                        result["native_artifact"], arguments["candidate"])[0]
                                    if (retained["codegen"] != arguments["codegen"]
                                            or retained["output_kind"] != arguments["output_kind"]
                                            or retained["verification_receipts"] != arguments["verification_receipts"]):
                                        reject("E_HIA_RECEIPT_BINDING", "cached Typed build differs from the original request")
                            return cached
                        reject("E_HIA_REQUEST_UNKNOWN", "original request has durable intent but no confirmed terminal result",
                               retry_action="observe_original")
                    self.store.db.execute("INSERT INTO requests VALUES (?,?,?,?,?,?)",
                        (key, request_digest, tool, "running", None, str(time.time_ns())))
                    reserved = True
            validate(arguments, self.tools[tool]["inputSchema"])
            if tool != "hia_describe" and arguments["catalog_sha256"] != self.catalog_sha256:
                reject("E_HIA_CATALOG_STALE", "tool catalog digest differs from installed catalog")
            if self._installation_identity() != self.identities:
                reject("E_HIA_IMPLEMENTATION_STALE", "installed implementation changed during this service session")
            if tool == "hia_candidate" and arguments["change"]["kind"] == "migrate":
                from .hia_core_upgrade import require_hosted_migration, select_migration
                if any(selection is not None for selection in (
                        self.producer, self.hosted_scalar, self.typed_workspace,
                        self.complete_pipeline_source, self.scalar_call_execution)):
                    reject("E_HIA_MIGRATION_PROFILE", "selected producer/execution mode does not implement migration")
                require_hosted_migration()
                change = arguments["change"]
                select_migration(adapter=change["adapter"], target_core_schema=change["target_core_schema"],
                                 legacy_profile=change.get("legacy_profile"))
            if "context" in arguments:
                context = self._context(arguments["context"])
                context_id = arguments["context"]["id"]
                if tool not in {"hia_inspect", "hia_rollback"}:
                    self._budget(context, candidate=tool == "hia_candidate")
            # Slot effect and exact response journal commit together. A crash
            # cannot leave a changed slot with a replayable uncommitted result.
            if tool in {"hia_adopt", "hia_rollback"}:
                with self.store.transaction():
                    result = getattr(self, "_" + tool)(arguments)
                    response = {"contract_version": VERSION, "request_id": request_id,
                                "status": "completed", "result": result}
                    validate(response, self.tools[tool]["outputSchema"], "result")
                    if reserved:
                        self.store.db.execute("UPDATE requests SET state='completed',response=? WHERE key=?",
                                              (wire(response).decode(), key))
                        reserved = False
            else:
                result = getattr(self, "_" + tool)(arguments)
                response = {"contract_version": VERSION, "request_id": request_id,
                            "status": "completed", "result": result}
                validate(response, self.tools[tool]["outputSchema"], "result")
        except (ValueError, TypeError, OSError, OverflowError, RecursionError, sqlite3.Error) as exc:
            response = self._error(request_id, exc)
        finally:
            if response is not None:
                # Preserve every attempted request, including malformed, slower,
                # timed-out and rejected candidates; exact replay costs no effect.
                self.store.db.execute("INSERT INTO costs (context_id,tool,request_id,wall_ns,status,details) VALUES (?,?,?,?,?,?)",
                    (context_id, str(tool), request_id, str(time.monotonic_ns() - started), response["status"],
                     wire({"error": response.get("error"), "replayed": False}).decode()))
                if reserved:
                    self.store.db.execute("UPDATE requests SET state='completed',response=? WHERE key=?",
                                          (wire(response).decode(), key))
        return response

    def _profile(self, ref, name):
        return self.store.check_profile(ref, self.profiles[name])

    def _word64_profile_selection(self, ref):
        """Select only a complete issued reference, never a Core or ELF shape."""
        for name in ("validation_word64", "validation_word64_calls"):
            if name in self.profiles and ref == self.profiles[name]:
                return name
        return None

    def _validation_profile(self, ref):
        """Select one issued profile; the original default remains unchanged."""
        if "validation_scalar_calls" in self.profiles and ref == self.profiles["validation_scalar_calls"]:
            self._profile(ref, "validation_scalar_calls")
            return True
        word64 = self._word64_profile_selection(ref)
        if word64 is not None:
            self._profile(ref, word64)
            return False
        self._profile(ref, "validation")
        return False

    def _program(self, ref, *, with_intake=False, context=None):
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import candidate_inputs
            info = candidate_inputs(self, ref, context, fresh_admission=False)
            return (info["program"], None, info["canonical"]) if with_intake else info["program"]
        if self.typed_workspace is not None:
            from .hia_typed_workspace_agent import candidate_inputs
            info = candidate_inputs(self, ref, context, fresh_admission=True)
            return (info["program"], None, info["canonical"]) if with_intake else info["program"]
        data, _ = self.store.get(ref)
        program, observation = _admit_raw_core_artifact(data, ref, "agent_program")
        return (program, observation, data) if with_intake else program

    def _module_json_intake(self):
        return self.producer is not None and getattr(self.producer, "native_core_json_intake", False) is True

    @contextmanager
    def _admitted_program_reader(self, ref, program, raw, observation, identity):
        """Reuse this request's completed private intake only within this call.

        VerifiedProgram retains two byte strings, not a mutable nested Core.
        Its public constructor is not authority: every reuse binds both byte
        fields to this freshly completed intake and rechecks the original wire,
        selected producer, and all three current owners. No reader is retained
        on the service or survives the nested receipt-consumption operation.
        """
        from .hia_compiler_producer import selected_compiler_producer
        from .hia_module_core_json_intake import selected_owner
        from .hia_program import VerifiedProgram
        import threading

        producer, owner, ref_bytes, original_raw, canonical, structured, observation_bytes = identity
        if (not self._module_json_intake() or self.producer is not producer
                or owner is None or selected_owner() is not owner or owner.producer is not producer
                or producer.json_owner is not owner or selected_compiler_producer() is not producer
                or type(program) is not VerifiedProgram or type(raw) is not bytes
                or type(canonical) is not bytes or structured is not None):
            reject("E_HIA_RECEIPT_BINDING", "request-local Core intake has no selected private owner", "verification")
        expected_ref = dict(ref)
        process_thread = (os.getpid(), threading.get_ident())
        active = True

        def read(candidate):
            if (not active or process_thread != (os.getpid(), threading.get_ident())
                    or self.producer is not producer or selected_compiler_producer() is not producer
                    or selected_owner() is not owner or producer.json_owner is not owner):
                reject("E_HIA_RECEIPT_BINDING", "request-local Core intake left its original owner scope", "verification")
            if candidate != expected_ref:
                # Preserve the original refusal path for a receipt naming a
                # different candidate; that input never reuses this admission.
                return self._program(candidate)
            if (wire(expected_ref) != ref_bytes or raw != original_raw
                    or type(program.canonical_bytes) is not bytes or program.canonical_bytes != canonical
                    or program.structured_bytes is not structured or wire(observation) != observation_bytes):
                reject("E_HIA_RECEIPT_BINDING", "request-local Core intake changed after admission", "verification")
            current, _ = self.store.get(expected_ref)
            if current != raw:
                reject("E_HIA_RECEIPT_BINDING", "request-local Core wire changed after admission", "verification")
            self._check_raw_intake(observation, raw, program, expected_ref)
            if selected_owner() is not owner or self.producer is not producer:
                reject("E_HIA_RECEIPT_BINDING", "request-local Core owner changed during validation", "verification")
            return program

        try:
            yield read
            read(expected_ref)
        finally:
            active = False

    def _check_raw_intake(self, observation, raw, program, ref):
        if self._module_json_intake():
            self.producer.check_raw_core_intake(observation, raw, program, ref)
        elif self.hosted_scalar is not None:
            self.hosted_scalar.check_raw_core_intake(observation, raw, program, ref)
        elif observation is not None:
            reject("E_HIA_RECEIPT_BINDING", "raw Core intake belongs to an unselected producer")

    def _raw_intake_fields(self, observation, raw, program, ref):
        if self._module_json_intake():
            self._check_raw_intake(observation, raw, program, ref)
            return {"raw_core_intake_observation": observation}
        if self.hosted_scalar is None or self.hosted_scalar.owner_profile not in JSON_CORE_NATIVE_OWNER_PROFILES:
            if observation is not None:
                reject("E_HIA_RECEIPT_BINDING", "raw Core intake belongs to an unselected producer")
            return {}
        self._check_raw_intake(observation, raw, program, ref)
        return {"raw_core_intake_observation": observation}

    def _raw_intake_budget(self, context):
        if (self._module_json_intake() or self.complete_pipeline_source is not None or self.typed_workspace is not None or self.hosted_scalar is not None
                and self.hosted_scalar.owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES):
            self._budget(context)


    def _context(self, ref):
        keys(ref, ("id", "sha256"), label="context reference")
        row = self.store.db.execute("SELECT * FROM contexts WHERE id=?", (ref["id"],)).fetchone()
        if row is None or row["sha256"] != ref["sha256"]:
            reject("E_HIA_CONTEXT_IDENTITY", "context is not a retained server record", "context")
        context, _ = self.store.get_json(decode_data(row["artifact"]), kind="context")
        if context["installation"] != self.identities or context["catalog_sha256"] != self.catalog_sha256:
            reject("E_HIA_CONTEXT_STALE", "context binds a different installed implementation", "context")
        for name in ("compiler", "target"):
            self._profile(context[name + "_profile"], name)
        pipeline = context.get("complete_pipeline_source_profile")
        if ((self.complete_pipeline_source is None and pipeline is not None)
                or self.complete_pipeline_source is not None and pipeline != COMPLETE_PIPELINE_SOURCE_PROFILE):
            reject("E_HIA_CONTEXT_STALE", "context complete pipeline selection differs", "context")
        typed = context.get("typed_scalar_workspace_profile")
        if ((self.typed_workspace is None and typed is not None)
                or self.typed_workspace is not None and typed != TYPED_WORKSPACE_PROFILE):
            reject("E_HIA_CONTEXT_STALE", "context Typed selection differs from the current service", "context")
        release = context.get("acceptance_profile")
        if release is not None:
            from .hia_assurance_profile import has_release_claims
            objective, _ = self.store.get_json(context["objective"])
            if (not self._checked_execution() or release != self.profiles["checked_release"]
                    or not has_release_claims(objective)):
                reject("E_HIA_CONTEXT_STALE", "context checked release selection differs", "context")
        context["ref"] = ref
        return context

    def _budget(self, context, *, candidate=False):
        row = self.store.db.execute("SELECT * FROM contexts WHERE id=?", (context["ref"]["id"],)).fetchone()
        limits = context["budget"]
        if time.time_ns() - int(row["created_ns"]) > limits["max_total_wall_ms"] * 1_000_000:
            reject("E_HIA_BUDGET", "context total wall budget has expired", "context")
        if candidate:
            self._consume_attempt(context)

    def _consume_attempt(self, context):
        if self._candidate_budget is not None:
            return self._candidate_budget.consume(context['ref']['id'], context['budget']['max_candidates'])
        return self._reference_consume_attempt(context)

    def _reference_consume_attempt(self, context):
        changed = self.store.db.execute("UPDATE contexts SET attempts=attempts+1 WHERE id=? AND attempts<?",
            (context["ref"]["id"], context['budget']['max_candidates'])).rowcount
        if changed != 1:
            reject("E_HIA_BUDGET", "candidate attempt budget exhausted", "context")

    def _remaining_ms(self, context):
        row = self.store.db.execute("SELECT created_ns FROM contexts WHERE id=?", (context["ref"]["id"],)).fetchone()
        deadline = int(row["created_ns"]) + context["budget"]["max_total_wall_ms"] * 1_000_000
        return max(0, (deadline - time.time_ns()) // 1_000_000)

    def _hia_owned_slot(self, args):
        from .hia_linux_owned_agent import call
        return call(self, args, read_only=False)

    def _hia_owned_observe(self, args):
        from .hia_linux_owned_agent import call
        return call(self, args, read_only=True)

    def _hia_describe(self, args):
        from .hia_opcodes import opcode_catalog
        if "cursor" in args:
            reject("E_HIA_CURSOR", "discovery has no further page for this bounded manifest")
        if "backend_profile" in args and args["backend_profile"] != self.profiles["backend"]["id"]:
            if args["backend_profile"] == "hia.scalar-module-slots.v1-linux-x86_64":
                reject("E_HIA_PROFILE",
                       "typed scalar modules are a source-tree component, not an installed Agent backend; "
                       "request manifest or backend without backend_profile and read typed_scalar_modules_guide",
                       retry_action="choose_supported_profile")
            reject("E_HIA_PROFILE", "requested backend profile is unavailable")
        language_schema = args.get("language_schema", "hepta.hia.program.v8")
        language = opcode_catalog(language_schema)
        profile, language_ref = self.store.profile(language_schema, language)
        section = args["section"]
        resources = {
            "manifest": [self.manifest, self.resources["tool_catalog"]],
            "language": [self.resources["schema_registry"], self.resources["assembly_grammar"],
                         self.resources["core_language"], language_ref, self.resources["language_registry"],
                         self.resources["language_registry_guide"], self.resources["module_interfaces_guide"],
                         self.resources["module_packages_guide"],
                         self.resources["scalar_cfg_optimization_guide"],
                         self.resources["resource_cfg_optimization_guide"]],
            "backend": [self.profile_artifacts["backend"], self.profile_artifacts["lowering"], self.profile_artifacts["target"],
                        self.resources["byte_bootstrap_guide"], self.resources["self_hosting_core_guide"],
                        self.resources["self_hosting_core_support"], self.profile_artifacts["validation"],
                        self.resources["machine_validation_guide"], self.resources["proof_contract_guide"],
                        self.resources["scalar_call_validation"], self.resources["scalar_call_validation_guide"],
                        self.resources["scalar_call_execution_guide"],
                        self.resources["buffer_lifecycle_guide"], self.resources["typed_scalar_modules_guide"]],
            "examples": [self.resources["examples"], self.resources["verification_examples"]],
            "diagnostics": [self.resources["diagnostics"]],
            "plans": [self.profile_artifacts["plan"], self.resources["plan_schema"],
                      self.resources["machine_plan_guide"], self.resources["macro_policy"],
                      self.resources["macro_policy_guide"]],
        }[section]
        if self.hosted_scalar is not None and section in {"backend", "examples", "plans"}:
            resources.append(self.resources["hosted_arm64_object_guide"])
        if section in {"backend", "examples"}:
            resources.append(self.resources["checked_release"])
            if self._checked_execution():
                resources.append(self.resources["checked_release_objective"])
        if section == "backend" and "validation_scalar_calls" in self.profile_artifacts:
            resources.append(self.profile_artifacts["validation_scalar_calls"])
        if section == "backend" and "validation_word64" in self.profile_artifacts:
            resources.append(self.profile_artifacts["validation_word64"])
        if section == "backend":
            resources.append(self.resources["borrowed_word64_validation"])
            resources.append(self.resources["borrowed_word64_call_validation"])
        if section == "backend" and "validation_word64_calls" in self.profile_artifacts:
            resources.append(self.profile_artifacts["validation_word64_calls"])
        if self._hosted_scalar_proof() and section in {"backend", "examples"}:
            resources.append(self.resources["hosted_arm64_object_proof_guide"])
        result = {"catalog_sha256": self.catalog_sha256, "manifest": self.manifest,
            "language_catalogs": [profile], "backend_profiles": [self.profiles["backend"]],
            "artifact_profiles": [self.profiles["artifact"]], "resources": resources, "next_cursor": None}
        if "observation_key" in args:
            result["observation_key"] = args["observation_key"]
        return result

    def _hia_artifact(self, args):
        self._profile(args["artifact_profile"], "artifact")
        source = args["source"]
        if source["kind"] == "utf8":
            data = source["text"].encode("utf-8")
        else:
            data = capture_path(source["path"], self.artifact_roots, int(source["max_bytes"]))
            expected = source["expected_sha256"]
            if expected is not None and expected != sha256(data).hexdigest():
                reject("E_HIA_ARTIFACT_CHANGED", "captured bytes differ from the expected digest")
        ref = self.store.put(data, "input")
        return {"artifact": ref, "byte_length": str(len(data)), "content_admitted_as_program": False,
                "execution_authority_granted": False}

    def _hia_read(self, args):
        ref = args["artifact"]
        data, _ = self.store.get(ref)
        offset = 0
        if "cursor" in args:
            row = self.store.db.execute("SELECT * FROM cursors WHERE id=?", (args["cursor"],)).fetchone()
            if row is None or row["artifact_id"] != ref["id"] or row["sha256"] != ref["sha256"]:
                reject("E_HIA_CURSOR", "cursor is not bound to this exact artifact")
            offset = row["offset"]
        limit = int(args.get("max_bytes", 65536))
        chunk = data[offset:offset + limit]
        encoding = "utf8"
        try:
            # Decode the complete artifact once to decide binary vs UTF-8, then
            # only trim a page boundary. Never silently discard invalid bytes.
            data.decode("utf-8")
            while True:
                try:
                    content = chunk.decode("utf-8")
                    break
                except UnicodeDecodeError:
                    chunk = chunk[:-1]
        except UnicodeDecodeError:
            encoding, content = "base64", base64.b64encode(chunk).decode("ascii")
        # MCP JSON escaping can expand control characters sixfold. Bound the
        # serialized page independently from the raw-byte content budget.
        # The runtime exposes both structuredContent and a text JSON rendering.
        # The latter escapes quotes/backslashes a second time. Budget both
        # representations, not merely the first escaped content string.
        while len(wire(content)) + len(wire(wire(content).decode("utf-8"))) > 230000:
            chunk = chunk[:max(1, len(chunk) // 2)]
            if encoding == "base64":
                content = base64.b64encode(chunk).decode("ascii")
            else:
                while True:
                    try:
                        content = chunk.decode("utf-8")
                        break
                    except UnicodeDecodeError:
                        chunk = chunk[:-1]
        next_cursor = None
        if offset + len(chunk) < len(data):
            next_cursor = "page-" + digest({"artifact": ref, "offset": offset + len(chunk)})
            self.store.db.execute("INSERT OR IGNORE INTO cursors VALUES (?,?,?,?)",
                (next_cursor, ref["id"], ref["sha256"], offset + len(chunk)))
        return {"artifact": ref, "encoding": encoding, "content": content, "next_cursor": next_cursor}

    def _hia_context(self, args):
        from .hia_agent_buffers import export_manifest, buffer_size, MAX_WORKLOAD_BUFFER_BYTES
        self._profile(args["compiler_profile"], "compiler")
        self._profile(args["target_profile"], "target")
        workload, _ = self.store.get_json(args["workload"])
        objective, _ = self.store.get_json(args["objective"])
        cost_policy, _ = self.store.get_json(args["budget"]["cost_policy"])
        if self.complete_pipeline_source is not None:
            validate(workload, TYPED_COMPILE_WORKLOAD_SCHEMA, "workload")
            if args["baseline_program"] is not None:
                reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "complete pipeline context has no execution baseline", "context")
            foreign_buffer_exports = ()
        elif self.typed_workspace is not None:
            validate(workload, TYPED_COMPILE_WORKLOAD_SCHEMA, "workload")
            if args["baseline_program"] is not None:
                reject("E_HIA_TYPED_WORKSPACE_PROFILE", "compile-only Typed context has no execution baseline", "context")
            foreign_buffer_exports = ()
        else:
            validate(workload, WORKLOAD_SCHEMA, "workload")
            foreign_buffer_exports = export_manifest(workload)
        if self.hosted_scalar is not None and foreign_buffer_exports:
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 contexts admit scalar workloads only", "context")
        if self.producer is not None and foreign_buffer_exports:
            reject("E_HIA_SELFHOST_PROFILE", "selfhost contexts admit scalar workloads only", "context")
        snapshot_bytes = (0 if self.complete_pipeline_source is not None or self.typed_workspace is not None else
            sum(buffer_size(value) for case in workload["cases"]
                for value in case["arguments"] if type(value) is dict))
        if snapshot_bytes > MAX_WORKLOAD_BUFFER_BYTES:
            reject("E_HIA_BUFFER_BUDGET", "frozen workload exceeds 32 MiB of external byte snapshots", "context")
        validate(objective, OBJECTIVE_SCHEMA, "objective")
        if self.complete_pipeline_source is not None and (objective["metric"] != "artifact_bytes"
                or objective["required_claims"] != ["core_admission"]
                or objective.get("require_net_benefit", False)):
            reject("E_HIA_COMPLETE_PIPELINE_PROFILE",
                   "complete pipeline context supports artifact-byte accounting and Core admission only", "context")
        if self.typed_workspace is not None and (objective["metric"] != "artifact_bytes"
                or objective["required_claims"] != ["core_admission"]
                or objective.get("require_net_benefit", False)):
            reject("E_HIA_TYPED_WORKSPACE_PROFILE",
                   "compile-only Typed context supports artifact-byte accounting and Core admission, not execution or net-benefit claims", "context")
        if self.hosted_scalar is not None and any(claim != "core_admission" for claim in objective["required_claims"]):
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 supports only Core admission; native proof claims are unavailable", "context")
        validate(cost_policy, COST_POLICY_SCHEMA, "cost_policy")
        for name in ("max_candidates", "max_model_tokens", "max_total_wall_ms", "max_native_wall_ms"):
            args["budget"][name] = int(args["budget"][name])
        uint64(cost_policy["expected_invocations"], "expected_invocations")
        memory = uint64(args["budget"]["max_memory_bytes"], "max_memory_bytes")
        if not 64 * 1024**2 <= memory <= 4 * 1024**3:
            reject("E_HIA_BUDGET", "execution profile admits 64 MiB..4 GiB address-space budgets", "context")
        if args["budget"]["max_native_wall_ms"] > args["budget"]["max_total_wall_ms"]:
            reject("E_HIA_BUDGET", "native wall budget exceeds total wall budget", "context")
        for name in ("model_wall_ns", "discovery_wall_ns"):
            if cost_policy["external_costs"][name] is not None:
                uint64(cost_policy["external_costs"][name], name)
        tokens = cost_policy["external_costs"]["model_tokens"]
        if tokens is not None and tokens > args["budget"]["max_model_tokens"]:
            reject("E_HIA_BUDGET", "reported model tokens exceed the frozen budget", "context")
        if cost_policy["external_costs_complete"] and any(v is None for v in cost_policy["external_costs"].values()):
            reject("E_HIA_COST", "complete external cost report cannot contain unknown fields", "context")
        baseline_sha = None
        if args["baseline_program"] is not None:
            baseline = self._program(args["baseline_program"])
            if self.hosted_scalar is not None:
                self.hosted_scalar.admit(baseline)
            baseline_sha = baseline.sha256
        sampled = _now()
        record = {"schema": "hepta.hia.agent.context.v1", "catalog_sha256": self.catalog_sha256,
            "installation": self.identities, "compiler_profile": args["compiler_profile"],
            "target_profile": args["target_profile"], "baseline_program": args["baseline_program"],
            "baseline_core_sha256": baseline_sha, "workload": args["workload"], "objective": args["objective"],
            "foreign_buffer_exports": [list(pair) for pair in foreign_buffer_exports],
            "budget": args["budget"], "sampled_at": sampled,
            "target_observation": {"system": platform.system(), "machine": platform.machine(),
                "cpu_count": os.cpu_count(), "observation_only": True},
            "resource_reservation_held": False, "context_is_execution_authority": False}
        from .hia_assurance_profile import has_release_claims
        if self._checked_execution() and has_release_claims(objective):
            record["acceptance_profile"] = self.profiles["checked_release"]
        if self.hosted_scalar is not None:
            record["target_observation"].update(scope="worker host only; target hardware was not observed",
                                                 target_hardware_observed=False)
        if self.complete_pipeline_source is not None:
            self.complete_pipeline_source.check_selection()
            record.update(complete_pipeline_source_profile=COMPLETE_PIPELINE_SOURCE_PROFILE,
                          complete_pipeline_source_entry=workload["entry"],
                          compile_only=True, execution_workload=False)
        if self.typed_workspace is not None:
            self.typed_workspace.check_selection()
            record.update(typed_scalar_workspace_profile=TYPED_WORKSPACE_PROFILE,
                          typed_workspace_entry=workload["entry"],
                          compile_only=True, execution_workload=False)
        manifest = self.store.json(record, "context")
        context = {"id": "ctx-" + uuid.uuid4().hex, "sha256": manifest["sha256"]}
        self.store.db.execute("INSERT INTO contexts VALUES (?,?,?,?,0)",
            (context["id"], context["sha256"], wire(manifest).decode(), str(time.time_ns())))
        self.store.execution_budgets.create(context["id"])
        return {"context": context, "manifest": manifest, "sampled_at": sampled,
            "compiler_profile": args["compiler_profile"], "target_profile": args["target_profile"],
            "resource_reservation_held": False, "context_is_execution_authority": False}

    def _hia_inspect(self, args):
        from .hia_program_tools import inspect_program
        from .hia_edit_query import prepare_edit
        from .hia_program_native import emit_program_machine
        program = self._program(args["program"], context=args["context"])
        selector = args.get("selector", {})
        if "cursor" in args:
            reject("E_HIA_CURSOR", "inspection returns an immutable artifact; paginate it through hia_read")
        view, query = args["view"], None
        if view == "summary":
            result = inspect_program(program)
        elif view == "lowering":
            if self.complete_pipeline_source is not None:
                reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "complete pipeline has no direct-emitter lowering inspection", "codegen")
            if self.typed_workspace is not None:
                reject("E_HIA_TYPED_WORKSPACE_PROFILE", "Typed workspace lowering inspection cannot invoke the old direct emitter", "codegen")
            if self.hosted_scalar is not None:
                reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 lowering inspection is unavailable", "codegen")
            if self.producer is not None:
                reject("E_HIA_SELFHOST_PROFILE", "selfhost lowering inspection is unavailable", "codegen")
            context = self._context(args["context"])
            image = emit_program_machine(program,
                foreign_buffer_exports=tuple(map(tuple, context.get("foreign_buffer_exports", []))))
            result = {"schema": "hepta.hia.agent.lowering-view.v1", "core_sha256": program.sha256,
                "text_sha256": sha256(image.text_bytes).hexdigest(), "object_sha256": image.sha256,
                "text_bytes": str(len(image.text_bytes)), "frames": dict(image.function_frames),
                "lowering_profile": self.profiles["lowering"], "optimizer_used": False,
                "object": self.store.put(image.object_bytes, "lowering-object")}
        elif view == "dependencies":
            if not all(k in selector for k in ("function", "block", "output")):
                reject("E_HIA_SELECTOR", "dependencies require function, block and output")
            prepared = prepare_edit(program, function=selector["function"], block=selector["block"],
                                    output=selector["output"], fields=["op", "args", "attrs"])
            result = prepared
            query = self.store.json(prepared, "edit-query")
        else:
            if "function" not in selector:
                reject("E_HIA_SELECTOR", "function view requires an exact function")
            functions = {fn["name"]: fn for fn in program.as_dict()["functions"]}
            if selector["function"] not in functions:
                reject("E_HIA_SELECTOR", "function is not in this program")
            result = functions[selector["function"]]
            if view == "block":
                blocks = {b["id"]: b for b in result["blocks"]}
                if selector.get("block") not in blocks:
                    reject("E_HIA_SELECTOR", "block is not in this function")
                result = blocks[selector["block"]]
        return {"program": args["program"], "view_artifact": self.store.json(result, "inspection"),
                "query_artifact": query, "next_cursor": None}

    def _hia_candidate(self, args):
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import create_candidate
            return create_candidate(self, args)
        if self.typed_workspace is not None:
            from .hia_typed_workspace_agent import create_candidate
            return create_candidate(self, args)
        if args["change"].get("format") in TYPED_WORKSPACE_INPUT_FORMATS:
            reject("E_HIA_TYPED_WORKSPACE_PROFILE", "workspace imports require the explicit Typed producer")
        from .hia_agent_assembly import HIAAssemblyRejected, assemble_program_with_map, declared_assembly_header
        from .hia_program_tools import apply_program_patch
        change, base, native_payloads = args["change"], None, None
        raw_intake = None
        assembly_mapping = None
        complete_mapping = None
        if change["kind"] == "migrate":
            from .hia_core_api import migrate_core
            data, _ = self.store.get(change["source"])
            program, migration = migrate_core(data, adapter=change["adapter"],
                target_core_schema=change["target_core_schema"],
                legacy_profile=change.get("legacy_profile"), source_name=change["source"]["uri"],
                source_map=change.get("source_map", False))
            if migration["source"]["input_sha256"] != change["source"]["sha256"]:
                reject("E_HIA_RECEIPT_BINDING", "migration differs from the original source artifact")
            diagnostics = {
                "schema": "hepta.hia.agent.candidate-diagnostics.v1",
                "whole_program_checked": True,
                "input_sha256": migration["source"]["input_sha256"],
                "core_sha256": program.sha256, "source_artifact": change["source"],
                "migration": migration,
                "source_mapping": {
                    "status": "unavailable",
                    "reason": "original adapter relation does not provide an exact source-span map across migration",
                },
            }
            if change.get("source_map", False):
                from .hia_source_map import publish_source_map
                mapping = migration.pop("source_map")
                diagnostics["source_map"] = publish_source_map(self.store, mapping)
                diagnostics["source_mapping"] = {
                    "status": "exact_primitive_migration",
                    "mapping_grants_admission": False, "behavior_equivalence_proved": False,
                }
        elif change["kind"] == "import":
            data, _ = self.store.get(change["source"])
            if change["format"] in {"hia-asm.v1", "hia-asm.v2"}:
                if declared_assembly_header(data) != change["format"]:
                    reject("E_HIA_ASSEMBLY_FORMAT", "declared assembly format differs from its source header")
                try:
                    program, assembly_mapping = assemble_program_with_map(
                        data, source_name=change["source"]["uri"])
                except HIAAssemblyRejected as exc:
                    from .hia_diagnostics import assembly_rejection
                    exc.pending_assembly_diagnostic = assembly_rejection(
                        exc, source_artifact=change["source"])
                    raise
            else:
                program, raw_intake, positioned_mapping, complete_mapping = _admit_raw_core_artifact(
                    data, change["source"], "agent_candidate_import",
                    with_source_map=True, with_complete_source_map=True)
                if positioned_mapping is not None:
                    # Immutable map bytes were copied before closing the native
                    # intake. This decodes owned metadata, never submitted Core.
                    assembly_mapping = json.loads(positioned_mapping)
            diagnostics = {"schema": "hepta.hia.agent.candidate-diagnostics.v1", "whole_program_checked": True,
                           "input_sha256": program.input_sha256, "core_sha256": program.sha256}
            if change["format"] == "core-json" and assembly_mapping is None:
                from .hia_core_json_source_map import mapping_for_admitted_core, CoreSourceExpansionUnsupported
                from .hia_json_source_positions import SourcePositionsUnavailable
                try:
                    assembly_mapping = mapping_for_admitted_core(program, data, change["source"]["uri"])
                except (SourcePositionsUnavailable, CoreSourceExpansionUnsupported) as failure:
                    diagnostics["source_mapping"] = {"status": "unavailable", "reason": str(failure)[:4096]}
            if assembly_mapping is not None:
                from .hia_source_map import publish_source_map
                diagnostics["source_map"] = publish_source_map(self.store, assembly_mapping)
            from .hia_complete_source_map import (
                complete_source_map_available, verify_source_with_map, CompleteSourceMapUnavailable,
            )
            if complete_mapping is not None:
                if complete_mapping["status"] == "complete":
                    complete = json.loads(complete_mapping["payload"])
                    if (complete["core_sha256"] != program.sha256
                            or complete["source_sha256"] != sha256(data).hexdigest()):
                        reject("E_HIA_RECEIPT_BINDING", "complete map lost its original native intake")
                    from .hia_source_map import publish_source_map
                    diagnostics["complete_source_map"] = publish_source_map(self.store, complete)
                    diagnostics["complete_source_mapping"] = {
                        "status": "complete", "same_native_intake": True,
                        "mapping_grants_admission": False, "mapping_grants_execution": False,
                    }
                else:
                    diagnostics["complete_source_mapping"] = complete_mapping
            elif self.hosted_scalar is None and complete_source_map_available():
                try:
                    mapped, complete = verify_source_with_map(
                        data, source_format=change["format"], source_name=change["source"]["uri"])
                    if (mapped.canonical_bytes != program.canonical_bytes
                            or mapped.structured_bytes != program.structured_bytes):
                        reject("E_HIA_RECEIPT_BINDING", "complete map differs from this admitted source")
                    from .hia_source_map import publish_source_map
                    diagnostics["complete_source_map"] = publish_source_map(self.store, complete)
                    diagnostics["complete_source_mapping"] = {
                        "status": "complete", "mapping_grants_admission": False,
                        "mapping_grants_execution": False,
                    }
                except CompleteSourceMapUnavailable as failure:
                    diagnostics["complete_source_mapping"] = {
                        "status": "unavailable", "complete": False, "reason": str(failure)[:4096],
                    }
            else:
                diagnostics["complete_source_mapping"] = {
                    "status": "unavailable", "complete": False,
                    "reason": "complete provenance requires the ordinary unselected hosted source owner",
                }
        else:
            base = change["base_program"]
            selected = os.environ.get('HEPTA_HIA_CORE_PATCH_MANIFEST')
            if selected:
                from .hia_agent_candidate_native import apply_candidate_patch
                original_bytes, _ = self.store.get(base)
                patch_bytes, _ = self.store.get(change["patch"])
                native_payloads = apply_candidate_patch(selected, original_bytes, patch_bytes, change["patch_schema"])
            else:
                original = self._program(base)
                patch, _ = self.store.get_json(change["patch"])
                if patch.get("schema") != change["patch_schema"]:
                    reject("E_HIA_PATCH_SCHEMA", "patch artifact differs from declared patch schema")
                program, diagnostics = apply_program_patch(original, patch)
        if self.hosted_scalar is not None:
            if native_payloads is not None:
                reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 cannot consume a selected native patch owner")
            self.hosted_scalar.admit(program)
        if raw_intake is not None:
            diagnostics.update(self._raw_intake_fields(
                raw_intake, data, program, change["source"]))
        # Assembly and patch paths do not inherit a base artifact's raw intake.
        if (self._module_json_intake() or self.hosted_scalar is not None
                and self.hosted_scalar.owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES):
            self._raw_intake_budget(self._context(args["context"]))
        candidate = self.store.put(native_payloads[0] if native_payloads is not None else program.canonical_bytes,
                                   "core", {"context": args["context"]})
        diagnostic_artifact = (self.store.put(native_payloads[1], "candidate-diagnostics") if native_payloads is not None
                               else self.store.json(diagnostics, "candidate-diagnostics"))
        return {"candidate": candidate, "base_program": base,
            "diagnostics": diagnostic_artifact, "core_admitted": True,
            "behavior_equivalence_proved": False, "adopted": False}

    def _behavior_equivalence(self, original, revised, timeout_ms):
        """A conservative proof decision, separate from workload testing."""
        # The caller has already debited request admission from the frozen
        # context. Preparation, observations and the fallback share this one
        # deadline; none may start another full copy of that remaining budget.
        deadline = time.monotonic_ns() + min(10000, timeout_ms) * 1_000_000

        def expired():
            return time.monotonic_ns() >= deadline

        def exhausted(**evidence):
            return "unknown", "Verification cannot exceed the frozen context deadline", {
                "method": "context_budget_exhausted", "reason": "context wall budget exhausted",
                "deadline_met": False, **evidence}

        from .hia_optimization import PURE, DEFAULT_POLICY, verify_optimization
        from .hia_program import WIDTHS, integer_range
        if expired():
            return exhausted()
        if original.canonical_bytes == revised.canonical_bytes:
            evidence = {
                "method": "canonical_core_identity", "base_sha256": original.sha256,
                "candidate_sha256": revised.sha256, "all_inputs": True}
            if expired():
                return exhausted()
            return "proved", "Reflexivity for the exact admitted canonical Core bytes, including resources and traps", evidence
        if getattr(self, "scalar_call_execution", None) is not None:
            from .hia_scalar_call_equivalence import validate_equivalence, DOMAIN
            remaining = max(0, (deadline - time.monotonic_ns()) // 1_000_000)
            if remaining <= 0:
                return exhausted()
            evidence = validate_equivalence(original, revised, timeout_ms=min(10000, remaining))
            if expired():
                return exhausted(checker_report=evidence)
            return evidence["outcome"], DOMAIN, evidence
        left = original.as_dict()
        if expired():
            return exhausted()
        right = revised.as_dict()
        if expired():
            return exhausted()
        signatures = _signatures(original)
        if expired():
            return exhausted()
        finite = signatures == _signatures(revised) and bool(signatures)
        if expired():
            return exhausted()
        # Only pure scalar functions without calls, allocation or ownership can
        # use finite value enumeration as complete semantic evidence. The
        # structural resource/effect checker is used for wider programs.
        for document in (left, right):
            for fn in document["functions"]:
                if expired():
                    return exhausted()
                if len(fn["blocks"]) > 128 or sum(len(b["ops"]) for b in fn["blocks"]) > 4096:
                    finite = False
                if set(fn["effects"]) - {"trap"} or any(op["op"] not in PURE for b in fn["blocks"] for op in b["ops"]):
                    finite = False
                blocks = {b["id"]: b for b in fn["blocks"]}
                visiting, done = set(), set()

                def acyclic(name):
                    if expired():
                        return False
                    if name in visiting:
                        return False
                    if name in done:
                        return True
                    visiting.add(name)
                    term = blocks[name]["term"]
                    targets = ([term["target"]] if term["op"] == "jump" else
                               [term["then"]["target"], term["else"]["target"]] if term["op"] == "branch" else [])
                    if not all(acyclic(target) for target in targets):
                        return False
                    visiting.remove(name)
                    done.add(name)
                    return True
                if not acyclic(fn["entry"]):
                    finite = False
                if expired():
                    return exhausted()
        interface = lambda d: {fn["name"]: {k: fn[k] for k in ("params", "returns", "effects")} for fn in d["functions"]}
        left_interface = interface(left)
        if expired():
            return exhausted()
        if left_interface != interface(right):
            finite = False
        if expired():
            return exhausted()
        domains, total = {}, 0
        if finite:
            for name, signature in signatures.items():
                if expired():
                    return exhausted()
                bits = sum(1 if typ == "bool" else WIDTHS.get(typ, 1000000) for typ in signature["params"])
                if bits > 12 or total + (1 << bits) > 4096:
                    finite = False
                    break
                domains[name] = [[False, True] if typ == "bool" else range(integer_range(typ)[0], integer_range(typ)[1] + 1)
                                 for typ in signature["params"]]
                total += 1 << bits
        if expired():
            return exhausted()
        if finite:
            transcript = sha256()
            checked = 0

            def finite_exhausted():
                return exhausted(method="finite_domain", checked=checked,
                                 required=total, complete=False)

            for name, input_domains in domains.items():
                for arguments in itertools.product(*input_domains):
                    if expired():
                        return finite_exhausted()
                    case = {"function": name, "arguments": list(arguments)}
                    before = _vm_observation(original, case, steps=10000)
                    if expired():
                        return finite_exhausted()
                    after = _vm_observation(revised, case, steps=10000)
                    if expired():
                        return finite_exhausted()
                    if "budget_exceeded" in {before["status"], after["status"]}:
                        return "unknown", "Pure acyclic scalar finite domain; reference budget prevented completeness", {
                            "method": "finite_domain", "checked": checked, "required": total, "complete": False}
                    observables = lambda row: {"status": row["status"], "values": row.get("values"),
                        "first_trap": row.get("trap_code"), "resources": row["ledger"]["resources"]}
                    first, second = observables(before), observables(after)
                    transcript.update(wire({"case": case, "before": first, "after": second}))
                    if expired():
                        return finite_exhausted()
                    checked += 1
                    if first != second:
                        evidence = {
                            "method": "finite_domain", "counterexample": case, "before": first, "after": second,
                            "checked": checked, "required": total, "complete": False}
                        if expired():
                            return finite_exhausted()
                        return "refuted", "All scalar inputs in a finite pure acyclic domain; return/first-trap/resource observations", evidence
            evidence = {
                "method": "finite_domain", "checked": checked, "required": total, "complete": True,
                "all_inputs_in_declared_widths": True, "transcript_sha256": transcript.hexdigest(),
                "base_sha256": original.sha256, "candidate_sha256": revised.sha256}
            if expired():
                return finite_exhausted()
            return "proved", "Exhaustive complete pure acyclic scalar domain (at most 12 total input bits), including first trap and resource ledger", evidence
        remaining_ms = min(5000, max(0, (deadline - time.monotonic_ns()) // 1_000_000))
        if remaining_ms <= 0:
            return exhausted()
        report = verify_optimization(original, revised, {**DEFAULT_POLICY, "timeout_ms": remaining_ms})
        status = {"verified": "proved", "rejected": "refuted", "unknown": "unknown", "timeout": "unknown"}[report["status"]]
        if expired():
            # Retain the checker's exact report and digest instead of changing
            # its conclusion to disguise a late result as timely evidence.
            return exhausted(checker_report=report)
        return status, report["domain"], report

    def _subject(self, args, program, *, program_reader=None):
        subject = args["subject"]
        if subject["kind"] != "core":
            self._profile(subject["backend_profile"], "backend")
        if subject["kind"] == "canonical_lowering":
            self._profile(subject["lowering_profile"], "lowering")
        if subject["kind"] == "agent_machine_plan":
            if self.producer is not None:
                reject("E_HIA_SELFHOST_PROFILE", "selfhost does not admit Agent machine plans", "verification")
            from .hia_program_native import validate_block_layout_plan
            self._profile(subject["plan_profile"], "plan")
            plan, _ = self.store.get_json(subject["plan"])
            validate(plan, PLAN_SCHEMA, "machine_plan")
            return validate_block_layout_plan(program, plan)
        if subject["kind"] == "native_artifact":
            receipt = self._build_receipt(subject["build_receipt"], args["context"],
                                          subject["native_artifact"],
                                          **({"program_reader": program_reader} if program_reader is not None else {}))
            if receipt["candidate"] != args["candidate"]:
                reject("E_HIA_SUBJECT", "native build receipt belongs to a different candidate", "verification")
        return None

    def _hia_verify(self, args):
        if self.complete_pipeline_source is not None and (args["subject"] != {"kind": "core"}
                or args["claims"] != ["core_admission"] or args["base_program"] is not None):
            reject("E_HIA_COMPLETE_PIPELINE_PROFILE",
                   "complete pipeline supports Core admission only; no encoding, equivalence or machine-refinement claim",
                   "verification")
        if self.typed_workspace is not None and (args["subject"] != {"kind": "core"}
                or args["claims"] != ["core_admission"] or args["base_program"] is not None):
            reject("E_HIA_TYPED_WORKSPACE_PROFILE",
                   "Typed workspaces support canonical Core admission only; no encoding, equivalence or machine-refinement claim", "verification")
        if self.hosted_scalar is not None:
            core = args["subject"]["kind"] == "core" and args["claims"] == ["core_admission"]
            native = (self._hosted_scalar_proof() and args["subject"]["kind"] == "native_artifact"
                      and args["claims"] == ["lowering_refinement"] and args["base_program"] is None)
            if not core and not native:
                if not self._hosted_scalar_proof():
                    reject("E_HIA_HOSTED_SCALAR_PROFILE", "ARM encoding, equivalence and machine refinement are unsupported; only a Core admission subject is available", "verification")
                reject("E_HIA_HOSTED_SCALAR_PROFILE", "selected ARM profile permits Core admission and, only when explicitly enabled, one supplied-object lowering_refinement claim; encoding and equivalence remain unsupported", "verification")
        context = self._context(args["context"])
        if (self.scalar_call_execution is not None and "behavior_equivalence" in args["claims"]
                and args["subject"] != {"kind": "core"}):
            reject("E_HIA_PROOF_SCOPE", "scalar Core equivalence requires the exact Core comparison subject", "verification")
        arm64_budget = self._arm64_verification_budget(context)
        scalar_calls = self._validation_profile(args["validation_profile"])
        if scalar_calls and (args["subject"]["kind"] != "native_artifact"
                or args["claims"] != ["lowering_refinement"] or args["base_program"] is not None):
            reject("E_HIA_PROOF_SCOPE", "scalar-call validation requires its native subject, one lowering_refinement claim and no base program", "verification")
        word64 = self._word64_profile_selection(args["validation_profile"]) is not None
        if word64 and (args["subject"]["kind"] != "native_artifact"
                or args["claims"] != ["lowering_refinement"] or args["base_program"] is not None):
            reject("E_HIA_PROOF_SCOPE", "word64 validation requires its native subject, one lowering_refinement claim and no base program", "verification")
        typed_info = None
        pipeline_info = None
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import candidate_inputs
            pipeline_info = candidate_inputs(self, args["candidate"], args["context"], fresh_admission=True)
            program, raw_intake, original_raw = pipeline_info["program"], None, pipeline_info["canonical"]
        elif self.typed_workspace is not None:
            from .hia_typed_workspace_agent import candidate_inputs
            typed_info = candidate_inputs(self, args["candidate"], args["context"], fresh_admission=True)
            program, raw_intake, original_raw = typed_info["program"], None, typed_info["canonical"]
        else:
            program, raw_intake, original_raw = self._program(args["candidate"], with_intake=True)
        original = None if args["base_program"] is None else self._program(args["base_program"])
        if self.hosted_scalar is not None:
            self.hosted_scalar.admit(program)
            if original is not None:
                self.hosted_scalar.admit(original)
        reuse_intake = (self._module_json_intake() and args["subject"]["kind"] == "native_artifact"
                        and args["claims"] == ["encoding_check"] and args["base_program"] is None)
        if reuse_intake:
            # Keep the original byte/owner seal across both receipt operations;
            # neither a replacement owner nor a changed mutable observation can
            # become a new admission between the two short reader scopes.
            intake_identity = (self.producer, self.producer.json_owner, wire(args["candidate"]),
                original_raw, program.canonical_bytes, program.structured_bytes, wire(raw_intake))
            with self._admitted_program_reader(args["candidate"], program, original_raw, raw_intake, intake_identity) as reader:
                plan = self._subject(args, program, program_reader=reader)
        else:
            plan = self._subject(args, program)
        binding = {"context": args["context"], "candidate": args["candidate"],
            "candidate_core_sha256": program.sha256, "base_program": args["base_program"],
            "base_core_sha256": None if original is None else original.sha256,
            "subject": args["subject"]}
        scoped_subject = proof_subject(binding, context["target_profile"])
        checks = []
        for claim in args["claims"]:
            if claim == "core_admission":
                status, domain, evidence = "proved", "Exact canonical Core accepted by the installed whole-program checker; no behavioral or native claim", {
                    "checker": "hepta.hia_program.verify_program", "core_sha256": program.sha256,
                    "input_sha256": program.input_sha256, "canonical_bytes": str(len(program.canonical_bytes))}
                if pipeline_info is not None:
                    from .hia_complete_pipeline_agent import core_admission_evidence
                    evidence["complete_pipeline_admission"] = core_admission_evidence(pipeline_info)
                if typed_info is not None:
                    from .hia_typed_workspace_agent import core_admission_evidence
                    evidence["typed_workspace_admission"] = core_admission_evidence(typed_info)
                if self.hosted_scalar is not None:
                    observation = self.hosted_scalar.core_admission_evidence(program)
                    if observation is not None:
                        evidence.update(core_admission_owner="HIA",
                            core_admission_observation=observation,
                            observation_semantics="completed native admission during this verification; durable replay retains this original observation")
                if self.producer is not None and getattr(self.producer, "native_core_admission", False):
                    observation = self.producer.core_admission_evidence(program)
                    domain = ("Exact canonical Core accepted by selected HIA whole primitive Core policy; "
                              "host decoding and custody remain; no behavior or machine-refinement claim")
                    evidence.update(core_admission_owner="HIA", module_native_core_admission=observation,
                        observation_semantics="completed HIA entry for this exact canonical Core; durable replay retains the original observation")
            elif claim == "behavior_equivalence":
                if original is None:
                    reject("E_HIA_SUBJECT", "behavior equivalence requires a base program", "verification")
                status, domain, evidence = self._behavior_equivalence(original, program, self._remaining_ms(context))
            elif claim == "lowering_refinement":
                if args["subject"]["kind"] == "native_artifact":
                    status, domain, evidence = self._independent_native_refinement(args, program, context,
                        **({"arm64_budget": arm64_budget} if arm64_budget is not None else {}))
                elif plan is None:
                    status, domain, evidence = "unsupported", "Whole Core-to-x86 refinement of canonical lowering is not proved by this profile", {
                        "reason": "native qualification and deterministic reemission are not a universal semantic refinement proof"}
                else:
                    from .hia_program_native import emit_program_machine
                    exports = tuple(map(tuple, context.get("foreign_buffer_exports", [])))
                    image = emit_program_machine(program, machine_plan=plan, foreign_buffer_exports=exports)
                    canonical = emit_program_machine(program, foreign_buffer_exports=exports)
                    from .hia_machine_plan import preservation_checks
                    choice_checks = preservation_checks(plan, program)
                    status, domain = "proved", "Checked explicit machine choices preserve canonical CFG, scalar value lifetimes and path effects, conditional on canonical lowering/encoder correctness"
                    evidence = {"method": "checked_explicit_machine_choices", "choice_checks": choice_checks, "core_sha256": program.sha256,
                        "plan": plan, "canonical_object_sha256": canonical.sha256,
                        "planned_object_sha256": image.sha256,
                        "same_slots": not any(plan.get("value_registers", {}).values()),
                        "same_frame_sizes": dict(canonical.function_frames) == dict(image.function_frames),
                        "canonical_frame_bytes": dict(canonical.function_frames),
                        "planned_frame_bytes": dict(image.function_frames),
                        "implicit_optimizer_used": False}
            elif claim == "encoding_check":
                subject = args["subject"]
                if reuse_intake:
                    with self._admitted_program_reader(args["candidate"], program, original_raw, raw_intake, intake_identity) as reader:
                        built = self._build_receipt(subject["build_receipt"], args["context"],
                                                    subject["native_artifact"], program_reader=reader)
                else:
                    built = self._build_receipt(subject["build_receipt"], args["context"], subject["native_artifact"])
                actual, _ = self.store.get(subject["native_artifact"], kind="native")
                exports = tuple(map(tuple, context.get("foreign_buffer_exports", [])))
                reemitted, rebuilt = self._compile(program, built["output_kind"], built["machine_plan"], self._remaining_ms(context),
                    **({"foreign_buffer_exports": exports} if exports else {}))
                bytes_equal = actual == reemitted
                object_equal = rebuilt["object_sha256"] == built["native_build"]["object_sha256"]
                matches = bytes_equal and object_equal
                status = "proved" if matches else "refuted"
                domain = "Exact actual artifact equals reverified Core/plan reemission and linkage by the same installed implementation, with checked closed symbol/ABI inventory; no independent semantic refinement claim"
                evidence = {"method": "complete_native_rederivation", "actual_sha256": sha256(actual).hexdigest(),
                    "rederived_sha256": sha256(reemitted).hexdigest(), "bytes_equal": bytes_equal,
                    "object_identity_equal": object_equal,
                    "native_build": rebuilt, "no_llvm_or_external_assembler": True}
            else:
                reject("E_HIA_CLAIM", "unimplemented verification claim", "verification")
            if claim == "core_admission":
                evidence.update(self._raw_intake_fields(
                    raw_intake, original_raw, program, args["candidate"]))
            self._raw_intake_budget(context)
            try:
                scoped = proof_result(claim=claim, status=status, domain=domain, subject=scoped_subject,
                    profile=args["validation_profile"], installation=self.identities, evidence=evidence,
                    arm64_budget=arm64_budget)
            except (ValueError, OSError) as error:
                if evidence.get("method") == "arm64-scalar-supplied-object-smt-v1":
                    # A late/rejected consumer still exposes its original raw
                    # attempt and query references, never an approval result.
                    error.details_artifact = self.store.json({
                        "schema": "hepta.hia.agent.arm64-object-proof-diagnostic.v1",
                        "approved": False, "subject": scoped_subject, "evidence": evidence,
                        "error": {"type": type(error).__name__, "message": str(error)}},
                        "verification-diagnostic")
                raise
            if claim == "behavior_equivalence" and status in {"proved", "refuted"} and self._remaining_ms(context) <= 0:
                status = "unknown"
                domain = "The frozen context deadline expired before equivalence publication"
                evidence = {"method": "context_budget_exhausted", "deadline_met": False,
                    "reason": domain, "checker_evidence": evidence}
                scoped = proof_result(claim=claim, status=status, domain=domain, subject=scoped_subject,
                    profile=args["validation_profile"], installation=self.identities, evidence=evidence,
                    arm64_budget=arm64_budget)
            elif evidence.get("method") in {SAFE_CORE_METHOD, SCALAR_CALL_METHOD, WORD64_METHOD, SELFHOST_SHARED_METHOD, SELFHOST_LEAF_METHOD,
                    "arm64-scalar-supplied-object-smt-v1"} and status == "proved" and self._remaining_ms(context) <= 0:
                status = "unknown"
                evidence.update(outcome=status, deadline_met=False,
                                reason="the frozen context deadline expired before proof publication")
                scoped = proof_result(claim=claim, status=status, domain=domain, subject=scoped_subject,
                    profile=args["validation_profile"], installation=self.identities, evidence=evidence,
                    arm64_budget=arm64_budget)
            checks.append({**scoped,
                "assumptions_artifact": self.store.json(assumptions_document(scoped), "verification-assumptions"),
                "evidence_artifact": self.store.json({**evidence, "proof_binding": scoped}, "verification-evidence")})
        self._raw_intake_budget(context)
        receipt = self.store.json({"schema": "hepta.hia.agent.verification.v1", "context": args["context"],
            "candidate": args["candidate"], "candidate_core_sha256": program.sha256,
            "base_program": args["base_program"], "base_core_sha256": None if original is None else original.sha256,
            "validation_profile": args["validation_profile"], "subject": args["subject"],
            "checks": checks, "installation": self.identities,
            **self._selected_proof_fields()}, "verification-receipt")
        if arm64_budget is not None:
            if self._remaining_ms(context) <= 0 or time.monotonic() >= arm64_budget.deadline:
                reject("E_HIA_BUDGET", "frozen context deadline expired before ARM verification publication",
                       "verification", details_artifact=receipt)
        response = {"candidate": args["candidate"], "subject": args["subject"],
                "verification_receipt": receipt, "checks": checks, "adopted": False,
                **self._selected_proof_fields()}
        if word64 and self._remaining_ms(context) <= 0:
            reject("E_HIA_BUDGET", "frozen context expired after word64 receipt serialization",
                   "verification", details_artifact=receipt)
        return response

    def _verification(self, ref, context, candidate=None, *, program_reader=None):
        record, _ = self.store.get_json(ref, kind="verification-receipt")
        if (record["context"] != context or record["installation"] != self.identities
                or candidate is not None and record["candidate"] != candidate):
            reject("E_HIA_RECEIPT_BINDING", "verification receipt belongs to a different context, candidate or implementation", "verification")
        expected_fields = self._selected_proof_fields()
        for name in ("hosted_scalar_object_proof_profile", "hosted_scalar_object_owner_profile",
                     "typed_scalar_workspace_profile", "complete_pipeline_source_profile", "target_triple", "object_format"):
            if ((name in record) != (name in expected_fields)
                    or name in expected_fields and record[name] != expected_fields[name]):
                reject("E_HIA_RECEIPT_BINDING", "verification proof selection or target differs", "verification")
        scalar_calls = self._validation_profile(record["validation_profile"])
        word64_selection = self._word64_profile_selection(record["validation_profile"])
        word64 = word64_selection is not None
        context_record = self._context(context)
        arm64_budget = self._arm64_verification_budget(context_record)
        typed_info = None
        pipeline_info = None
        if self.complete_pipeline_source is not None:
            if (record["subject"] != {"kind": "core"} or record["base_program"] is not None
                    or [check["claim"] for check in record["checks"]] != ["core_admission"]):
                reject("E_HIA_RECEIPT_BINDING", "pipeline retained proof exceeds Core admission", "verification")
            from .hia_complete_pipeline_agent import candidate_inputs
            pipeline_info = candidate_inputs(self, record["candidate"], context, fresh_admission=False)
            program, _current_intake, original_raw = pipeline_info["program"], None, pipeline_info["canonical"]
        elif self.typed_workspace is not None:
            if (record["subject"] != {"kind": "core"} or record["base_program"] is not None
                    or [check["claim"] for check in record["checks"]] != ["core_admission"]):
                reject("E_HIA_RECEIPT_BINDING", "Typed retained proof exceeds Core admission", "verification")
            from .hia_typed_workspace_agent import candidate_inputs
            typed_info = candidate_inputs(self, record["candidate"], context, fresh_admission=True)
            program, _current_intake, original_raw = typed_info["program"], None, typed_info["canonical"]
        elif program_reader is not None:
            # This private reader binds an intake completed by the current
            # request, including its original artifact bytes and mapped owners.
            # Retained proof metadata is still independently rebound below;
            # passing a reader never makes the old receipt a new admission.
            program = program_reader(record["candidate"])
            original_raw, _ = self.store.get(record["candidate"])
        else:
            program, _current_intake, original_raw = self._program(record["candidate"], with_intake=True)
        if program.sha256 != record["candidate_core_sha256"]:
            reject("E_HIA_RECEIPT_BINDING", "verification Core identity changed", "verification")
        original = None if record["base_program"] is None else self._program(record["base_program"])
        if record["base_core_sha256"] != (None if original is None else original.sha256):
            reject("E_HIA_RECEIPT_BINDING", "verification base Core identity changed", "verification")
        self._subject(record, program,
            **({"program_reader": program_reader} if program_reader is not None else {}))
        subject = proof_subject(record, context_record["target_profile"])
        checks_schema = self.tools["hia_verify"]["outputSchema"]["properties"]["result"]["properties"]["checks"]
        try:
            validate(record["checks"], checks_schema, "verification.checks")
        except AgentRejected as exc:
            reject("E_HIA_PROOF_SCOPE", "missing or invalid proof scope; rerun verification with a fresh request key: " + str(exc), "verification")
        if len({check["claim"] for check in record["checks"]}) != len(record["checks"]):
            reject("E_HIA_PROOF_SCOPE", "verification repeats a proof property", "verification")
        if scalar_calls and (record["subject"]["kind"] != "native_artifact"
                or record["base_program"] is not None
                or [check["claim"] for check in record["checks"]] != ["lowering_refinement"]):
            reject("E_HIA_PROOF_SCOPE", "retained scalar-call selection exceeds its exact native claim", "verification")
        if word64 and (record["subject"]["kind"] != "native_artifact"
                or record["base_program"] is not None
                or [check["claim"] for check in record["checks"]] != ["lowering_refinement"]):
            reject("E_HIA_PROOF_SCOPE", "retained word64 selection exceeds its exact native claim", "verification")
        for check in record["checks"]:
            evidence, _ = self.store.get_json(check["evidence_artifact"], kind="verification-evidence")
            if pipeline_info is not None:
                from .hia_complete_pipeline_agent import check_core_admission_evidence
                check_core_admission_evidence(evidence, pipeline_info)
            elif "complete_pipeline_admission" in evidence:
                reject("E_HIA_RECEIPT_BINDING", "complete pipeline evidence belongs to an unselected producer")
            if typed_info is not None:
                from .hia_typed_workspace_agent import check_core_admission_evidence
                check_core_admission_evidence(evidence, typed_info)
            elif "typed_workspace_admission" in evidence:
                reject("E_HIA_RECEIPT_BINDING", "Typed admission evidence belongs to an unselected producer")
            if check["claim"] == "core_admission" and self.hosted_scalar is not None:
                self.hosted_scalar.check_core_admission_evidence(evidence, program)
                self._check_raw_intake(evidence.get("raw_core_intake_observation"),
                                       original_raw, program, record["candidate"])
            if (check["claim"] == "core_admission" and self.producer is not None
                    and getattr(self.producer, "native_core_admission", False)):
                self.producer.check_core_admission_evidence(evidence, program)
                if self._module_json_intake():
                    self._check_raw_intake(evidence.get("raw_core_intake_observation"),
                                           original_raw, program, record["candidate"])
            elif "module_native_core_admission" in evidence:
                reject("E_HIA_RECEIPT_BINDING", "native module Core evidence requires its original selected composition", "verification")
            if evidence.get("method") == "independent_scalar_call_core_equivalence":
                if self.scalar_call_execution is None or original is None:
                    reject("E_HIA_PROOF_SCOPE", "scalar Core equivalence requires its original execution selection and base", "verification")
                from .hia_scalar_call_equivalence import rebind_programs
                rebind_programs(evidence, original, program)
                if self._remaining_ms(context_record) <= 0:
                    reject("E_HIA_BUDGET", "context expired while rebinding scalar Core equivalence", "verification")
            if (evidence.get("schema") == "hepta.hia.optimization-verification.v1"
                    and evidence.get("status") == "verified"
                    and evidence.get("profile") == "hia.optimization.scalar-resource-relations.v8-v9.v1"):
                from .hia_optimization import _optimization_core_profile, _skeleton
                try:
                    selection = {"base": _optimization_core_profile(original),
                                 "candidate": _optimization_core_profile(program)}
                    bound = (selection == evidence.get("core_profile_selection")
                             and selection["base"]["resource_model"] == evidence.get("resource_model")
                             and selection["candidate"]["resource_model"] == evidence.get("resource_model")
                             and _skeleton(original.as_dict()) == _skeleton(program.as_dict()))
                except (AttributeError, KeyError, ValueError):
                    bound = False
                if not bound:
                    reject("E_HIA_PROOF_SCOPE", "retained modern resource relation differs from the exact admitted programs", "verification")
            assumptions, _ = self.store.get_json(check["assumptions_artifact"], kind="verification-assumptions")
            if evidence.get("method") in {SAFE_CORE_METHOD, SCALAR_CALL_METHOD, WORD64_METHOD, SELFHOST_SHARED_METHOD, SELFHOST_LEAF_METHOD,
                                         "arm64-scalar-supplied-object-smt-v1"}:
                self._check_native_refinement_evidence(evidence, record["subject"], context, program,
                    scalar_calls=scalar_calls, word64=word64,
                    word64_calls=word64_selection == "validation_word64_calls",
                    **({"arm64_budget": arm64_budget} if arm64_budget is not None else {}))
            expected = proof_result(claim=check["claim"], status=check["status"], domain=check["domain"],
                subject=subject, profile=record["validation_profile"], installation=self.identities, evidence=evidence,
                arm64_budget=arm64_budget)
            actual = {key: value for key, value in check.items()
                      if key not in {"assumptions_artifact", "evidence_artifact"}}
            if (actual != expected or evidence.get("proof_binding") != expected
                    or assumptions != assumptions_document(expected)):
                reject("E_HIA_PROOF_SCOPE", "proof scope or retained checker conclusion differs; rerun verification with a fresh request key", "verification")
            if (evidence.get("method") == "independent_scalar_call_core_equivalence"
                    and self._remaining_ms(context_record) <= 0):
                reject("E_HIA_BUDGET", "context expired while consuming scalar Core equivalence", "verification")
        if arm64_budget is not None:
            arm64_budget.check()
            if self._remaining_ms(context_record) <= 0:
                reject("E_HIA_BUDGET", "frozen context deadline expired during retained ARM proof consumption", "verification")
        self._raw_intake_budget(context_record)
        if word64 and self._remaining_ms(context_record) <= 0:
            reject("E_HIA_BUDGET", "frozen context expired during retained word64 proof consumption", "verification")
        return record

    def _replay_verification(self, response, arguments):
        """Observe an original result only if its complete scope remains valid."""
        try:
            validate(response, self.tools["hia_verify"]["outputSchema"], "replayed verification")
        except AgentRejected as exc:
            reject("E_HIA_PROOF_SCOPE", "cached proof lacks current scope; rerun verification with a fresh request key: " + str(exc), "verification")
        if self._installation_identity() != self.identities:
            reject("E_HIA_IMPLEMENTATION_STALE", "installed implementation changed during verification replay")
        result = response["result"]
        retained = self._verification(result["verification_receipt"], arguments["context"], arguments["candidate"])
        if (result["candidate"] != retained["candidate"] or result["subject"] != retained["subject"]
                or result["checks"] != retained["checks"] or retained["subject"] != arguments["subject"]
                or retained["base_program"] != arguments["base_program"]
                or retained["validation_profile"] != arguments["validation_profile"]
                or [check["claim"] for check in retained["checks"]] != arguments["claims"]):
            reject("E_HIA_PROOF_SCOPE", "cached proof differs from the original subject or retained conclusion; rerun verification with a fresh request key", "verification")
        expected_fields = self._selected_proof_fields()
        for name in ("hosted_scalar_object_proof_profile", "hosted_scalar_object_owner_profile",
                     "typed_scalar_workspace_profile", "complete_pipeline_source_profile", "target_triple", "object_format"):
            if ((name in result) != (name in expected_fields)
                    or name in expected_fields and result[name] != expected_fields[name]):
                reject("E_HIA_PROOF_SCOPE", "cached ARM proof selection or target differs", "verification")
        if self.complete_pipeline_source is not None and self._remaining_ms(self._context(arguments["context"])) <= 0:
            reject("E_HIA_BUDGET", "frozen context deadline expired before pipeline proof replay publication", "verification")
        if (self._hosted_scalar_proof() or self.typed_workspace is not None) and self._remaining_ms(self._context(arguments["context"])) <= 0:
            reject("E_HIA_BUDGET", "frozen context deadline expired before ARM proof replay publication", "verification")

        if (self._word64_profile_selection(arguments["validation_profile"]) is not None
                and self._remaining_ms(self._context(arguments["context"])) <= 0):
            reject("E_HIA_BUDGET", "frozen context expired before word64 proof replay publication", "verification")

    def _compile(self, program, kind, machine_plan, timeout_ms, *, foreign_buffer_exports=()):
        if self.complete_pipeline_source is not None:
            reject("E_HIA_COMPLETE_PIPELINE_PROFILE", "complete pipeline requires its retained candidate; no direct-emitter fallback", "codegen")
        if self.typed_workspace is not None:
            reject("E_HIA_TYPED_WORKSPACE_PROFILE", "Typed compilation requires its retained original workspace; no direct-emitter fallback", "codegen")
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import compile_leaf
            return compile_leaf(self, program, kind, machine_plan, timeout_ms,
                                foreign_buffer_exports=foreign_buffer_exports)
        if timeout_ms <= 0:
            reject("E_HIA_BUDGET", "frozen context deadline expired before emission", "codegen")
        if self.hosted_scalar is not None:
            return self._compile_hosted_scalar(program, kind, machine_plan, timeout_ms,
                                                foreign_buffer_exports=foreign_buffer_exports)
        if self.producer is not None:
            if self._selfhost_shared():
                return self._compile_selfhost_shared(program, kind, machine_plan, timeout_ms,
                                                     foreign_buffer_exports=foreign_buffer_exports)
            return self._compile_selfhost(program, kind, machine_plan, timeout_ms,
                                          foreign_buffer_exports=foreign_buffer_exports)
        from .hia_program_native import emit_program_machine, compile_program_machine
        deadline = time.monotonic() + timeout_ms / 1000
        image = emit_program_machine(program, machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)
        object_bytes = image.object_bytes
        if type(object_bytes) is not bytes:
            reject("E_HIA_RECEIPT_BINDING", "emission did not produce immutable object bytes", "codegen")
        commands = []
        with tempfile.TemporaryDirectory(prefix="build-", dir=self.store.root) as directory:
            output = Path(directory) / ("program.o" if kind == "object" else "program.so")
            result = compile_program_machine(image, program=program, output=output, kind=kind,
                linker="ld", command_log=commands, machine_plan=machine_plan, parent_death_guard=True,
                timeout_seconds=min(3600, max(0, deadline - time.monotonic())))
            data = output.read_bytes()
        result.pop("output", None)
        result["commands"] = commands
        if (result.get("object_sha256") != sha256(object_bytes).hexdigest()
                or result.get("core_sha256") != program.sha256
                or result.get("artifact_sha256") != sha256(data).hexdigest()
                or kind == "object" and data != object_bytes):
            reject("E_HIA_RECEIPT_BINDING", "native build metadata differs from the actual emitted bytes", "codegen")
        result["object_artifact"] = self.store.put(object_bytes, "build-object", {
            "schema": "hepta.hia.agent.build-object.v1", "core_sha256": program.sha256,
            "machine_plan_sha256": result["machine_plan_sha256"], "installation": self.identities})
        return data, result

    def _compile_hosted_scalar(self, program, kind, machine_plan, timeout_ms, *, foreign_buffer_exports=()):
        deadline = time.monotonic() + timeout_ms / 1000
        with tempfile.TemporaryDirectory(prefix="hosted-arm64-object-", dir=self.store.root) as directory:
            output = Path(directory) / "program.o"
            raw = self.hosted_scalar.build(program, output, kind=kind, machine_plan=machine_plan,
                foreign_buffer_exports=foreign_buffer_exports,
                timeout_seconds=min(3600, deadline - time.monotonic()))
            data = output.read_bytes()
        raw.pop("output", None)
        inventory = self.hosted_scalar.check_receipt(raw, program, data)
        producer = self.hosted_scalar.description()
        if time.monotonic() >= deadline:
            reject("E_HIA_BUDGET", "frozen context deadline expired during hosted ARM64 object emission", "codegen")
        object_artifact = self.store.put(data, "build-object", {
            "schema": self.hosted_scalar.object_schema, "core_sha256": program.sha256,
            "machine_plan_sha256": None, "installation": self.identities, "producer": producer})
        return data, {"schema": self.hosted_scalar.build_schema, "kind": "object",
            "core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "implementation_sha256": self.identities["backend_sha256"],
            "producer": producer, "producer_receipt": raw, "object_inventory": inventory,
            **self._hosted_scalar_fields(), "foreign_buffer_exports": [],
            "machine_plan_sha256": None, "object_artifact": object_artifact,
            "object_sha256": sha256(data).hexdigest(), "artifact_sha256": sha256(data).hexdigest(),
            "commands": [], "target_execution_observed": False}

    def _compile_selfhost(self, program, kind, machine_plan, timeout_ms, *, foreign_buffer_exports=()):
        deadline = time.monotonic() + timeout_ms / 1000
        from .hia_compiler_producer import require_agent_selfhost_core
        program = getattr(self.producer, "require_core", require_agent_selfhost_core)(program)
        with tempfile.TemporaryDirectory(prefix="selfhost-build-", dir=self.store.root) as directory:
            output = Path(directory) / "program.o"
            raw = self.producer.build(program, output, kind=kind, machine_plan=machine_plan,
                foreign_buffer_exports=foreign_buffer_exports,
                timeout_seconds=min(3600, deadline - time.monotonic()))
            data = output.read_bytes()
        raw.pop("output", None)
        self.producer.check_receipt(raw, program, data)
        producer = self.producer.description()
        if time.monotonic() >= deadline:
            reject("E_HIA_BUDGET", "frozen context deadline expired during selfhost emission", "codegen")
        object_artifact = self.store.put(data, "build-object", {
            "schema": "hepta.hia.agent.build-object.v2", "core_sha256": program.sha256,
            "machine_plan_sha256": None, "installation": self.identities, "producer": producer})
        return data, {"schema": "hepta.hia.agent.selfhost-build.v1",
            "kind": "object", "core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "implementation_sha256": self.identities["backend_sha256"],
            "producer": producer, "producer_receipt": raw, "foreign_buffer_exports": [],
            "machine_plan_sha256": None, "object_artifact": object_artifact,
            "object_sha256": raw["object_sha256"], "artifact_sha256": raw["artifact_sha256"],
            "commands": []}

    def _compile_selfhost_shared(self, program, kind, machine_plan, timeout_ms, *, foreign_buffer_exports=()):
        if (not self._selfhost_shared() or kind != "shared" or machine_plan is not None
                or foreign_buffer_exports != ()):
            reject("E_HIA_SELFHOST_PROFILE", "the selected shared profile admits canonical pure-u8 shared output only", "codegen")
        from .hia_selfhost_scalar_shared import build_verified_selfhost_scalar_shared
        deadline = time.monotonic() + timeout_ms / 1000
        with tempfile.TemporaryDirectory(prefix="selfhost-shared-build-", dir=self.store.root) as directory:
            output, query_directory = Path(directory) / "program.so", Path(directory) / "queries"
            linked = build_verified_selfhost_scalar_shared(program, output,
                manifest=self.producer.manifest, manifest_sha256=self.producer.selection.sha256,
                selected_producer=self.producer, timeout_seconds=min(60, deadline - time.monotonic()),
                query_directory=query_directory)
            data, object_bytes = output.read_bytes(), bytes.fromhex(linked["object_bytes_hex"])
            queries = [{"name": path.name, "sha256": sha256(path.read_bytes()).hexdigest(),
                        "artifact": self.store.put(path.read_bytes(), "machine-validation-query")}
                       for path in sorted(query_directory.glob("*.smt2"))]
        linked.pop("output", None)
        producer = self.producer.description()
        self.producer.check_receipt(linked["producer_receipt"], program, object_bytes)
        if (linked["object_sha256"] != sha256(object_bytes).hexdigest()
                or linked["artifact_sha256"] != sha256(data).hexdigest()
                or len(queries) != 5 or time.monotonic() >= deadline):
            reject("E_HIA_RECEIPT_BINDING", "shared object/final proof or original build deadline differs", "codegen")
        object_artifact = self.store.put(object_bytes, "build-object", {
            "schema": "hepta.hia.agent.build-object.v2", "core_sha256": program.sha256,
            "machine_plan_sha256": None, "installation": self.identities, "producer": producer})
        return data, {"schema": "hepta.hia.agent.selfhost-shared-build.v1", "kind": "shared",
            "core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "implementation_sha256": self.identities["backend_sha256"],
            "producer": producer, "producer_receipt": linked["producer_receipt"],
            "delivery_profile": SELFHOST_SCALAR_SHARED_DELIVERY,
            "build_deadline_met": True,
            "linked_receipt": self.store.json(linked, "selfhost-linked-receipt"),
            "linked_validation_queries": queries,
            "foreign_buffer_exports": [], "machine_plan_sha256": None,
            "object_artifact": object_artifact, "object_sha256": sha256(object_bytes).hexdigest(),
            "artifact_sha256": sha256(data).hexdigest(), "commands": linked["commands"]}

    def _hia_emit(self, args):
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import emit_candidate
            return emit_candidate(self, args)
        if self.typed_workspace is not None:
            from .hia_typed_workspace_agent import emit_candidate
            return emit_candidate(self, args)
        if args["output_kind"] == "executable":
            reject("E_HIA_TYPED_WORKSPACE_PROFILE", "executable output requires the explicit Typed workspace producer", "codegen")
        self._profile(args["backend_profile"], "backend")
        context = self._context(args["context"])
        program, raw_intake, original_raw = self._program(args["candidate"], with_intake=True)
        if self._module_json_intake() and args["verification_receipts"]:
            # One full five-stage intake already completed for this request.
            # Recheck its exact bytes and owners while consuming every retained
            # receipt, rather than executing the same JSON/Core owners again
            # for each receipt. The reader expires before compilation begins.
            intake_identity = (self.producer, self.producer.json_owner, wire(args["candidate"]),
                original_raw, program.canonical_bytes, program.structured_bytes, wire(raw_intake))
            with self._admitted_program_reader(args["candidate"], program, original_raw,
                                              raw_intake, intake_identity) as reader:
                for ref in args["verification_receipts"]:
                    self._verification(ref, args["context"], args["candidate"], program_reader=reader)
        else:
            for ref in args["verification_receipts"]:
                self._verification(ref, args["context"], args["candidate"])
        codegen, plan = args["codegen"], None
        if self.scalar_call_execution is not None:
            from .hia_agent_scalar_call_execution import admit_program
            admit_program(program)
            if codegen["kind"] != "canonical" or args["output_kind"] != "shared" or context.get("foreign_buffer_exports", []):
                reject("E_HIA_EXECUTION_PROFILE", "scalar-call execution requires canonical nontrapping shared scalar output", "codegen")
        if self.hosted_scalar is not None and (codegen["kind"] != "canonical" or args["output_kind"] != "object"):
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "the selected hosted ARM64 producer accepts canonical objects only", "codegen")
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import admit_emit
            plan = admit_emit(self, args, program)
        elif codegen["kind"] == "explicit_scalar_leaf":
            reject("E_HIA_SELFHOST_PROFILE", "explicit scalar leaf plans require the administrator's leaf profile", "codegen")
        elif self.producer is not None:
            selected_kind = "shared" if self._selfhost_shared() else "object"
            if codegen["kind"] != "canonical" or args["output_kind"] != selected_kind:
                reject("E_HIA_SELFHOST_PROFILE", "selfhost output differs from the selected canonical delivery profile", "codegen")
        if codegen["kind"] == "canonical":
            self._profile(codegen["lowering_profile"], "lowering")
        elif codegen["kind"] != "explicit_scalar_leaf":
            self._profile(codegen["plan_profile"], "plan")
            plan, _ = self.store.get_json(codegen["plan"])
            validate(plan, PLAN_SCHEMA, "machine_plan")
            receipt = self._verification(codegen["verification_receipt"], args["context"], args["candidate"])
            expected_subject = {"kind": "agent_machine_plan", "backend_profile": args["backend_profile"],
                                "plan_profile": codegen["plan_profile"], "plan": codegen["plan"]}
            if receipt["subject"] != expected_subject or not any(c["claim"] == "lowering_refinement" and c["status"] == "proved" for c in receipt["checks"]):
                reject("E_HIA_PLAN_RECEIPT", "plan lacks an exact subject-bound qualified layout receipt", "codegen")
        exports = tuple(map(tuple, context.get("foreign_buffer_exports", [])))
        data, native_build = self._compile(program, args["output_kind"], plan, self._remaining_ms(context),
                                          **({"foreign_buffer_exports": exports} if exports else {}))
        if (self._scalar_delivery() or self.hosted_scalar is not None) and self._remaining_ms(context) <= 0:
            reject("E_HIA_BUDGET", "frozen shared-delivery deadline expired before artifact publication", "codegen")
        metadata = {"context": args["context"], "candidate": args["candidate"],
            "core_sha256": program.sha256, "output_kind": args["output_kind"], "codegen": codegen,
            "machine_plan": plan, "installation": self.identities, "signatures": _signatures(program, exports),
            "foreign_buffer_exports": [list(pair) for pair in exports],
            "object_artifact": native_build["object_artifact"], "object_sha256": native_build["object_sha256"]}
        metadata.update(self._raw_intake_fields(
            raw_intake, original_raw, program, args["candidate"]))
        self._raw_intake_budget(context)
        if self.producer is not None:
            metadata["producer"] = native_build["producer"]
        if self.hosted_scalar is not None:
            metadata.update(producer=native_build["producer"], **self._hosted_scalar_fields())
        if self._scalar_delivery():
            metadata["delivery_profile"] = self.producer.delivery_profile
        if self._checked_execution():
            SUBJECT_SCHEMA = self._execution_owner().SUBJECT_SCHEMA
            metadata["execution_profile"] = self._execution_profile()
            subject = {"schema": SUBJECT_SCHEMA, **metadata, "input_sha256": program.input_sha256,
                "final_image_sha256": sha256(data).hexdigest(), "native_build": native_build}
            metadata["execution_subject"] = self.store.json(subject, ("scalar-call-execution-subject"
                if self.scalar_call_execution is not None else "selfhost-execution-subject"))
        artifact = self.store.put(data, "native", metadata)
        receipt = self.store.json({"schema": (self.hosted_scalar.receipt_schema if self.hosted_scalar is not None
                                             else "hepta.hia.agent.build.v1" if self.producer is None
                                             else "hepta.hia.agent.build.v3" if self._scalar_delivery()
                                             else "hepta.hia.agent.build.v2"), **metadata,
            "native_artifact": artifact, "native_build": native_build,
            "backend_profile": args["backend_profile"], "target_profile": context["target_profile"],
            "verification_receipts": args["verification_receipts"]}, "build-receipt")
        if self._scalar_delivery() or self.hosted_scalar is not None:
            self._build_inputs(receipt, args["context"], artifact)
        if (self._scalar_delivery() or self.hosted_scalar is not None) and self._remaining_ms(context) <= 0:
            reject("E_HIA_BUDGET", "frozen shared-delivery deadline expired before result publication", "codegen")
        return {"candidate": args["candidate"], "native_artifact": artifact, "build_receipt": receipt,
            "backend_profile": args["backend_profile"], "target_profile": context["target_profile"],
            "codegen_backend": (self.hosted_scalar.codegen_backend if self.hosted_scalar is not None else
                                "hia-direct" if self.producer is None else "hia-selfhost"),
            "llvm_codegen_used": False, "external_assembler_used": False,
            "linker_used": args["output_kind"] == "shared", "native_execution_observed": False, "adopted": False,
            **self._hosted_scalar_fields(),
            **({"selfhost_delivery_profile": self.producer.delivery_profile} if self._scalar_delivery() else {})}

    def _native(self, ref, context=None, *, program_reader=None):
        data, metadata = self.store.get(ref, kind="native")
        if metadata["installation"] != self.identities or context is not None and metadata["context"] != context:
            reject("E_HIA_RECEIPT_BINDING", "native artifact belongs to a different context or implementation")
        program = (self._program(metadata["candidate"]) if program_reader is None
                   else program_reader(metadata["candidate"]))
        retained_context = self._context(metadata["context"])
        exports = tuple(map(tuple, retained_context.get("foreign_buffer_exports", [])))
        if (metadata["core_sha256"] != program.sha256 or _signatures(program, exports) != metadata["signatures"]
                or metadata.get("foreign_buffer_exports", []) != [list(pair) for pair in exports]):
            reject("E_HIA_RECEIPT_BINDING", "native artifact's admitted Core identity differs")
        return data, metadata, program

    def _build_receipt(self, ref, context, artifact, *, program_reader=None):
        return self._build_inputs(ref, context, artifact,
            **({"program_reader": program_reader} if program_reader is not None else {}))[0]

    def _build_inputs(self, ref, context, artifact, *, program_reader=None):
        """Capture and validate one immutable Core/object/final build observation."""
        if self.complete_pipeline_source is not None:
            from .hia_complete_pipeline_agent import read_build
            return read_build(self, ref, context, artifact)
        if self.typed_workspace is not None:
            from .hia_typed_workspace_agent import read_build
            return read_build(self, ref, context, artifact)
        record, _ = self.store.get_json(ref, kind="build-receipt")
        if (record["context"] != context or record["native_artifact"] != artifact or record["installation"] != self.identities
                or record.get("target_profile") != self.profiles["target"]
                or record.get("backend_profile") != self.profiles["backend"]):
            reject("E_HIA_RECEIPT_BINDING", "build receipt belongs to a different native subject")
        data, metadata, program = self._native(artifact, context,
            **({"program_reader": program_reader} if program_reader is not None else {}))
        object_bytes = self._validate_native_build(record, data, metadata, program)
        if self._selfhost_shared():
            self._check_selfhost_shared_build(ref, record, program, object_bytes, data)
        elif self._selfhost_leaf():
            from .hia_agent_leaf_service import check_shared_build
            check_shared_build(self, ref, record, program, object_bytes, data)
        return record, data, object_bytes, program

    def _validate_native_build(self, record, data, metadata, program):
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import validate_build
            return validate_build(self, record, data, metadata, program)
        """Validate exact immutable build inputs, without inventing a receipt."""
        if any(record.get(name) != value for name, value in metadata.items()):
            reject("E_HIA_RECEIPT_BINDING", "build record differs from retained native metadata")
        built = record.get("native_build")
        expected_schema = (self.hosted_scalar.receipt_schema if self.hosted_scalar is not None else
                           "hepta.hia.agent.build.v1" if self.producer is None else
                           "hepta.hia.agent.build.v3" if self._selfhost_shared() else
                           "hepta.hia.agent.build.v2")
        if record.get("schema") != expected_schema:
            reject("E_HIA_RECEIPT_BINDING", "build receipt schema differs from the selected producer")
        if (type(built) is not dict or type(record.get("object_artifact")) is not dict
                or record["object_artifact"] != built.get("object_artifact")
                or record.get("object_sha256") != built.get("object_sha256")
                or built.get("core_sha256") != program.sha256
                or built.get("input_sha256") != program.input_sha256
                or built.get("implementation_sha256") != self._build_implementation_identity()
                or built.get("kind") != record["output_kind"]
                or built.get("foreign_buffer_exports") != record.get("foreign_buffer_exports", [])
                or built.get("artifact_sha256") != sha256(data).hexdigest()):
            reject("E_HIA_RECEIPT_BINDING", "build record differs from actual artifact bytes")
        object_bytes, object_metadata = self.store.get(record["object_artifact"], kind="build-object")
        expected_metadata = {"schema": "hepta.hia.agent.build-object.v1", "core_sha256": program.sha256,
            "machine_plan_sha256": built.get("machine_plan_sha256"), "installation": self.identities}
        if self.producer is not None:
            producer = self.producer.description()
            shared = self._selfhost_shared()
            if (record.get("producer") != producer or built.get("producer") != producer
                    or record["output_kind"] != ("shared" if shared else "object")
                    or record["machine_plan"] is not None
                    or record["codegen"]["kind"] != "canonical"
                    or built.get("machine_plan_sha256") is not None
                    or built.get("foreign_buffer_exports") != []
                    or built.get("schema") != ("hepta.hia.agent.selfhost-shared-build.v1" if shared
                                                else "hepta.hia.agent.selfhost-build.v1")):
                reject("E_HIA_RECEIPT_BINDING", "selfhost build does not match its selected producer profile")
            self.producer.check_receipt(built.get("producer_receipt"), program, object_bytes)
            expected_metadata.update(schema="hepta.hia.agent.build-object.v2", producer=producer)
        if self.hosted_scalar is not None:
            producer = self.hosted_scalar.description()
            if (record.get("producer") != producer or built.get("producer") != producer
                    or record["output_kind"] != "object" or record["machine_plan"] is not None
                    or record["codegen"]["kind"] != "canonical"
                    or record["codegen"].get("lowering_profile") != self.profiles["lowering"]
                    or built.get("machine_plan_sha256") is not None
                    or built.get("foreign_buffer_exports") != []
                    or built.get("schema") != self.hosted_scalar.build_schema
                    or built.get("commands") != [] or built.get("target_execution_observed") is not False
                    or not self._hosted_scalar_fields_match(record)
                    or not self._hosted_scalar_fields_match(built)):
                reject("E_HIA_RECEIPT_BINDING", "hosted ARM64 build differs from its selected finite producer")
            inventory = self.hosted_scalar.check_receipt(built.get("producer_receipt"), program, object_bytes)
            if built.get("object_inventory") != inventory:
                reject("E_HIA_RECEIPT_BINDING", "hosted ARM64 retained object inventory differs")
            original_raw, _ = self.store.get(record["candidate"])
            self._check_raw_intake(record.get("raw_core_intake_observation"),
                                   original_raw, program, record["candidate"])
            expected_metadata.update(schema=self.hosted_scalar.object_schema, producer=producer)
        if self._module_json_intake():
            original_raw, _ = self.store.get(record["candidate"])
            self._check_raw_intake(record.get("raw_core_intake_observation"),
                                   original_raw, program, record["candidate"])
        if (object_metadata != expected_metadata or sha256(object_bytes).hexdigest() != record["object_sha256"]
                or record["object_artifact"]["sha256"] != record["object_sha256"]
                or record["output_kind"] == "object" and object_bytes != data):
            reject("E_HIA_RECEIPT_BINDING", "retained object differs from its exact build binding")
        return object_bytes

    def _execution_inputs(self, artifact, context=None):
        if self.scalar_call_execution is not None:
            from .hia_agent_scalar_call_service import execution_inputs
            return execution_inputs(self, artifact, context)
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import execution_inputs
            return execution_inputs(self, artifact, context)
        """Recover either side's exact subject from its immutable native metadata."""
        from .hia_agent_selfhost_execution import (SUBJECT_SCHEMA, SUBJECT_KEYS, INPUT_SCHEMA,
                                                   admit_inputs, source_identity)
        from .hia_compiler_producer import selected_compiler_producer
        if (not self._selfhost_execution() or selected_compiler_producer() is not self.producer
                or self._installation_identity() != self.identities):
            reject("E_HIA_EXECUTION_PROFILE", "the original operator execution selection and installation are required", "execution")
        data, metadata, program = self._native(artifact, context)
        subject_ref = metadata.get("execution_subject")
        subject, _ = self.store.get_json(subject_ref, kind="selfhost-execution-subject")
        expected = {"schema": SUBJECT_SCHEMA,
            **{key: value for key, value in metadata.items() if key != "execution_subject"},
            "input_sha256": program.input_sha256, "final_image_sha256": sha256(data).hexdigest(),
            "native_build": subject.get("native_build") if type(subject) is dict else None}
        if (type(subject) is not dict or set(subject) != SUBJECT_KEYS or subject != expected
                or metadata.get("execution_profile") != SELFHOST_SCALAR_SHARED_EXECUTION):
            reject("E_HIA_EXECUTION_BINDING", "retained execution subject differs from native metadata", "execution")
        # This is a captured input descriptor, not a fabricated build-receipt
        # authority. The candidate still supplies its real build receipt; both
        # images independently retain their complete linked build inputs here.
        record = {"schema": "hepta.hia.agent.build.v3", **metadata, "native_build": subject["native_build"]}
        object_bytes = self._validate_native_build(record, data, metadata, program)
        self._selfhost_shared_validation(record, program, object_bytes, data)
        inputs = {"schema": INPUT_SCHEMA, "execution_profile": SELFHOST_SCALAR_SHARED_EXECUTION,
            "subject_ref": subject_ref, "subject": subject, "core": program.as_dict(),
            "object_bytes_hex": object_bytes.hex(), "source_identity": source_identity()}
        admit_inputs(inputs, data, metadata["signatures"])
        return inputs

    def _run_selfhost_execution(self, data, signatures, cases, *, execution_inputs, **options):
        if self.scalar_call_execution is not None:
            from .hia_agent_scalar_call_service import run_execution
            return run_execution(self, data, signatures, cases, execution_inputs=execution_inputs, **options)
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import run_execution
            return run_execution(self, data, signatures, cases, execution_inputs=execution_inputs, **options)
        from .hia_agent_runner import run_native_batch
        from .hia_agent_selfhost_execution import MODE
        started = time.monotonic_ns()
        outcome = run_native_batch(data, signatures, cases, _mode=MODE,
                                  _execution_inputs=execution_inputs, **options)
        queries = outcome.pop("_execution_queries", [])
        outcome["execution_queries"] = [{"name": row["name"], "sha256": row["sha256"],
            "artifact": self.store.put(row["data"], "machine-validation-query")} for row in queries]
        outcome["execution_subject"] = execution_inputs["subject_ref"]
        outcome["selfhost_execution_profile"] = SELFHOST_SCALAR_SHARED_EXECUTION
        outcome["wall_ns"] = str(max(int(outcome["wall_ns"]), time.monotonic_ns() - started))
        if int(outcome["wall_ns"]) >= int(options["timeout_ms"]) * 1_000_000:
            outcome["status"] = "budget_exceeded"
        return outcome

    def _check_execution_evaluation(self, evaluation, context):
        if self.scalar_call_execution is not None:
            from .hia_agent_scalar_call_service import check_execution_evaluation
            return check_execution_evaluation(self, evaluation, context)
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import check_execution_evaluation
            return check_execution_evaluation(self, evaluation, context)
        """Consume retained execution evidence; future loads always prove afresh."""
        from .hia_agent_selfhost_execution import check_report
        measurements, _ = self.store.get_json(evaluation["measurements"], kind="measurements")
        workload, _ = self.store.get_json(context["workload"])
        subjects = {}
        for label in ("baseline", "candidate"):
            artifact = evaluation[label + "_artifact"]
            inputs = self._execution_inputs(artifact, context["ref"])
            subjects[label] = inputs["subject_ref"]
            data, _metadata, program = self._native(artifact, context["ref"])
            run = measurements.get("native_runs", {}).get(label, {})
            normal = run.get("normal")
            if (type(normal) is not dict or normal.get("status") != "returned"
                    or normal.get("termination_confirmed") is not True or run.get("traps") != []
                    or normal.get("execution_subject") != inputs["subject_ref"]
                    or normal.get("selfhost_execution_profile") != SELFHOST_SCALAR_SHARED_EXECUTION):
                reject("E_HIA_EXECUTION_BINDING", "adoption lacks complete exact selfhost execution evidence", "adoption")
            queries = []
            for row in normal.get("execution_queries", []):
                raw, _ = self.store.get(row["artifact"], kind="machine-validation-query")
                queries.append({"name": row["name"], "sha256": row["sha256"], "data": raw})
            report = normal["report"]
            if (report.get("warmup") != int(workload["warmup_iterations"])
                    or report.get("repetitions") != int(workload["repetitions"])):
                reject("E_HIA_EXECUTION_BINDING", "execution evidence differs from the frozen workload", "adoption")
            if not check_report(report, inputs, bytes.fromhex(inputs["object_bytes_hex"]),
                    data, program, workload["cases"], queries, deadline_met=True):
                reject("E_HIA_EXECUTION_BINDING", "unproved execution cannot authorize adoption", "adoption")
        if (evaluation.get("selfhost_execution_profile") != SELFHOST_SCALAR_SHARED_EXECUTION
                or evaluation.get("execution_subjects") != subjects
                or measurements.get("selfhost_execution_profile") != SELFHOST_SCALAR_SHARED_EXECUTION
                or measurements.get("execution_subjects") != subjects
                or measurements.get("context") != context["ref"]
                or measurements.get("workload") != context["workload"]
                or any(measurements.get(label + "_artifact") != evaluation[label + "_artifact"]
                       for label in ("baseline", "candidate"))):
            reject("E_HIA_EXECUTION_BINDING", "evaluation does not bind both immutable execution subjects", "adoption")

    def _selfhost_shared_validation(self, record, program, object_bytes, final_bytes):
        """Check the retained linked observation without granting execution."""
        from .hia_selfhost_scalar_shared import PROFILE, _source_identity
        from .hia_program_selfhost import TARGET
        from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT, bind_selfhost_scalar_artifact
        built = record["native_build"]
        if (record.get("delivery_profile") != SELFHOST_SCALAR_SHARED_DELIVERY
                or built.get("delivery_profile") != SELFHOST_SCALAR_SHARED_DELIVERY
                or built.get("build_deadline_met") is not True):
            reject("E_HIA_RECEIPT_BINDING", "shared delivery identity or original build deadline differs")
        linked, _ = self.store.get_json(built.get("linked_receipt"), kind="selfhost-linked-receipt")
        expected = {"schema": "hepta.hia.selfhost-scalar-shared-build.v1", "ok": True,
            "profile": PROFILE, "target": TARGET, "kind": "shared",
            "status": "independently_smt_validated_not_executed", "artifact_layout": SELFHOST_SCALAR_LAYOUT,
            "core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "object_sha256": sha256(object_bytes).hexdigest(), "object_bytes": len(object_bytes),
            "object_bytes_hex": object_bytes.hex(), "artifact_sha256": sha256(final_bytes).hexdigest(),
            "artifact_bytes": len(final_bytes), "exports": sorted(program.scalar_entrypoints),
            "producer": self.producer.description(), "producer_receipt": built["producer_receipt"],
            "source_identity": _source_identity(), "commands": built.get("commands"),
            "flags": ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
                      "-z", "now", "--build-id=none", "--hash-style=both"],
            "claims": {"native_compiler_executed": True, "python_emitter_used": False,
                "fallback_used": False, "external_assembler_used": False, "external_linker_used": True,
                "fresh_independent_actual_byte_validation": True, "generated_program_executed": False,
                "actual_loaded_bytes_observed": False, "serialized_receipt_authorizes_execution": False,
                "whole_worker_self_hosted": False, "whole_language_soundness_proved": False,
                "loaded_python_correspondence_proved": False, "mcp_profile_enabled": True,
                "production_activated": False}}
        if (type(linked) is not dict or any(linked.get(key) != value for key, value in expected.items())
                or "output" in linked or type(linked.get("validation")) is not dict):
            reject("E_HIA_RECEIPT_BINDING", "linked receipt differs from the retained object, final image or selected producer")
        validation = linked["validation"]
        try:
            binding = bind_selfhost_scalar_artifact(object_bytes, final_bytes, expected["exports"][0])
        except ValueError as exc:
            reject("E_HIA_RECEIPT_BINDING", "retained selfhost shared bytes fail their independent layout: " + str(exc))
        if validation.get("image_binding") != binding["binding"]:
            reject("E_HIA_RECEIPT_BINDING", "linked proof does not bind the complete retained body and wrapper")
        self._check_machine_queries(built.get("linked_validation_queries"), validation)
        return validation

    def _check_selfhost_shared_build(self, ref, record, program, object_bytes, final_bytes):
        from .hia_selfhost_shared_proof import consume
        validation = self._selfhost_shared_validation(record, program, object_bytes, final_bytes)
        built = record["native_build"]
        subject = {"candidate_core_sha256": program.sha256,
                   "native_artifact": record["native_artifact"], "build_receipt": ref}
        evidence = {"method": SELFHOST_SHARED_METHOD, "outcome": "proved",
            "profile": validation.get("profile"), "service_profile": SELFHOST_SHARED_SERVICE_PROFILE,
            "delivery_profile": SELFHOST_SCALAR_SHARED_DELIVERY,
            "artifact_binding": self._native_refinement_binding(subject, record, program, object_bytes, final_bytes),
            "source_identity": validation.get("source_identity"),
            "checker_sha256": digest(validation.get("source_identity")),
            "solver": validation.get("solver"), "validation": validation,
            "deadline_met": built["build_deadline_met"]}
        consume("proved", subject, evidence)

    @staticmethod
    def _native_refinement_binding(subject, built, program, object_bytes, final_bytes, *,
                                   scalar_calls=False, word64_origin=None, word64_calls=False):
        binding = {"candidate_core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "native_artifact": subject["native_artifact"], "build_receipt": subject["build_receipt"],
            "object_artifact": built["object_artifact"], "object_sha256": sha256(object_bytes).hexdigest(),
            "final_image_sha256": sha256(final_bytes).hexdigest(), "output_kind": built["output_kind"],
            "entry_symbols": [fn["name"] for fn in program.as_dict()["functions"]],
            "foreign_buffer_exports": built["native_build"].get("foreign_buffer_exports")}
        if word64_origin is not None:
            if (word64_origin["context"] != built["context"]
                    or word64_origin["foreign_buffer_exports"] != binding["foreign_buffer_exports"]):
                reject("E_HIA_PROOF_SCOPE", "word64 build differs from its frozen foreign origin", "verification")
            binding.update(core_schema=program.as_dict()["schema"], profile_version=3,
                           foreign_buffer_context=word64_origin["context"],
                           foreign_buffer_workload=word64_origin["workload"])
        if word64_calls:
            from .hia_safe_core import WORD64_CALL_LAYOUT
            if word64_origin is None:
                reject("E_HIA_PROOF_SCOPE", "word64 calls require the original frozen foreign origin", "verification")
            binding.update(entry_symbols=[row[0] for row in word64_origin["foreign_buffer_exports"]],
                           function_symbols=[fn["name"] for fn in program.as_dict()["functions"]],
                           artifact_layout=WORD64_CALL_LAYOUT)
        elif scalar_calls:
            from .hia_safe_core import SCALAR_CALL_LAYOUT
            document = program.as_dict()
            binding.update(entry_symbols=list(document.get("exports", [])),
                           function_symbols=[fn["name"] for fn in document["functions"]],
                           artifact_layout=SCALAR_CALL_LAYOUT)
        elif built.get("delivery_profile") == SELFHOST_SCALAR_SHARED_DELIVERY:
            from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
            binding.update(delivery_profile=SELFHOST_SCALAR_SHARED_DELIVERY,
                           artifact_layout=SELFHOST_SCALAR_LAYOUT)
        elif built.get("delivery_profile") == SELFHOST_SCALAR_LEAF_DELIVERY:
            from .hia_safe_core_leaf_elf import LEAF_LAYOUT
            binding.update(delivery_profile=SELFHOST_SCALAR_LEAF_DELIVERY,
                           artifact_layout=LEAF_LAYOUT,
                           machine_plan_sha256=built["native_build"].get("machine_plan_sha256"))
        return binding

    def _independent_native_refinement(self, args, program, context, *, arm64_budget=None):
        if self.hosted_scalar is not None:
            return self._arm64_object_refinement(args, program, context, budget=arm64_budget)
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import independent_refinement
            return independent_refinement(self, args, program, context)
        from .hia_safe_core import (ARTIFACT_PROFILE, ARTIFACT_OBLIGATIONS, SafeCoreRejected,
            _profile, _checker_source_identity, validate_safe_core_artifact)
        selected_shared = self._selfhost_shared()
        selected_calls = args["validation_profile"] == self.profiles.get("validation_scalar_calls")
        word64_selection = self._word64_profile_selection(args["validation_profile"])
        selected_word64 = word64_selection is not None
        selected_word64_calls = word64_selection == "validation_word64_calls"
        word64_origin = None
        if selected_word64:
            from .hia_word64_proof import frozen_origin
            word64_origin = frozen_origin(self.store, context)
        method, service_profile, artifact_profile, domain = (
            SAFE_CORE_METHOD, SAFE_CORE_SERVICE_PROFILE, ARTIFACT_PROFILE, SAFE_CORE_DOMAIN)
        validation_options = {}
        if selected_word64:
            from .hia_safe_core import ARTIFACT_PROFILE_V3
            method, service_profile, artifact_profile, domain = (
                WORD64_METHOD, WORD64_SERVICE_PROFILE, ARTIFACT_PROFILE_V3, WORD64_DOMAIN)
            validation_options.update(profile_version=3,
                foreign_buffer_exports=tuple(map(tuple, word64_origin["foreign_buffer_exports"])))
        if selected_word64_calls:
            from .hia_safe_core import WORD64_CALL_ARTIFACT_PROFILE, WORD64_CALL_LAYOUT
            from .hia_word64_proof import CALL_SERVICE_PROFILE, CALL_DOMAIN
            service_profile, artifact_profile, domain = (
                CALL_SERVICE_PROFILE, WORD64_CALL_ARTIFACT_PROFILE, CALL_DOMAIN)
            validation_options["artifact_layout"] = WORD64_CALL_LAYOUT
        if selected_calls:
            from .hia_safe_core import SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_LAYOUT
            method, service_profile, artifact_profile, domain = (
                SCALAR_CALL_METHOD, SCALAR_CALL_SERVICE_PROFILE,
                SCALAR_CALL_ARTIFACT_PROFILE, SCALAR_CALL_DOMAIN)
            validation_options.update(profile_version=2, artifact_layout=SCALAR_CALL_LAYOUT)
        elif selected_shared:
            from .hia_safe_core import SELFHOST_SCALAR_ARTIFACT_PROFILE
            from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
            method, service_profile, artifact_profile, domain = (
                SELFHOST_SHARED_METHOD, SELFHOST_SHARED_SERVICE_PROFILE,
                SELFHOST_SCALAR_ARTIFACT_PROFILE, SELFHOST_SHARED_DOMAIN)
            validation_options["artifact_layout"] = SELFHOST_SCALAR_LAYOUT
        subject = args["subject"]
        built, final_bytes, object_bytes, retained = self._build_inputs(
            subject["build_receipt"], args["context"], subject["native_artifact"])
        if retained.sha256 != program.sha256:
            reject("E_HIA_RECEIPT_BINDING", "retained machine subject differs from the requested Core", "verification")
        identity = _checker_source_identity()
        evidence = {"method": method, "profile": artifact_profile,
            "service_profile": service_profile,
            "artifact_binding": self._native_refinement_binding(subject, built, program, object_bytes, final_bytes,
                                                                 scalar_calls=selected_calls,
                                                                 word64_origin=word64_origin,
                                                                 word64_calls=selected_word64_calls),
            "source_identity": identity, "checker_sha256": digest(identity), "solver": None,
            "validation": None, "queries": [], "deadline_met": False}
        if selected_shared:
            evidence["delivery_profile"] = SELFHOST_SCALAR_SHARED_DELIVERY

        def finish(status, reason=None):
            evidence["outcome"] = status
            if reason is not None:
                evidence["reason"] = reason
            return status, domain, evidence

        if built["output_kind"] != "shared" or (not selected_word64
                and built["native_build"].get("foreign_buffer_exports") != []):
            return finish("unsupported", "Agent machine validation admits final shared ELF with scalar entries only")
        try:
            if selected_word64_calls:
                from .hia_safe_core import _word64_call_profile
                _word64_call_profile(program, validation_options["foreign_buffer_exports"])
            elif selected_word64:
                _profile(program, **validation_options)
            elif selected_calls:
                from .hia_safe_core import _scalar_call_profile
                _scalar_call_profile(program)
            elif selected_shared:
                from .hia_selfhost_scalar_shared import _admit
                _admit(program)
            else:
                _profile(program, foreign_buffer_exports=())
        except SafeCoreRejected as exc:
            return finish("unsupported", str(exc))
        except ValueError as exc:
            if not selected_shared:
                raise
            return finish("unsupported", str(exc))
        remaining = min(60000, self._remaining_ms(context))
        if remaining < 100:
            return finish("unknown", "less than the minimum 100 ms remains in the frozen verification budget")
        status, reason = "unknown", None
        with tempfile.TemporaryDirectory(prefix="machine-proof-", dir=self.store.root) as directory:
            query_directory = Path(directory) / "queries"
            try:
                evidence["validation"] = validate_safe_core_artifact(program, object_bytes, final_bytes,
                    timeout_ms=remaining, query_directory=query_directory, **validation_options)
                status = "proved"
            except SafeCoreRejected as exc:
                evidence["validation"] = exc.validation
                counterexample = exc.counterexample
                violation_names = {name for name, expected in ARTIFACT_OBLIGATIONS if expected == "unsat"}
                if (type(counterexample) is dict and counterexample.get("obligation") in violation_names
                        and type(exc.validation) is dict and exc.validation.get("status") == "refuted"):
                    status = "refuted"
                    evidence["counterexample"] = counterexample
                reason = str(exc)
            except ValueError as exc:
                status, reason = "unsupported", str(exc)
            validation = evidence["validation"]
            if validation is not None:
                evidence["solver"] = validation["solver"]
            for path in sorted(query_directory.glob("*.smt2")):
                data = path.read_bytes()
                evidence["queries"].append({"name": path.name, "sha256": sha256(data).hexdigest(),
                    "artifact": self.store.put(data, "machine-validation-query")})
        evidence["deadline_met"] = self._remaining_ms(context) > 0
        if not evidence["deadline_met"]:
            status, reason = "unknown", "the frozen context deadline expired before proof publication"
        return finish(status, reason)

    def _check_native_refinement_evidence(self, evidence, subject, context, program, *, arm64_budget=None,
                                          scalar_calls=False, word64=False, word64_calls=False):
        if evidence.get("method") == "arm64-scalar-supplied-object-smt-v1":
            if not self._hosted_scalar_proof():
                reject("E_HIA_PROOF_SCOPE", "ARM object proof is not explicitly selected", "verification")
            from .hia_arm64_object_proof import check_retained
            binding, _, object_bytes = self._arm64_object_proof_inputs(subject, context, program)
            check_retained(self.store, evidence, binding, object_bytes, budget=arm64_budget)
            return
        if self._selfhost_leaf():
            from .hia_agent_leaf_service import check_native_refinement_evidence
            return check_native_refinement_evidence(self, evidence, subject, context, program)
        if subject.get("kind") != "native_artifact":
            reject("E_HIA_PROOF_SCOPE", "independent machine evidence requires its exact native subject", "verification")
        built, final_bytes, object_bytes, retained = self._build_inputs(
            subject["build_receipt"], context, subject["native_artifact"])
        word64_origin = None
        if word64:
            from .hia_word64_proof import frozen_origin
            word64_origin = frozen_origin(self.store, self._context(context))
        expected = self._native_refinement_binding(subject, built, retained, object_bytes, final_bytes,
                                                  scalar_calls=scalar_calls, word64_origin=word64_origin,
                                                  word64_calls=word64_calls)
        method = (WORD64_METHOD if word64 else SCALAR_CALL_METHOD if scalar_calls else
                  SELFHOST_SHARED_METHOD if self._selfhost_shared() else SAFE_CORE_METHOD)
        if (evidence.get("method") != method or program.sha256 != retained.sha256
                or evidence.get("artifact_binding") != expected):
            reject("E_HIA_PROOF_SCOPE", "machine evidence differs from retained Core/object/final build bytes", "verification")
        if word64:
            from .hia_word64_proof import CALL_SERVICE_PROFILE
            chosen = CALL_SERVICE_PROFILE if word64_calls else WORD64_SERVICE_PROFILE
            if evidence.get("service_profile") != chosen:
                reject("E_HIA_PROOF_SCOPE", "word64 evidence differs from the explicitly issued profile", "verification")
        validation = evidence.get("validation")
        if type(validation) is dict:
            if word64:
                from .hia_safe_core import _profile
                try:
                    exports = tuple(map(tuple, word64_origin["foreign_buffer_exports"]))
                    if word64_calls:
                        from .hia_safe_core import _word64_call_profile
                        _fn, _blocks, word_calls = _word64_call_profile(retained, exports)
                    else:
                        _profile(retained, profile_version=3, foreign_buffer_exports=exports)
                except ValueError as exc:
                    reject("E_HIA_PROOF_SCOPE", "retained word64 source or foreign origin differs: " + str(exc), "verification")
                if validation.get("core_schema") != retained.as_dict()["schema"]:
                    reject("E_HIA_PROOF_SCOPE", "retained word64 schema differs", "verification")
            if word64_calls:
                from .hia_safe_core_elf import bind_word64_calls_artifact
                try:
                    binding = bind_word64_calls_artifact(
                        object_bytes, final_bytes, word_calls["entry"],
                        word_calls["functions"], word_calls["signatures"])
                except ValueError as exc:
                    reject("E_HIA_PROOF_SCOPE", "retained word64-call ELF layout differs: " + str(exc), "verification")
                if validation.get("word64_call_profile") != word_calls:
                    reject("E_HIA_PROOF_SCOPE", "retained word64-call signatures, effects or borrowed transfers differ", "verification")
            elif scalar_calls:
                from .hia_safe_core import _scalar_call_profile
                from .hia_safe_core_elf import bind_scalar_calls_artifact
                try:
                    _fn, _blocks, calls = _scalar_call_profile(retained)
                    binding = bind_scalar_calls_artifact(object_bytes, final_bytes, calls["entry"],
                                                         len(calls["functions"]))
                except ValueError as exc:
                    reject("E_HIA_PROOF_SCOPE", "retained scalar-call source or ELF layout differs: " + str(exc), "verification")
                if validation.get("scalar_call_profile") != calls or validation.get("core_schema") != retained.as_dict()["schema"]:
                    reject("E_HIA_PROOF_SCOPE", "retained scalar-call source semantics differ", "verification")
            elif self._selfhost_shared():
                from .hia_safe_core_selfhost_elf import bind_selfhost_scalar_artifact as binder
            else:
                from .hia_safe_core_elf import bind_final_artifact as binder
            if not (scalar_calls or word64_calls):
                binding = binder(object_bytes, final_bytes, retained.as_dict()["functions"][0]["name"])
            if validation.get("image_binding") != binding["binding"]:
                reject("E_HIA_PROOF_SCOPE", "machine proof's ELF binding differs from the actual retained bytes", "verification")
        self._check_machine_queries(evidence.get("queries"), validation)

    def _arm64_object_proof_inputs(self, subject, context, program):
        built, native_bytes, object_bytes, retained = self._build_inputs(
            subject["build_receipt"], context, subject["native_artifact"])
        candidate = built["candidate"]
        core_bytes, _ = self.store.get(candidate)
        producer = self.hosted_scalar.description()
        if retained.sha256 != program.sha256 or native_bytes != object_bytes:
            reject("E_HIA_RECEIPT_BINDING", "ARM supplied object differs from the requested candidate", "verification")
        binding = {"candidate": candidate, "candidate_core_sha256": program.sha256,
            "input_sha256": sha256(core_bytes).hexdigest(), "build_input_sha256": retained.input_sha256,
            "native_artifact": subject["native_artifact"], "build_receipt": subject["build_receipt"],
            "object_artifact": built["object_artifact"], "object_sha256": sha256(object_bytes).hexdigest(),
            "output_kind": "object", "foreign_buffer_exports": [],
            "entry_symbol": program.as_dict()["functions"][0]["name"],
            "target": producer["target"], "object_format": producer["format"],
            "hosted_scalar_object_profile": producer["profile"],
            "hosted_scalar_object_proof_profile": self.hosted_scalar.proof_profile}
        if self.hosted_scalar.owner_profile is not None:
            actual = built["native_build"]["producer_receipt"]
            binding.update(
                hosted_scalar_object_owner_profile=self.hosted_scalar.owner_profile,
                lowering_identity=actual["lowering_identity"],
                container_identity=actual["container_identity"],
                compiler_sha256=actual["compiler_sha256"])
            if self.hosted_scalar.owner_profile in (
                    "hepta.hia.program.arm64-scalar-hia-lowering-object.v2",
                    *JSON_CORE_NATIVE_OWNER_PROFILES):
                binding.update(
                    core_admission_identity=actual["core_admission_identity"],
                    original_core_admission_observation=actual["core_admission_observation"])
            if self.hosted_scalar.owner_profile in JSON_CORE_NATIVE_OWNER_PROFILES:
                binding.update(
                    json_decode_identity=actual["json_decode_identity"],
                    json_canonical_identity=actual["json_canonical_identity"],
                    packet_identity=actual["packet_identity"],
                    original_packet_sha256=actual["packet_sha256"],
                    original_packet_bytes=actual["packet_bytes"],
                    original_raw_core_intake_observation=built["raw_core_intake_observation"])
        return binding, core_bytes, object_bytes

    def _arm64_verification_budget(self, context):
        if not self._hosted_scalar_proof():
            return None
        from .hia_arm64_object_validation import Budget
        remaining = self._remaining_ms(context)
        if remaining < 100:
            reject("E_HIA_BUDGET", "no original ARM proof consumption deadline remains", "verification")
        return Budget(min(remaining, 60000))

    def _arm64_object_refinement(self, args, program, context, *, budget):
        if not self._hosted_scalar_proof():
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "ARM supplied-object proof requires explicit administrator selection", "verification")
        from .hia_arm64_object_proof import run
        binding, core_bytes, object_bytes = self._arm64_object_proof_inputs(args["subject"], args["context"], program)
        if binding["candidate"] != args["candidate"]:
            reject("E_HIA_RECEIPT_BINDING", "ARM proof candidate reference differs from its emitted build", "verification")
        return run(self.store, core_bytes, object_bytes, binding, timeout_ms=self._remaining_ms(context), budget=budget)

    def _check_machine_queries(self, queries, validation):
        if type(queries) is not list:
            reject("E_HIA_PROOF_SCOPE", "machine proof lacks retained query identities", "verification")
        reports = [] if validation is None else validation.get("obligations", [])
        if (type(reports) is not list or any(type(report) is not dict for report in reports)
                or validation is not None and len(queries) != len(reports)):
            reject("E_HIA_PROOF_SCOPE", "machine proof query inventory differs", "verification")
        for index, query in enumerate(queries):
            if type(query) is not dict or set(query) != {"name", "sha256", "artifact"}:
                reject("E_HIA_PROOF_SCOPE", "machine proof query reference is invalid", "verification")
            data, _ = self.store.get(query["artifact"], kind="machine-validation-query")
            if (sha256(data).hexdigest() != query["sha256"]
                    or validation is not None and (query["sha256"] != reports[index].get("query_sha256")
                        or query["name"] != reports[index].get("query_file"))):
                reject("E_HIA_PROOF_SCOPE", "machine proof query bytes differ", "verification")

    def _required_claims(self, context, candidate_artifact, refs, baseline_core_sha=None):
        _data, native, _program = self._native(candidate_artifact, context["ref"])
        objective, _ = self.store.get_json(context["objective"])
        receipts = [self._verification(ref, context["ref"], native["candidate"]) for ref in refs]
        required_claims = list(objective["required_claims"])
        # Each checked scalar machine proof relates one Core to its own image.
        # A changed Core needs a separate all-input relation to the actual
        # evaluation baseline, even when the caller omitted it from the
        # objective. Both evaluation and adoption pass through this gate.
        if (self._checked_execution() and _program.sha256 != baseline_core_sha
                and "behavior_equivalence" not in required_claims):
            required_claims.append("behavior_equivalence")
        for claim in required_claims:
            qualified = False
            for receipt in receipts:
                if not any(c["claim"] == claim and c["status"] == "proved" for c in receipt["checks"]):
                    continue
                subject = receipt["subject"]
                if claim == "encoding_check":
                    if subject["kind"] != "native_artifact" or subject["native_artifact"] != candidate_artifact:
                        continue
                    self._build_receipt(subject["build_receipt"], context["ref"], candidate_artifact)
                elif claim == "behavior_equivalence":
                    if receipt["base_core_sha256"] != baseline_core_sha:
                        continue
                elif claim == "lowering_refinement":
                    if subject["kind"] == "native_artifact":
                        if subject["native_artifact"] != candidate_artifact:
                            continue
                        self._build_receipt(subject["build_receipt"], context["ref"], candidate_artifact)
                    elif (context.get("acceptance_profile") is not None or native["machine_plan"] is None
                            or subject["kind"] != "agent_machine_plan" or subject["plan"] != native["codegen"]["plan"]):
                        continue
                qualified = True
            if not qualified:
                reject("E_HIA_CLAIM_REQUIRED", "missing exact proved acceptance claim: " + claim, "verification")
        return objective

    def _cost_ledger(self, context, evaluation_wall_ns, native_wall_ns):
        rows = self.store.db.execute("SELECT * FROM costs WHERE context_id=? OR context_id IS NULL ORDER BY sequence LIMIT 10001",
                                     (context["ref"]["id"],)).fetchall()
        truncated = len(rows) > 10000
        rows = rows[:10000]
        entries = [{"sequence": row["sequence"], "tool": row["tool"], "request_id": row["request_id"],
                    "context_id": row["context_id"], "wall_ns": row["wall_ns"], "status": row["status"],
                    "details": decode_data(row["details"])} for row in rows]
        policy, _ = self.store.get_json(context["budget"]["cost_policy"])
        external = dict(policy["external_costs"])
        # A caller may record measured zero; an incomplete model ledger cannot
        # convert a placeholder zero into an observed zero-cost model call.
        if not policy["external_costs_complete"]:
            external = {name: None for name in external}
        attributed = sum(int(row["wall_ns"]) for row in rows if row["context_id"] == context["ref"]["id"])
        unscoped = sum(int(row["wall_ns"]) for row in rows if row["context_id"] is None)
        return {"schema": "hepta.hia.agent.cost-ledger.v1", "context": context["ref"],
            "entries": entries, "entries_truncated": truncated,
            "context_tool_wall_ns_before_evaluation": str(attributed),
            "unattributed_discovery_artifact_read_wall_ns": str(unscoped),
            "evaluation_wall_ns_through_report": str(evaluation_wall_ns),
            "native_child_wall_ns": str(native_wall_ns),
            "external_costs": external, "external_cost_source": "caller-supplied report, independently unmeasured",
            "external_costs_complete": policy["external_costs_complete"],
            "adoption_wall_ns": None, "future_execution_count": policy["expected_invocations"],
            "failed_attempts_retained": True, "full_search_cost_complete": False,
            "net_optimization_benefit_proved": False,
            "scope": "observed request prefix; unscoped calls cannot be uniquely attributed and adoption/future/model cost may be unknown"}

    def _evaluation_call(self, stage, function, *args, **kwargs):
        from .hia_evaluation_window import bounded_call
        return bounded_call(self._evaluation_window, self._evaluation_progress,
                            stage, function, *args, **kwargs)

    def _evaluation_batch(self, stage, case_ids, entry_warmup, entry_repetitions, function, *args, **kwargs):
        from .hia_evaluation_window import bounded_batch
        return bounded_batch(self._evaluation_window, self._evaluation_progress,
            stage, case_ids, entry_warmup, entry_repetitions, function, *args, **kwargs)

    def _evaluation_artifact(self, stage, function):
        from .hia_evaluation_window import bounded_artifact
        return bounded_artifact(self._evaluation_window, self._evaluation_progress, stage, function)

    def _hia_evaluate(self, args):
        return self._evaluation_call(0, self._hia_evaluate_in_window, args)

    def _hia_evaluate_in_window(self, args):
        self._reject_hosted_execution()
        if self._evaluation_window is not None and self._checked_execution():
            reject("E_HIA_EXECUTION_PROFILE", "evaluation window v1 does not replace selected execution owners", "execution")
        if self._scalar_delivery() and not self._selfhost_execution():
            reject("E_HIA_EXECUTION_PROFILE", "this selfhost scalar shared delivery profile does not enable evaluation", "execution")
        from .hia_agent_runner import run_native_batch, run_reference_batch
        from .hia_agent_buffers import validate_cases
        started = time.monotonic_ns()
        context = self._context(args["context"])
        context_row = self.store.db.execute("SELECT created_ns FROM contexts WHERE id=?", (args["context"]["id"],)).fetchone()
        context_deadline = int(context_row["created_ns"]) + context["budget"]["max_total_wall_ms"] * 1_000_000
        if self._evaluation_window is not None:
            self._evaluation_window.bind_context(context_deadline)
        baseline_bytes, baseline_meta, baseline_program = self._native(args["baseline_artifact"], args["context"])
        candidate_bytes, candidate_meta, candidate_program = self._native(args["candidate_artifact"], args["context"])
        built = self._build_receipt(args["build_receipt"], args["context"], args["candidate_artifact"])
        execution_inputs = ({label: self._execution_inputs(args[label + "_artifact"], args["context"])
                             for label in ("baseline", "candidate")} if self._checked_execution() else {})
        execution_fields = ({self._execution_field(): self._execution_profile(),
            "execution_subjects": {label: value["subject_ref"] for label, value in execution_inputs.items()}}
            if execution_inputs else {})
        if baseline_meta["output_kind"] != "shared" or candidate_meta["output_kind"] != "shared":
            reject("E_HIA_EXECUTION_PROFILE", "evaluation requires retained direct shared images", "execution")
        if baseline_meta["signatures"] != candidate_meta["signatures"]:
            reject("E_HIA_ABI", "baseline and candidate frozen public ABI differ", "execution")
        if context["baseline_core_sha256"] is not None and context["baseline_core_sha256"] != baseline_program.sha256:
            reject("E_HIA_BASELINE", "evaluation baseline differs from the frozen Core snapshot", "execution")
        objective = self._required_claims(context, args["candidate_artifact"],
                                         args["verification_receipts"], baseline_program.sha256)
        workload, _ = self.store.get_json(context["workload"])
        validate(workload, WORKLOAD_SCHEMA, "workload")
        validate_cases(baseline_meta["signatures"], workload["cases"])
        exports = tuple(map(tuple, context.get("foreign_buffer_exports", [])))
        observations, normal, trapping = [], [], []
        correct, complete, budget_exceeded = True, True, False
        reference_started = time.monotonic_ns()

        def remaining_total_ms():
            return max(0, (context_deadline - time.time_ns()) // 1_000_000)

        references = {}
        for label, program in (("baseline", baseline_program), ("candidate", candidate_program)):
            reference = self._evaluation_batch(1 if label == "baseline" else 2,
                tuple(range(len(workload["cases"]))), 0, 1,
                run_reference_batch, program, workload["cases"], timeout_ms=remaining_total_ms(),
                memory_bytes=uint64(context["budget"]["max_memory_bytes"], "max_memory_bytes"),
                foreign_buffer_exports=exports, _temporary_root=self.store.root)
            references[label] = reference
            if reference["status"] != "returned" or not reference["report"]["complete"]:
                complete = False
                budget_exceeded = reference["status"] == "budget_exceeded" or reference["report"] is not None and any(
                    row["status"] == "budget_exceeded" for row in reference["report"]["observations"])
                if not budget_exceeded:
                    correct = False
                break
        for index, case in enumerate(workload["cases"]):
            if not complete:
                break
            if remaining_total_ms() <= 0:
                complete, budget_exceeded = False, True
                break
            expected = references["baseline"]["report"]["observations"][index]
            candidate_reference = references["candidate"]["report"]["observations"][index]
            row = {"index": index, "function": case["function"], "arguments": case["arguments"],
                   "baseline_vm": expected, "candidate_vm": candidate_reference}
            observations.append(row)
            if "budget_exceeded" in {expected["status"], candidate_reference["status"]}:
                complete, budget_exceeded = False, True
                break
            expected_value = _value_observation(expected)
            if "expected" in case:
                declared_scope = expected_value if "buffers" in case["expected"] else {
                    key: value for key, value in expected_value.items() if key != "buffers"}
                if case["expected"] != declared_scope:
                    reject("E_HIA_WORKLOAD_EXPECTATION", "declared case expectation differs from baseline Core at index " + str(index), "execution")
            # A native result cannot excuse a reference-level first-trap or
            # resource behavior difference. This is an observation at this
            # workload, separate from an equivalence proof over all inputs.
            observables = lambda x: {"value": _value_observation(x), "first_trap": x.get("trap_code"),
                                     "resources": x["ledger"]["resources"]}
            if observables(expected) != observables(candidate_reference):
                correct = False
            prepared = {"function": case["function"], "arguments": case["arguments"], "expected": expected_value}
            if expected["status"] == "trapped":
                trapping.append((index, prepared))
            else:
                normal.append((index, prepared))
        reference_ns = time.monotonic_ns() - reference_started
        runs, native_started = {}, time.monotonic_ns()
        owner = digest({"tool": "hia_evaluate", "key": args["request_key"]})
        budget_claim = self.store.execution_budgets.claim(args["context"]["id"], owner,
            context["budget"]["max_native_wall_ms"], native_started)
        for label, data, metadata in (("baseline", baseline_bytes, baseline_meta), ("candidate", candidate_bytes, candidate_meta)):
            runs[label] = {"normal": None, "traps": [], "total_native_ns": "0"}
            if not complete:
                continue

            def run(cases, warmup, repetitions, case_ids):
                runner = self._run_selfhost_execution if execution_inputs else run_native_batch
                selected = {"execution_inputs": execution_inputs[label]} if execution_inputs else {}
                def invoke(**limits):
                    # Read the existing budget clock after progress I/O, not
                    # before it. Logging must not renew native remaining time.
                    return budget_claim.run(runner, data, metadata["signatures"], cases,
                        now=time.monotonic_ns(), total_ms=remaining_total_ms(),
                        warmup=int(warmup), repetitions=int(repetitions),
                        memory_bytes=uint64(context["budget"]["max_memory_bytes"], "max_memory_bytes"),
                        _temporary_root=self.store.root, **selected, **limits)
                return self._evaluation_batch(3 if label == "baseline" else 4,
                    case_ids, int(warmup), int(repetitions), invoke)

            if normal:
                outcome = run([case for _, case in normal], workload["warmup_iterations"], workload["repetitions"], tuple(i for i, _ in normal))
                runs[label]["normal"] = outcome
                if outcome["status"] != "returned":
                    if outcome["status"] != "unproved":
                        correct = False
                    complete = False
                    budget_exceeded = outcome["status"] == "budget_exceeded"
                    continue
                report = outcome["report"]
                if report["completed_cases"] != len(normal) or len(report["observations"]) != len(normal):
                    reject("E_HIA_NATIVE_REPORT", "native report did not account for every planned case", "execution")
                runs[label]["total_native_ns"] = report["total_native_ns"]
                for (index, case), observed in zip(normal, report["observations"]):
                    value = _value_observation(observed)
                    observations[index][label + "_native"] = observed
                    if observed["mismatch"] or value != case["expected"]:
                        correct = False
            for index, case in trapping:
                outcome = run([case], 0, 1, (index,))
                runs[label]["traps"].append({"index": index, **outcome})
                observations[index][label + "_native"] = {"status": outcome["status"], "returncode": outcome["returncode"]}
                if "buffers" in case["expected"]:
                    actual_buffers = outcome.get("buffer_snapshots", [{}])[0].get("buffers")
                    observations[index][label + "_native"]["buffers"] = actual_buffers
                    if actual_buffers != case["expected"]["buffers"]:
                        correct = False
                if outcome["status"] != "trapped":
                    correct = False
                    if outcome["status"] in {"budget_exceeded", "faulted", "invalid_report"}:
                        complete = False
                        budget_exceeded = outcome["status"] == "budget_exceeded"
                        break
        # A nonterminal crash leaves the owner fenced and never refunds an
        # unknown native cost. Only the confirmed terminal path releases it.
        budget_claim.complete()
        native_ns = budget_claim.native_ns
        if complete:
            complete = len(observations) == len(workload["cases"]) and all(
                "baseline_native" in row and "candidate_native" in row for row in observations)
        if objective["metric"] == "artifact_bytes":
            before, after = len(baseline_bytes), len(candidate_bytes)
        else:
            before = int(runs.get("baseline", {}).get("total_native_ns", "0"))
            after = int(runs.get("candidate", {}).get("total_native_ns", "0"))
        ratio = (before - after) / before if before else 0.0
        if budget_exceeded:
            outcome = "budget_exceeded"
        elif not correct:
            outcome = "incorrect"
        elif not complete or objective["metric"] == "latency_ns" and trapping:
            outcome = "inconclusive"
        elif after < before and ratio >= objective["min_improvement_ratio"]:
            outcome = "improved"
        elif after > before:
            outcome = "regressed"
        else:
            outcome = "unchanged"
        measurements = self._evaluation_artifact(5, lambda: self.store.json({"schema": "hepta.hia.agent.measurements.v1", "context": args["context"],
            "workload": context["workload"], "objective": context["objective"],
            "baseline_artifact": args["baseline_artifact"], "candidate_artifact": args["candidate_artifact"],
            "metric": objective["metric"], "baseline_value": str(before), "candidate_value": str(after),
            "improvement_ratio": ratio, "reference_wall_ns": str(reference_ns),
            "planned_cases": len(workload["cases"]), "observations": observations, "native_runs": runs,
            "reference_runs": references,
            "native_correctness_scope": "frozen workload return/trap behavior and all external snapshot bytes; VM first-trap/resource observations recorded separately",
            "universal_equivalence_or_native_refinement_proved": False,
            "measurement_scope": "same host and immutable workload, baseline then candidate; call latency includes ctypes FFI overhead; snapshot reset/hash outside call timing is included in subprocess wall cost",
            "outcome": outcome, "planned_workload_complete": complete, **execution_fields}, "measurements"))
        costs = self._cost_ledger(context, time.monotonic_ns() - started, native_ns)
        ledger = self._evaluation_artifact(6, lambda: self.store.json(costs, "cost-ledger"))
        receipt = self._evaluation_artifact(7, lambda: self.store.json({"schema": "hepta.hia.agent.evaluation.v1", "context": args["context"],
            "installation": self.identities, "baseline_artifact": args["baseline_artifact"],
            "candidate_artifact": args["candidate_artifact"], "baseline_core_sha256": baseline_program.sha256,
            "candidate_core_sha256": candidate_program.sha256, "build_receipt": args["build_receipt"],
            "verification_receipts": args["verification_receipts"], "report_complete": True,
            "planned_workload_complete": complete, "termination_confirmed": True, "outcome": outcome,
            "measurements": measurements, "full_cost_ledger": ledger,
            "net_optimization_benefit_proved": False, "adopted": False, **execution_fields}, "evaluation-receipt"))
        return {"baseline_artifact": args["baseline_artifact"], "candidate_artifact": args["candidate_artifact"],
            "evaluation_receipt": receipt, "report_complete": True, "planned_workload_complete": complete,
            "termination_confirmed": True, "outcome": outcome, "measurements": measurements,
            "full_cost_ledger": ledger, "adopted": False,
            **({self._execution_field(): self._execution_profile()} if execution_inputs else {})}

    def _slot_snapshot(self, slot):
        if self._slot_ledger is not None:
            return self._slot_ledger.snapshot(slot)
        return self._reference_slot_snapshot(slot)

    def _reference_slot_snapshot(self, slot):
        return self._reference_slot_snapshot_with_presence(slot)[0]

    def _reference_slot_snapshot_with_presence(self, slot):
        row = self.store.db.execute("SELECT * FROM slots WHERE name=?", (slot,)).fetchone()
        if row is None:
            return ({"target_slot": slot, "current": {"generation": "0", "epoch": "0"},
                     "active_artifact": None, "context": None, "in_flight_leases": 0,
                     "snapshot_is_adoption_authority": False}, False)
        version = self.store.db.execute("SELECT artifact FROM versions WHERE slot=? AND generation=?",
                                        (slot, row["generation"])).fetchone()
        count = self.store.db.execute("SELECT COUNT(*) FROM leases WHERE slot=? AND active=1", (slot,)).fetchone()[0]
        return ({"target_slot": slot, "current": {"generation": row["generation"], "epoch": row["epoch"]},
                 "active_artifact": decode_data(version["artifact"]), "context": row["context_id"],
                 "in_flight_leases": count, "snapshot_is_adoption_authority": False}, True)

    def inspect_slot(self, target_slot):
        """Authorized local consumer observation from one coherent store view."""
        return self._observe_slot(target_slot, self._slot_snapshot)

    def _observe_slot(self, target_slot, reader):
        if (self.complete_pipeline_source is not None or self.typed_workspace is not None
                or self._module_object_only()):
            self._reject_hosted_execution()
        # Slot generation, retained artifact and lease count require the same
        # SQLite snapshot. The lock also prevents borrowing another thread's
        # transaction on this connection. Both slot implementations use it.
        with self.store.lock:
            db = self.store.db
            if db.in_transaction:
                return reader(target_slot)
            # A deferred read transaction lets independent WAL writers commit;
            # the observation retains its original view without a write lease.
            db.execute("BEGIN")
            try:
                snapshot = reader(target_slot)
                db.execute("COMMIT")
                return snapshot
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def _slot_status_snapshot(self, slot):
        if self._slot_ledger is not None:
            if self._slot_result is not None:
                return self._slot_ledger.snapshot_result_observation(slot)
            return self._slot_ledger.snapshot_observation(slot)
        snapshot, present = self._reference_slot_snapshot_with_presence(slot)
        return snapshot, present, None

    def _hia_scalar_slot(self, args):
        reject("E_HIA_UNSUPPORTED", "ordinary scalar operations require the explicitly selected execution mode",
               retry_action="choose_supported_profile")

    def _hia_slot_status(self, args):
        # The same read transaction captures row presence and any native entry
        # receipt; a second query must not reinterpret an earlier snapshot.
        observed = self._observe_slot(
            args["target_slot"], self._slot_status_snapshot)
        if self._slot_result is not None:
            return self._slot_result.render(self, args, observed)
        return self._reference_slot_status_result(args, observed)

    def _reference_slot_status_result(self, args, observed):
        snapshot, present, ledger_observation = observed
        keys(snapshot, ("target_slot", "current", "active_artifact", "context",
                        "in_flight_leases", "snapshot_is_adoption_authority"),
             label="slot observation")
        if (snapshot["target_slot"] != args["target_slot"]
                or snapshot["snapshot_is_adoption_authority"] is not False):
            reject("E_HIA_SLOT_STATUS", "slot observation binding or authority marker differs")
        if (type(present) is not bool or present and (
                snapshot["active_artifact"] is None or snapshot["context"] is None)):
            reject("E_HIA_SLOT_STATUS", "an existing slot lacks its active version or context")
        keys(snapshot["current"], ("generation", "epoch"), label="observed slot version")
        for field in ("generation", "epoch"):
            uint64(snapshot["current"][field], "observed " + field)
        count = snapshot["in_flight_leases"]
        if type(count) is not int:
            reject("E_HIA_RANGE", "observed lease count must be a u64 integer")
        uint64(str(count), "observed lease count")
        return {"catalog_sha256": self.catalog_sha256,
                "request_key": args["request_key"], "target_slot": args["target_slot"],
                "present": present,
                "current": snapshot["current"], "active_artifact": snapshot["active_artifact"],
                "context": snapshot["context"], "in_flight_leases": count,
                "snapshot_is_adoption_authority": False,
                "native_observation": {"observation_scope": "original_request",
                    "journal": None, "slot_ledger": ledger_observation,
                    "is_formal_proof": False, "execution_authority_granted": False}}

    def _conditional_slot(self, args):
        if self._slot_ledger is not None:
            return self._slot_ledger.conditional(args, self._slot_snapshot)
        return self._reference_slot_conditional(args)

    def _reference_slot_conditional(self, args):
        for name in ("generation", "epoch"):
            uint64(args["expected_current"][name], name)
        snapshot = self._slot_snapshot(args["target_slot"])
        if snapshot["current"] != args["expected_current"]:
            error = AgentRejected("E_HIA_GENERATION_STALE", "slot changed; read the retained current snapshot and choose a fresh conditional request",
                                  "adoption", retry_action="refresh_context")
            error.pending_slot_snapshot = snapshot
            raise error
        return snapshot

    def _hia_adopt(self, args):
        self._reject_hosted_execution()
        if self._scalar_delivery() and not self._selfhost_execution():
            reject("E_HIA_EXECUTION_PROFILE", "this selfhost scalar shared delivery profile does not enable adoption", "adoption")
        context = self._context(args["context"])
        evaluation, _ = self.store.get_json(args["evaluation_receipt"], kind="evaluation-receipt")
        if (evaluation["context"] != args["context"] or evaluation["candidate_artifact"] != args["candidate_artifact"]
                or evaluation["installation"] != self.identities):
            reject("E_HIA_RECEIPT_BINDING", "evaluation does not authorize this candidate/context", "adoption")
        self._build_receipt(evaluation["build_receipt"], args["context"], args["candidate_artifact"])
        if self._checked_execution():
            self._check_execution_evaluation(evaluation, context)
        objective = self._required_claims(context, args["candidate_artifact"], args["verification_receipts"], evaluation["baseline_core_sha256"])
        if self._slot_ledger is not None:
            self._slot_ledger.admit_evaluation(evaluation, objective)
        else:
            self._reference_adoption_evaluation(evaluation, objective)
        self.store.get(evaluation["measurements"], kind="measurements")
        self.store.get(evaluation["full_cost_ledger"], kind="cost-ledger")
        if self._slot_ledger is not None:
            self._slot_ledger.admit_net_benefit(objective)
        else:
            self._reference_adoption_net_benefit(objective)
        _data, metadata, _program = self._native(args["candidate_artifact"], args["context"])
        _baseline_data, baseline, _baseline_program = self._native(evaluation["baseline_artifact"], args["context"])
        if metadata["signatures"] != baseline["signatures"]:
            reject("E_HIA_ABI", "candidate and baseline are not ABI compatible", "adoption")
        snapshot = self._conditional_slot(args)
        abi = digest(metadata["signatures"])
        if self._slot_ledger is not None:
            current = self._slot_ledger.adopt(args, snapshot, evaluation, abi, self._native)
        else:
            current = self._reference_slot_adopt(args, snapshot, evaluation, abi)
        receipt = self.store.json({"schema": "hepta.hia.agent.adoption.v1", "context": args["context"],
            "target_slot": args["target_slot"], "previous": snapshot["current"], "current": current,
            "active_artifact": args["candidate_artifact"], "retained_baseline": evaluation["baseline_artifact"],
            "evaluation_receipt": args["evaluation_receipt"], "verification_receipts": args["verification_receipts"],
            "future_calls_only": True, "in_flight_versions_retained": True,
            "consumer_api": "acquire_slot -> invoke_lease -> release_slot",
            **({self._execution_field(): self._execution_profile(),
                "execution_subjects": evaluation["execution_subjects"]} if self._checked_execution() else {})}, "adoption-receipt")
        return {"target_slot": args["target_slot"], "previous": snapshot["current"], "current": current,
                "active_artifact": args["candidate_artifact"], "adoption_receipt": receipt, "future_calls_only": True,
                **({self._execution_field(): self._execution_profile()} if self._checked_execution() else {})}

    def _reference_adoption_evaluation(self, evaluation, objective):
        if (not evaluation["report_complete"] or not evaluation["planned_workload_complete"]
                or not evaluation["termination_confirmed"] or evaluation["outcome"] not in
                ({"improved", "unchanged"} if objective["allow_unchanged"] else {"improved"})):
            reject("E_HIA_EVALUATION_REQUIRED", "evaluation did not meet the frozen correctness/performance acceptance", "adoption")

    def _reference_adoption_net_benefit(self, objective):
        if objective.get("require_net_benefit", False):
            reject("E_HIA_COST_INCOMPLETE", "full model/discovery/adoption/future-use cost is not established by this prefix; net-benefit requirement cannot pass", "adoption")

    def _reference_slot_adopt(self, args, snapshot, evaluation, abi):
        if snapshot["active_artifact"] is None:
            self.store.db.execute("INSERT INTO slots VALUES (?,?,?,?,?)",
                (args["target_slot"], args["context"]["id"], "0", "0", abi))
            self.store.db.execute("INSERT INTO versions VALUES (?,?,?)",
                (args["target_slot"], "0", wire(evaluation["baseline_artifact"]).decode()))
        else:
            current = self.store.db.execute("SELECT * FROM slots WHERE name=?", (args["target_slot"],)).fetchone()
            if current["abi_sha256"] != abi:
                reject("E_HIA_ABI", "candidate changes the live slot ABI", "adoption")
            active_data, _active_meta, _ = self._native(snapshot["active_artifact"])
            if sha256(active_data).hexdigest() != evaluation["baseline_artifact"]["sha256"]:
                reject("E_HIA_BASELINE", "evaluation baseline is not the currently active image", "adoption")
        generations = self.store.db.execute("SELECT generation FROM versions WHERE slot=?", (args["target_slot"],)).fetchall()
        generation = max(int(row["generation"]) for row in generations) + 1
        epoch = int(snapshot["current"]["epoch"]) + 1
        if max(generation, epoch) >= 1 << 64:
            reject("E_HIA_GENERATION_EXHAUSTED", "u64 generation or epoch space is exhausted", "adoption")
        current = {"generation": str(generation), "epoch": str(epoch)}
        self.store.db.execute("INSERT INTO versions VALUES (?,?,?)",
            (args["target_slot"], current["generation"], wire(args["candidate_artifact"]).decode()))
        self.store.db.execute("UPDATE slots SET generation=?,epoch=?,context_id=? WHERE name=?",
            (current["generation"], current["epoch"], args["context"]["id"], args["target_slot"]))
        return current

    def _hia_rollback(self, args):
        self._reject_hosted_execution()
        if self._slot_ledger is not None:
            self._slot_ledger.validate_u64(args["retained_generation"], "retained_generation")
        else:
            uint64(args["retained_generation"], "retained_generation")
        snapshot = self._conditional_slot(args)
        if self._slot_ledger is not None:
            current, artifact = self._slot_ledger.rollback(args, snapshot, self._native)
        else:
            current, artifact = self._reference_slot_rollback(args, snapshot)
        receipt = self.store.json({"schema": "hepta.hia.agent.rollback.v1", "context": args["context"],
            "target_slot": args["target_slot"], "previous": snapshot["current"], "current": current,
            "active_artifact": artifact, "reason": args["reason"], "future_calls_only": True,
            "past_effects_reversed": False, "in_flight_versions_retained": True}, "rollback-receipt")
        return {"target_slot": args["target_slot"], "previous": snapshot["current"], "current": current,
                "active_artifact": artifact, "rollback_receipt": receipt, "future_calls_only": True, "past_effects_reversed": False}

    def _reference_slot_rollback(self, args, snapshot):
        if snapshot["active_artifact"] is None:
            reject("E_HIA_SLOT", "slot has no retained generation", "adoption")
        row = self.store.db.execute("SELECT artifact FROM versions WHERE slot=? AND generation=?",
                                    (args["target_slot"], args["retained_generation"])).fetchone()
        if row is None:
            reject("E_HIA_GENERATION", "requested generation is not retained", "adoption")
        artifact = decode_data(row["artifact"])
        _data, metadata, _program = self._native(artifact)
        current_row = self.store.db.execute("SELECT * FROM slots WHERE name=?", (args["target_slot"],)).fetchone()
        if digest(metadata["signatures"]) != current_row["abi_sha256"]:
            reject("E_HIA_ABI", "retained generation is not ABI compatible", "adoption")
        epoch = int(snapshot["current"]["epoch"]) + 1
        if epoch >= 1 << 64:
            reject("E_HIA_GENERATION_EXHAUSTED", "u64 epoch space is exhausted", "adoption")
        current = {"generation": args["retained_generation"], "epoch": str(epoch)}
        self.store.db.execute("UPDATE slots SET generation=?,epoch=?,context_id=? WHERE name=?",
            (current["generation"], current["epoch"], args["context"]["id"], args["target_slot"]))
        return current, artifact

    def _linux_owned_sdk_selection(self):
        """Recheck the live operator scope before any public SDK lease access."""
        from .hia_linux_owned_scope import selected_linux_owned_execution
        current = selected_linux_owned_execution()
        selected = getattr(self, "linux_owned", None)
        if current is None and selected is None:
            return None
        if selected is None or current is not selected:
            reject("E_HIA_OWNED_PROFILE", "SDK service belongs to another operator scope")
        if self.store.root != selected.state_root:
            reject("E_HIA_OWNED_NAMESPACE", "SDK journal is outside the fixed operator namespace")
        return selected

    def owned_slot_leases(self, owner, binding):
        """Bind Runtime-owned acquisitions and calls to one durable session."""
        from .hia_owned_leases import OwnedSlotLeases
        selected = self._linux_owned_sdk_selection()
        return OwnedSlotLeases(self, owner, binding,
                               create=selected is None or selected.access != "observe_only")

    def acquire_slot(self, target_slot):
        if self._linux_owned_sdk_selection() is not None:
            reject("E_HIA_OWNED_LEASE_REQUIRED",
                   "Linux owned execution requires its durable owner API")
        if self._macos is not None:
            return self._macos.acquire_slot(target_slot)
        """Pin the observed active generation for a real future native call."""
        self._reject_hosted_execution()
        with self.store.transaction():
            if self._slot_ledger is not None:
                return self._slot_ledger.acquire(target_slot, self._slot_snapshot, self._native)
            return self._reference_slot_acquire(target_slot)

    def _reference_slot_acquire(self, target_slot):
        snapshot = self._slot_snapshot(target_slot)
        if snapshot["active_artifact"] is None:
            reject("E_HIA_SLOT", "slot has no active generation")
        self._native(snapshot["active_artifact"])
        lease = {"id": "lease-" + uuid.uuid4().hex, "slot": target_slot,
            "generation": snapshot["current"]["generation"], "artifact": snapshot["active_artifact"]}
        self.store.db.execute("INSERT INTO leases VALUES (?,?,?,?,1)",
            (lease["id"], target_slot, lease["generation"], wire(lease["artifact"]).decode()))
        return lease

    def _lease(self, lease):
        if self._slot_ledger is not None:
            return self._slot_ledger.lease(lease)
        return self._reference_slot_lease(lease)

    def _reference_slot_lease(self, lease):
        keys(lease, ("id", "slot", "generation", "artifact"), label="generation lease")
        row = self.store.db.execute("SELECT * FROM leases WHERE id=?", (lease["id"],)).fetchone()
        if (row is None or row["active"] != 1 or row["slot"] != lease["slot"]
                or row["generation"] != lease["generation"] or decode_data(row["artifact"]) != lease["artifact"]):
            reject("E_HIA_LEASE", "lease is released, unknown or modified")
        # Use the retained row after admission. The caller can keep and mutate
        # its lease dictionary while a native child runs; neither returned
        # identities nor captured-buffer metadata may read that alias later.
        return {"id": row["id"], "slot": row["slot"], "generation": row["generation"],
                "artifact": decode_data(row["artifact"])}

    def invoke_lease(self, lease, function, arguments):
        if self._linux_owned_sdk_selection() is not None:
            reject("E_HIA_OWNED_LEASE_REQUIRED",
                   "Linux owned execution requires its durable owner API")
        if self._macos is not None:
            return self._macos.invoke_lease(lease, function, arguments)
        self._reject_hosted_execution()
        from .hia_owned_leases import reject_managed_lease
        reject_managed_lease(self, lease)
        return self._invoke_lease_body(lease, function, arguments)

    def _invoke_lease_body(self, lease, function, arguments):
        self._reject_hosted_execution()
        from .hia_agent_runner import run_native_batch
        from .hia_agent_buffers import validate_arguments
        if self._scalar_delivery() and not self._selfhost_execution():
            reject("E_HIA_EXECUTION_PROFILE", "this selfhost shared delivery profile does not enable lease execution", "execution")
        lease = self._lease(lease)
        data, metadata, _program = self._native(lease["artifact"])
        if metadata["output_kind"] != "shared":
            reject("E_HIA_ABI", "slot generation is not an executable shared image")
        signature = metadata["signatures"].get(function) if type(function) is str else None
        if signature is None:
            reject("E_HIA_ARGUMENTS", "call does not match the retained public ABI")
        # Freeze before validation: mutable caller dictionaries/lists must not
        # change between admission and the disposable child's invocation.
        arguments = decode_data(wire(list(arguments) if type(arguments) is tuple else arguments))
        validate_arguments(signature, arguments)
        context = self._context(metadata["context"])
        runner = self._run_selfhost_execution if self._checked_execution() else run_native_batch
        selected = ({"execution_inputs": self._execution_inputs(lease["artifact"], metadata["context"])}
                    if self._checked_execution() else {})
        result = runner(data, metadata["signatures"], [{"function": function, "arguments": arguments}],
            timeout_ms=context["budget"]["max_native_wall_ms"],
            memory_bytes=uint64(context["budget"]["max_memory_bytes"], "max_memory_bytes"),
            capture_buffers=True, _temporary_root=self.store.root, **selected)
        buffers = []
        for captured in result.pop("captured_buffers", []):
            data = captured.pop("data")
            buffers.append({**captured, "artifact": self.store.put(data, "invocation-buffer", {
                "lease": lease["id"], "generation": lease["generation"], "artifact": lease["artifact"],
                "function": function, "argument": captured["argument"], "termination_confirmed": True})})
        external = {"buffers": buffers} if signature.get("abi") else {}
        if self._checked_execution():
            external.update({self._execution_field(): self._execution_profile()})
            external.update(
                execution_receipt=self.store.json({"schema": "hepta.hia.agent.lease-execution.v1",
                    "lease": lease, "function": function, "arguments": arguments, "outcome": result,
                    "budget_scope": "one future invocation; proof, load, ABI probes and call share the existing native call cap"},
                    "lease-execution-receipt"))
        if result["status"] == "returned":
            observation = result["report"]["observations"][0]
            if observation["status"] == "returned":
                return {"status": "returned", "values": observation["values"], "generation": lease["generation"],
                        "artifact": lease["artifact"], "termination_confirmed": True, **external}
            return {"status": observation["status"], "generation": lease["generation"],
                    "artifact": lease["artifact"], "termination_confirmed": True, **external}
        return {"status": result["status"], "generation": lease["generation"], "artifact": lease["artifact"],
                "termination_confirmed": result["termination_confirmed"], **external}

    def release_slot(self, lease):
        if self._linux_owned_sdk_selection() is not None:
            reject("E_HIA_OWNED_LEASE_REQUIRED",
                   "Linux owned execution requires its durable owner API")
        if self._macos is not None:
            return self._macos.release_slot(lease)
        self._reject_hosted_execution()
        from .hia_owned_leases import reject_managed_lease
        reject_managed_lease(self, lease)
        with self.store.transaction():
            if self._slot_ledger is not None:
                return self._slot_ledger.release(lease)
            return self._reference_slot_release(lease)

    def _reference_slot_release(self, lease):
        lease = self._lease(lease)
        self.store.db.execute("UPDATE leases SET active=0 WHERE id=?", (lease["id"],))
        return {"released": True, "generation": lease["generation"], "artifact_retained": True}
