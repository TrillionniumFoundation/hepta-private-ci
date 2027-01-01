"""Explicit HIA-owned v2 u8 leaf production with native immediate admission.

This API needs its own v2 executable and manifest pin. It cannot widen a v1
producer or select the ordinary MCP compiler. The host transports explicit
choices; HIA checks register lifetimes, embedded uses and exact immediate widths
before writing every instruction and ELF byte. An emission is not a proof.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import tempfile

from . import hia_scalar_leaf_immediates_protocol as wire
from . import hia_scalar_leaf_native as v1
from .hia_program import HIAProgramRejected, _decode as decode_program, verify_program
from .hia_program_selfhost import (SelfhostBuildRejected, _digest,
    _require_host, _inspect_executable, _sealed_executable, _run)
from .hia_scalar_leaf import _scope, ScalarLeafRejected

NativeScalarLeafRejected = v1.NativeScalarLeafRejected
require = v1.require
SOURCE_FILES = tuple(name for name in v1.SOURCE_FILES
                    if name != "examples/hia_bootstrap/scalar_leaf_native.hepta") + (
    "examples/hia_bootstrap/scalar_leaf_immediates_native.hepta",
    "hepta/hia_scalar_leaf_immediates_native.py",
    "hepta/hia_scalar_leaf_immediates_protocol.py",
)


def _frame(checked, machine_plan):
    """Serialize explicit forms; never decide that a use can be embedded."""
    try:
        function, block = _scope(checked)
        plan, _ = decode_program(machine_plan)
    except (HIAProgramRejected, ScalarLeafRejected) as error:
        v1._rethrow(error)
    require(type(plan) is dict and set(plan) == {"schema", "profile", "core_sha256",
        "value_registers", "constant_forms", "operation_forms"},
        "v2 plan fields must be exact and explicit")
    require(plan["schema"] == wire.PLAN_SCHEMA and plan["profile"] == wire.PROFILE
            and plan["core_sha256"] == checked.sha256,
            "v2 plan profile or Core identity differs")
    names = [function["params"][0]["name"]]
    names.extend(op["out"][0]["name"] for op in block["ops"])
    values = {name: index for index, name in enumerate(names)}
    registers = plan["value_registers"]
    require(type(registers) is dict and set(registers) == set(values)
            and all(type(value) is str for value in registers.values()),
            "every SSA definition needs one explicit register spelling")
    definitions = {op["out"][0]["name"]: op for op in block["ops"]}
    constants = {name for name, op in definitions.items() if op["op"] == "const"}
    constant_forms, operation_forms = plan["constant_forms"], plan["operation_forms"]
    require(type(constant_forms) is dict and set(constant_forms) == constants
            and all(type(value) is str for value in constant_forms.values()),
            "every constant needs one explicit string form")
    require(type(operation_forms) is dict
            and set(operation_forms) == set(definitions) - constants
            and all(type(value) is str for value in operation_forms.values()),
            "every nonconstant operation needs one explicit string form")
    register = lambda name: wire.VALUE_REGISTERS.get(registers[name], 16)
    name = function["name"].encode("ascii")
    frame = bytearray(struct.pack("<8Q", wire.MAGIC, wire.FRAME_VERSION,
        len(block["ops"]), values[block["term"]["values"][0]], len(name),
        register(names[0]), 0, 0))
    for op in block["ops"]:
        arguments, output = op["args"], op["out"][0]["name"]
        is_constant = op["op"] == "const"
        form = (wire.CONSTANT_FORMS.get(constant_forms[output], 255) if is_constant
                else wire.OPERATION_FORMS.get(operation_forms[output], 255))
        frame.extend(struct.pack("<8Q", wire.OPCODES[op["op"]], register(output),
            values[arguments[0]] if arguments else 0,
            values[arguments[1]] if len(arguments) == 2 else 0,
            op["attrs"]["value"] if is_constant else 0, form, 0, 0))
    frame.extend(name)
    require(len(frame) <= wire.MAX_FRAME, "serialized v2 input exceeds its frame bound")
    return bytes(frame), json.dumps(plan, sort_keys=True, separators=(",", ":"),
                                  allow_nan=False).encode("utf-8"), function["name"]


def producer_manifest_value(executable, *, compiler_sha256, image_sha256,
                            source_sha256, cold_report_sha256):
    raw = Path(executable).read_bytes()
    _inspect_executable(raw)
    require(all(_digest(value) for value in
                (compiler_sha256, image_sha256, cold_report_sha256)),
            "compiler, image and completed cold digests are required")
    require(type(source_sha256) is dict and set(source_sha256) == set(SOURCE_FILES)
            and all(_digest(value) for value in source_sha256.values()),
            "v2 producer source inventory differs")
    return {"schema": wire.MANIFEST_SCHEMA, "profile": wire.PRODUCER_PROFILE,
        "target": wire.TARGET, "output_profile": "elf-relocatable",
        "executable_path": Path(executable).name,
        "executable_sha256": sha256(raw).hexdigest(), "executable_bytes": len(raw),
        "compiler_sha256": compiler_sha256, "image_sha256": image_sha256,
        "source_sha256": source_sha256, "cold_report_sha256": cold_report_sha256}


class _Selection(v1._Selection):
    protocol = wire
    source_files = SOURCE_FILES


def emit_native_scalar_leaf_immediates(program, *, machine_plan, manifest,
                                      manifest_sha256, timeout_seconds=10.0):
    """Emit only the separately pinned v2 profile; no hosted producer fallback."""
    deadline = v1._budget(timeout_seconds)
    try:
        _require_host()
        v1._independent_producer_scope()
        checked = verify_program(program)
        v1._remaining(deadline)
        frame, plan_bytes, export = _frame(checked, machine_plan)
        selection = _Selection(manifest, manifest_sha256)
        v1._remaining(deadline)
        fd, seals = _sealed_executable(selection.executable)
        try:
            with tempfile.TemporaryDirectory(prefix="hia-native-leaf-v2-") as directory:
                data, capture = _run(fd, frame, v1._remaining(deadline), directory,
                                     deadline=deadline)
        finally:
            os.close(fd)
        v1._remaining(deadline)
        text = v1._inspect_object(data, export)
        selection.check()
        v1._independent_producer_scope()
        v1._remaining(deadline)
        identity = sha256(json.dumps(selection.value["source_sha256"], sort_keys=True,
            separators=(",", ":")).encode("ascii")).hexdigest()
        receipt = {"schema": "hepta.hia.native-scalar-leaf-emission.v2",
            "status": "native_emitted_not_executed", "profile": wire.PRODUCER_PROFILE,
            "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
            "machine_plan_sha256": sha256(plan_bytes).hexdigest(),
            "frame_sha256": sha256(frame).hexdigest(),
            "producer_manifest_sha256": selection.sha256,
            "producer_executable_sha256": selection.value["executable_sha256"],
            "producer_image_sha256": selection.value["image_sha256"],
            "compiler_sha256": selection.value["compiler_sha256"],
            "producer_source_sha256": dict(selection.value["source_sha256"]),
            "cold_report_sha256": selection.value["cold_report_sha256"],
            "object_sha256": sha256(data).hexdigest(), "object_bytes": len(data),
            "capture": capture, "kernel_executable_seals": seals,
            "scalar_instruction_profile": wire.INSTRUCTION_PROFILE,
            "claims": {"native_frame_and_plan_admission": True,
                "native_instruction_and_elf_bytes": True, "python_emitter_used": False,
                "external_assembler_used": False, "external_linker_used": False,
                "fallback_used": False, "compiler_executed": True,
                "generated_program_executed": False, "independent_final_byte_proof": False,
                "operator_pin_is_correctness_proof": False,
                "whole_language_soundness_proved": False, "production_mcp_activated": False}}
        return v1.NativeScalarLeafMachine(data, text, checked.sha256,
            checked.input_sha256, plan_bytes, identity, export, receipt,
            profile=wire.PROFILE, scalar_instruction_profile=wire.INSTRUCTION_PROFILE)
    except (SelfhostBuildRejected, HIAProgramRejected, ScalarLeafRejected, OSError) as error:
        v1._rethrow(error)
