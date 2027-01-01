"""Explicit Agent selection for the HIA-owned scalar leaf producer.

The administrator pins the native leaf manifest. This adapter grants no
executable/path authority to Agent requests, and no legacy controller is
silently replaced. The independent final-byte checker remains mandatory for
the separate shared delivery path.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import time

from .hia_scalar_leaf_native import (_Selection, _emit_internal, _frame,
    _independent_producer_scope, require)
from .hia_scalar_leaf_protocol import MANIFEST_SCHEMA, PRODUCER_PROFILE, TARGET
from .hia_program_selfhost import REQUIRED_SEALS

DELIVERY = "selfhost-scalar-leaf-v1"
EXECUTION = "selfhost-scalar-leaf-execution-v1"


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


class SelfhostLeafProducer:
    kind = "selfhost"
    codegen_backend = "hia-selfhost"

    def __init__(self, manifest, manifest_sha256, *, delivery_profile, execution_profile=None):
        require(type(delivery_profile) is str and delivery_profile == DELIVERY,
                "native leaf requires its exact explicit delivery profile")
        require(execution_profile is None or
                type(execution_profile) is str and execution_profile == EXECUTION,
                "unknown operator-selected native leaf execution profile")
        _independent_producer_scope()
        self.delivery_profile = delivery_profile
        self.execution_profile = execution_profile
        self.manifest = Path(manifest).absolute()
        self.selection = _Selection(self.manifest, manifest_sha256)

    def description(self):
        _independent_producer_scope()
        self.selection.check()
        value = self.selection.value
        result = {
            "schema": "hepta.hia.agent.scalar-leaf-producer.v1",
            "kind": self.kind, "profile": PRODUCER_PROFILE, "target": TARGET,
            "manifest_schema": MANIFEST_SCHEMA,
            "producer_manifest_sha256": self.selection.sha256,
            "producer_executable_sha256": value["executable_sha256"],
            "producer_image_sha256": value["image_sha256"],
            "producer_source_sha256": dict(value["source_sha256"]),
            "compiler_sha256": value["compiler_sha256"],
            "cold_report_sha256": value["cold_report_sha256"],
            "delivery_profile": DELIVERY,
            "qualification": "operator_pinned_matching_cold_identity_not_independent_replay",
            "whole_worker_self_hosted": False,
        }
        if self.execution_profile is not None:
            result["execution_profile"] = self.execution_profile
        return result

    def backend_identity(self, worker_source_sha256):
        return sha256(_wire({"producer": self.description(),
                            "worker_source_sha256": worker_source_sha256})).hexdigest()

    def emit(self, program, *, machine_plan, timeout_seconds):
        require(type(timeout_seconds) in (int, float) and 0 < timeout_seconds <= 60,
                "native leaf operation has no remaining bounded budget")
        deadline = time.monotonic() + timeout_seconds
        before = self.description()
        image, selected = _emit_internal(program, machine_plan, self.manifest,
                                        self.selection.sha256, deadline)
        selected.check()
        require(self.description() == before,
                "selected native leaf producer changed during emission")
        self.check_receipt(image.producer_receipt, program, image.object_bytes,
                           machine_plan=machine_plan)
        require(time.monotonic() < deadline,
                "original native leaf producer deadline expired")
        return image

    def check_receipt(self, receipt, program, data, *, machine_plan):
        """Bind the actual native capture to Core, explicit plan and object."""
        from .hia_agent_store import reject
        frame, plan_bytes, _export = _frame(program, machine_plan)
        selected = self.description()
        expected = {
            "schema": "hepta.hia.native-scalar-leaf-emission.v1",
            "status": "native_emitted_not_executed", "profile": PRODUCER_PROFILE,
            "core_sha256": program.sha256, "input_sha256": program.input_sha256,
            "machine_plan_sha256": sha256(plan_bytes).hexdigest(),
            "frame_sha256": sha256(frame).hexdigest(),
            "producer_manifest_sha256": selected["producer_manifest_sha256"],
            "producer_executable_sha256": selected["producer_executable_sha256"],
            "producer_image_sha256": selected["producer_image_sha256"],
            "compiler_sha256": selected["compiler_sha256"],
            "producer_source_sha256": selected["producer_source_sha256"],
            "cold_report_sha256": selected["cold_report_sha256"],
            "object_sha256": sha256(data).hexdigest(), "object_bytes": len(data),
        }
        fields = set(expected) | {"capture", "kernel_executable_seals", "claims"}
        if (type(receipt) is not dict or set(receipt) != fields or
                any(receipt.get(k) != v for k, v in expected.items())):
            reject("E_HIA_RECEIPT_BINDING", "native leaf receipt differs from its exact subject")
        capture = receipt["capture"]
        if (type(capture) is not dict or capture.get("returncode") != 0
                or capture.get("execution") != "sealed-memfd-exec"
                or capture.get("leader_reaped") is not True
                or capture.get("stdout_complete") is not True
                or capture.get("stderr_complete") is not True
                or capture.get("stderr_bytes") != 0
                or capture.get("stdin_sha256") != sha256(frame).hexdigest()
                or capture.get("stdin_written_bytes") != len(frame)
                or capture.get("stdout_sha256") != sha256(data).hexdigest()
                or capture.get("stdout_bytes") != len(data)
                or type(receipt["kernel_executable_seals"]) is not int
                or receipt["kernel_executable_seals"] & REQUIRED_SEALS != REQUIRED_SEALS):
            reject("E_HIA_RECEIPT_BINDING", "native leaf receipt lacks complete sealed execution")
        if receipt["claims"] != {
            "native_frame_and_plan_admission": True,
            "native_instruction_and_elf_bytes": True,
            "python_emitter_used": False, "external_assembler_used": False,
            "external_linker_used": False, "fallback_used": False,
            "compiler_executed": True, "generated_program_executed": False,
            "independent_final_byte_proof": False,
            "operator_pin_is_correctness_proof": False,
            "whole_language_soundness_proved": False,
            "production_mcp_activated": False,
        }:
            reject("E_HIA_RECEIPT_BINDING", "native leaf receipt claims exceed its producer")
