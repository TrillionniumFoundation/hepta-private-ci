"""Finite ARM scalar objects with an explicitly selected HIA byte encoder.

This is a cross-encoding component: the native HIA image runs on Linux x86-64
and owns every A64 instruction byte. Core admission, SSA traversal, object
containers and publication remain hosted. Existing hosted and MCP producers
do not select this path, and no target execution or semantic proof is implied.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_arm64_encoding_native import Arm64EncodingSelection, HOST
from .hia_arm64_scalar import (
    CORE_SCHEMA, WIDTHS, OPCODES, MAX_PARAMS, MAX_OPERATIONS, MAX_OBJECT_BYTES,
    MacOSArm64ScalarRejected, _checked_scalar, _require_hosted_selection, _source_snapshot,
)
from .hia_machine_aarch64_elf import write_elf_object
from .hia_machine_aarch64_macho import CPU_TYPE_ARM64, write_macho_object
from .hia_program import verify_program
from .object_symbols import inspect_object_symbols

PROFILE = "hepta.hia.program.arm64-scalar-object-hia-encoding.v1"
TARGETS = {"arm64-apple-macos13": ("MACHO64", CPU_TYPE_ARM64),
           "aarch64-linux-android": ("ELF64", 183)}
MAX_TEXT_BYTES = 2464


class Arm64NativeEncodingRejected(ValueError):
    """The request is outside the explicitly selected finite cross-encoder."""


def _reject(message):
    raise Arm64NativeEncodingRejected("E_HIA_ARM64_NATIVE_ENCODING: " + message)


def _shared(function, *args):
    try:
        return function(*args)
    except MacOSArm64ScalarRejected as error:
        _reject(str(error).removeprefix("E_HIA_MACOS_ARM64_SCALAR: "))


def arm64_scalar_native_encoding_profile(target):
    """Detached discovery for this opt-in API, with separate host and target."""
    if type(target) is not str or target not in TARGETS:
        _reject("one exact supported ARM object target is required")
    form, machine = TARGETS[target]
    return {
        "profile": PROFILE, "target": target, "host": HOST,
        "producer": "hosted-core-with-hia-native-a64-encoding",
        "instruction_encoding_owner": "HIA", "object_container_owner": "hosted-python",
        "core_admission_and_ssa_traversal_owner": "hosted-python",
        "core_schemas": [CORE_SCHEMA], "scalar_types": sorted(WIDTHS),
        "opcodes": sorted(OPCODES), "functions": 1, "blocks": 1,
        "max_parameters": MAX_PARAMS, "max_operations": MAX_OPERATIONS,
        "max_text_bytes": MAX_TEXT_BYTES, "results": 1, "effects": [],
        "kind": "object", "format": form, "machine": machine, "relocations": 0,
        "publication": "new-path-only", "encoder_selection": "explicit-local-manifest-and-sha256",
        "ambient_native_helper_selections": "rejected",
        "machine_plan_supported": False, "foreign_buffer_exports_supported": False,
        "llvm_ir_used": False, "external_assembler_used": False,
        "external_linker_used": False, "fallback_used": False,
        "native_host_image_mapping": "anonymous-immutable-RX", "native_host_image_sealed": False,
        "whole_backend_self_hosted": False, "arm_hosted_compiler": False,
        "mcp_producer_available": False, "backend_refinement_proved": False,
        "target_execution_established": False, "whole_native_delivery_qualified": False,
        "loaded_python_correspondence_proved": False,
    }


@dataclass(frozen=True)
class NativeEncodedArm64ScalarObject:
    object_bytes: bytes
    text_bytes: bytes
    core_sha256: str
    input_sha256: str
    source_snapshot_sha256: str
    exports: tuple[str, ...]
    frame_bytes: int
    target: str
    encoding_identity: tuple[tuple[str, str], ...]
    encoding_commands: tuple[tuple[str, int], ...]
    profile: str = PROFILE

    @property
    def sha256(self):
        return sha256(self.object_bytes).hexdigest()


def _lower_with_encoding(function, block, encoding):
    """Hosted SSA traversal; every emitted instruction comes from a typed HIA command."""
    values = list(block["params"]) + [operation["out"][0] for operation in block["ops"]]
    slots = {value["name"]: 8 * (index + 1) for index, value in enumerate(values)}
    frame = (len(values) * 8 + 15) & -16
    text = bytearray()
    commands = Counter()

    def emit(command, **operands):
        text.extend(encoding.encode(command, **operands))
        commands[command] += 1

    emit("prologue", value=frame)
    for index, parameter in enumerate(block["params"]):
        emit("move", destination=9, left=index)
        emit("normalize", destination=9, width=WIDTHS[parameter["type"]])
        emit("store", left=9, value=slots[parameter["name"]])
    for operation in block["ops"]:
        result = operation["out"][0]
        if operation["op"] == "const":
            emit("constant", destination=9, value=operation["attrs"]["value"])
        else:
            emit("load", destination=9, value=slots[operation["args"][0]])
            emit("load", destination=10, value=slots[operation["args"][1]])
            command = {"int.add.wrap": "add", "int.sub.wrap": "sub",
                       "int.mul.wrap": "mul"}[operation["op"]]
            emit(command, destination=9, left=9, right=10)
        emit("normalize", destination=9, width=WIDTHS[result["type"]])
        emit("store", left=9, value=slots[result["name"]])
    emit("load", destination=0, value=slots[block["term"]["values"][0]])
    emit("normalize", destination=0, width=WIDTHS[function["returns"][0]])
    emit("epilogue")
    if len(text) > MAX_TEXT_BYTES:
        _reject("native-encoded scalar text exceeds the declared bound")
    return bytes(text), frame, tuple(sorted(commands.items()))


def _emit(program, *, target, encoding_manifest, encoding_manifest_sha256,
          machine_plan, foreign_buffer_exports):
    profile = arm64_scalar_native_encoding_profile(target)
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    before = _shared(_source_snapshot)
    checked, function, block = _shared(_checked_scalar, program)
    selection = Arm64EncodingSelection(encoding_manifest, encoding_manifest_sha256)
    text, frame, commands = _lower_with_encoding(function, block, selection.encoding)
    symbol = function["name"]
    symbols = [{"name": symbol, "offset": 0, "size": len(text), "global": True}]
    if target == "arm64-apple-macos13":
        obj = write_macho_object(text, symbols, [], platform="macos")
    else:
        obj = write_elf_object(text, symbols, [])
    if len(obj) > MAX_OBJECT_BYTES:
        _reject("native-encoded scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, profile["format"], profile["machine"])
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    selection.check()
    if _shared(_source_snapshot) != before:
        _reject("hosted source snapshot changed during native encoding")
    return NativeEncodedArm64ScalarObject(
        obj, text, checked.sha256, checked.input_sha256, before, (symbol,), frame,
        target, selection.identity, commands), selection


def emit_arm64_scalar_object_with_native_encoding(
        program, *, target, encoding_manifest, encoding_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=()):
    """Return a finite object using one explicit operator-pinned HIA byte owner."""
    return _emit(program, target=target, encoding_manifest=encoding_manifest,
                 encoding_manifest_sha256=encoding_manifest_sha256,
                 machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)[0]


def build_arm64_scalar_object_with_native_encoding(
        document, output, *, target, encoding_manifest, encoding_manifest_sha256):
    """Admit Core, use the explicit cross-encoder and publish only to a new path."""
    _shared(_require_hosted_selection)
    image, selection = _emit(verify_program(document), target=target,
                            encoding_manifest=encoding_manifest,
                            encoding_manifest_sha256=encoding_manifest_sha256,
                            machine_plan=None, foreign_buffer_exports=())
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink():
        _reject("object output must be a new path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.parent.resolve() != destination.parent:
        _reject("object output parent must not traverse a symlink")

    def stable():
        selection.check()
        if _shared(_source_snapshot) != image.source_snapshot_sha256:
            _reject("hosted source changed before or during object publication")

    with tempfile.TemporaryDirectory(prefix=".hia-native-a64-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "program.o"
        with stage.open("xb") as stream:
            stream.write(image.object_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        stable()
        published = False
        try:
            receipt = publish_verified(stage, destination, image.object_bytes)
            published = True
            stable()
            verify_published(stage, destination, image.object_bytes)
        except BaseException:
            if published:
                withdraw_own_link(stage, destination)
            raise
    return {
        "schema": "hepta.hia.arm64-scalar-native-encoding-build.v1",
        "ok": True, "status": "native_encoded_arm64_scalar_object_published",
        **arm64_scalar_native_encoding_profile(target),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True, "encoding_identity": dict(image.encoding_identity),
        "encoding_commands": dict(image.encoding_commands),
        "exports": list(image.exports), "frame_bytes": image.frame_bytes,
        "publication_receipt": receipt,
    }
