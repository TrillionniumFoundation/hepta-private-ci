"""Explicit operator-selected compiler producer for the one-request worker.

Selection does not grant arbitrary tool callers executable or path authority.
The existing selfhost builder owns native execution and its original deadline;
this adapter only binds that producer to the Agent's profiles and receipts.
"""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import time

from .hia_program_selfhost import (PROFILE, KEYWORD_SCHEMA, TARGET, _Selection,
                                   build_program_selfhost, compiler_provenance)

from .hia_producer_scope_state import COMPILER_PRODUCER as _ACTIVE
IDENTITY_SCHEMA = "hepta.hia.agent.compiler-producer.v1"
SELFHOST_SCALAR_SHARED_DELIVERY = "selfhost-scalar-shared-v1"
SELFHOST_SCALAR_SHARED_EXECUTION = "selfhost-scalar-shared-execution-v1"
SELFHOST_SCALAR_LEAF_DELIVERY = "selfhost-scalar-leaf-v1"
SELFHOST_SCALAR_LEAF_EXECUTION = "selfhost-scalar-leaf-execution-v1"


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def require_agent_selfhost_core(program):
    """Keep the selected Agent profile separate from the ordinary v8/v9 API.

    This checks profile selection only. An exact VerifiedProgram is not granted
    semantic authority here; the ordinary builder still rechecks its full Core.
    """
    from .hia_program import VerifiedProgram, verify_program
    from .hia_program_selfhost import SelfhostBuildRejected
    checked = program if type(program) is VerifiedProgram else verify_program(program)
    value = checked.as_dict()
    if (checked.structured_bytes is not None or type(value) is not dict
            or value.get("schema") != "hepta.hia.program.v8"):
        raise SelfhostBuildRejected("E_HIA_SELFHOST_PROFILE",
            "selected Agent selfhost producer requires explicit primitive Core v8")
    return checked


class SelfhostProducer:
    kind = "selfhost"
    codegen_backend = "hia-selfhost"
    core_schemas = ("hepta.hia.program.v8",)
    require_core = staticmethod(require_agent_selfhost_core)

    def __init__(self, manifest, manifest_sha256, *, delivery_profile=None, execution_profile=None):
        if delivery_profile is not None and (type(delivery_profile) is not str or
                delivery_profile != SELFHOST_SCALAR_SHARED_DELIVERY):
            raise ValueError("unknown operator-selected selfhost delivery profile")
        if execution_profile is not None and (type(execution_profile) is not str or
                execution_profile != SELFHOST_SCALAR_SHARED_EXECUTION):
            raise ValueError("unknown operator-selected selfhost execution profile")
        if execution_profile is not None and delivery_profile != SELFHOST_SCALAR_SHARED_DELIVERY:
            raise ValueError("selfhost execution profile requires the explicit shared delivery profile")
        self.delivery_profile = delivery_profile
        self.execution_profile = execution_profile
        self.manifest = Path(manifest).absolute()
        self.selection = _Selection(self.manifest, manifest_sha256)

    def description(self):
        self.selection.check()
        value = self.selection.value
        description = {"schema": IDENTITY_SCHEMA, "kind": self.kind, "profile": PROFILE,
                "target": TARGET, "manifest_schema": value["schema"],
                "compiler_manifest_sha256": self.selection.sha256,
                "compiler_executable_sha256": value["executable_sha256"],
                "compiler_source_sha256": dict(value["source_sha256"]),
                "compiler_cold_report_sha256": value["cold_report_sha256"],
                "compiler_provenance": compiler_provenance(value),
                "qualification": "development" if value["cold_report_sha256"] is None else
                    "operator_pinned_cold_report_identity_not_independent_replay",
                "whole_worker_self_hosted": False}
        if value["schema"] == KEYWORD_SCHEMA:
            description["compiler_family"] = value["compiler_family"]
            description["qualification"] = "builder_observed_keyword_qualification_identity_not_consumer_replay"
        if self.delivery_profile is not None:
            description["delivery_profile"] = self.delivery_profile
        if self.execution_profile is not None:
            description["execution_profile"] = self.execution_profile
        return description

    def backend_identity(self, worker_source_sha256):
        # description() includes explicit delivery/execution selections and
        # omits their defaults. The journal binds this exact selected identity.
        return sha256(_wire({"producer": self.description(),
                             "worker_source_sha256": worker_source_sha256})).hexdigest()

    def build(self, program, output, *, kind, machine_plan, timeout_seconds,
              foreign_buffer_exports=()):
        deadline = time.monotonic() + timeout_seconds
        program = self.require_core(program)
        self.selection.check()
        result = build_program_selfhost(program, output, manifest=self.manifest,
            manifest_sha256=self.selection.sha256, kind=kind, machine_plan=machine_plan,
            foreign_buffer_exports=foreign_buffer_exports, timeout_seconds=deadline - time.monotonic())
        self.selection.check()
        if time.monotonic() >= deadline:
            from .hia_program_selfhost import SelfhostBuildRejected
            raise SelfhostBuildRejected("E_HIA_SELFHOST_TIMEOUT", "producer exhausted its original compilation budget")
        return result

    def check_receipt(self, receipt, program, data):
        """Check the retained producer observation against the exact subject."""
        from .hia_agent_store import reject
        program = self.require_core(program)
        selected = self.description()
        value = program.as_dict()
        # Preserve the explicit Core wire order in both build and replay.
        # Only implicit entrypoints receive a deterministic sorted default.
        exports = value["exports"] if "exports" in value else sorted(program.scalar_entrypoints)
        value["exports"] = exports
        compiler_wire = _wire(value)
        expected = {"schema": "hepta.hia.program.selfhost-native.v1", "ok": True,
                    "status": "native_emitted_not_executed", "profile": PROFILE,
                    "target": TARGET, "kind": "object",
                    "input_sha256": program.input_sha256, "core_sha256": program.sha256,
                    "compiler_wire_sha256": sha256(compiler_wire).hexdigest(),
                    "artifact_sha256": sha256(data).hexdigest(), "artifact_bytes": len(data),
                    "object_sha256": sha256(data).hexdigest(), "exports": exports}
        expected.update({key: selected[key] for key in (
            "compiler_manifest_sha256", "compiler_executable_sha256",
            "compiler_source_sha256", "compiler_cold_report_sha256", "compiler_provenance")})
        if (type(receipt) is not dict
                or any(receipt.get(key) != expected_value for key, expected_value in expected.items())):
            reject("E_HIA_RECEIPT_BINDING", "selfhost producer receipt differs from its exact inputs")
        capture = receipt.get("capture")
        if (type(capture) is not dict or capture.get("returncode") != 0
                or capture.get("execution") != "sealed-memfd-exec"
                or capture.get("leader_reaped") is not True
                or capture.get("stdout_complete") is not True
                or capture.get("stderr_complete") is not True
                or capture.get("stderr_bytes") != 0
                or capture.get("stdin_sha256") != sha256(compiler_wire).hexdigest()
                or capture.get("stdin_written_bytes") != len(compiler_wire)
                or capture.get("stdout_sha256") != sha256(data).hexdigest()
                or capture.get("stdout_bytes") != len(data)):
            reject("E_HIA_RECEIPT_BINDING", "selfhost receipt lacks its completed native compilation")
        claims = receipt.get("claims")
        required_claims = {"native_representation_and_codegen": True,
            "python_emitter_used": False, "external_linker_used": False,
            "fallback_used": False, "compiler_executed": True,
            "generated_program_executed": False, "hosted_cli_and_publication": True,
            "operator_pin_is_correctness_proof": False,
            "whole_native_delivery_qualified": False, "production_activated": False}
        if claims != required_claims:
            reject("E_HIA_RECEIPT_BINDING", "selfhost receipt scope differs from its producer")


def selected_compiler_producer():
    return _ACTIVE.get()


@contextmanager
def compiler_producer_scope(manifest=None, manifest_sha256=None, *, delivery_profile=None, execution_profile=None):
    """An explicit worker scope; no environment or tool-argument selection."""
    if (manifest is None) != (manifest_sha256 is None):
        raise ValueError("selfhost compiler manifest and SHA256 must be selected together")
    if delivery_profile is not None and manifest is None:
        raise ValueError("selfhost delivery profile requires both compiler manifest and SHA256")
    if execution_profile is not None and manifest is None:
        raise ValueError("selfhost execution profile requires both compiler manifest and SHA256")
    if _ACTIVE.get() is not None:
        raise ValueError("a compiler producer is already selected in this worker scope")
    if manifest is None:
        producer = None
    elif delivery_profile == SELFHOST_SCALAR_LEAF_DELIVERY:
        from .hia_compiler_leaf_producer import SelfhostLeafProducer
        producer = SelfhostLeafProducer(manifest, manifest_sha256,
            delivery_profile=delivery_profile, execution_profile=execution_profile)
    else:
        producer = SelfhostProducer(manifest, manifest_sha256,
            delivery_profile=delivery_profile, execution_profile=execution_profile)
    token = _ACTIVE.set(producer)
    try:
        yield producer
    finally:
        _ACTIVE.reset(token)
