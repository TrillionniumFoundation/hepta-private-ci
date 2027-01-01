"""Finite ARM objects with two explicitly selected HIA native byte owners.

HIA owns A64 instruction encoding and the entire ELF/Mach-O container.
Core admission, SSA/slot traversal, selection custody and publication remain
hosted. The images run on Linux x86-64 and must name the same compiler bytes.
No ordinary CLI, MCP producer, wide Linux backend or default is changed.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_arm64_encoding_native import Arm64EncodingSelection, HOST
from .hia_arm64_object_container_native import (
    Arm64ObjectContainerSelection, MAX_NAME_BYTES, MAX_OBJECT_BYTES, MAX_TEXT_BYTES,
)
from .hia_arm64_scalar import (
    CORE_SCHEMA, WIDTHS, OPCODES, MAX_PARAMS, MAX_OPERATIONS,
    MacOSArm64ScalarRejected, _checked_scalar, _require_hosted_selection, _source_snapshot,
)
from .hia_arm64_scalar_native import _lower_with_encoding
from .hia_program import verify_program
from .object_symbols import inspect_object_symbols

PROFILE = "hepta.hia.program.arm64-scalar-native-object.v1"
TARGETS = {"arm64-apple-macos13": ("MACHO64", 0x0100000c),
           "aarch64-linux-android": ("ELF64", 183)}


class Arm64NativeObjectRejected(ValueError):
    """The request is outside this separate finite two-owner object API."""


def _reject(message):
    raise Arm64NativeObjectRejected("E_HIA_ARM64_NATIVE_OBJECT: " + message)


def _shared(function, *args):
    try:
        return function(*args)
    except MacOSArm64ScalarRejected as error:
        _reject(str(error).removeprefix("E_HIA_MACOS_ARM64_SCALAR: "))


def arm64_scalar_native_object_profile(target):
    """Detached, opt-in discovery; runtime host and output target are separate."""
    if type(target) is not str or target not in TARGETS:
        _reject("one exact supported ARM object target is required")
    form, machine = TARGETS[target]
    return {
        "profile": PROFILE, "target": target, "host": HOST,
        "producer": "hosted-core-with-two-hia-native-byte-owners",
        "instruction_encoding_owner": "HIA", "object_container_owner": "HIA",
        "core_admission_and_ssa_traversal_owner": "hosted-python",
        "core_schemas": [CORE_SCHEMA], "scalar_types": sorted(WIDTHS),
        "opcodes": sorted(OPCODES), "functions": 1, "blocks": 1,
        "max_parameters": MAX_PARAMS, "max_operations": MAX_OPERATIONS,
        "max_text_bytes": MAX_TEXT_BYTES, "max_object_bytes": MAX_OBJECT_BYTES,
        "raw_container_max_symbol_bytes": MAX_NAME_BYTES,
        "public_symbol_names": "unchanged current Core identifier admission",
        "results": 1, "effects": [], "kind": "object", "format": form,
        "machine": machine, "relocations": 0, "publication": "new-path-only",
        "encoder_selection": "explicit-local-manifest-and-sha256",
        "container_selection": "explicit-local-manifest-and-sha256",
        "same_compiler_required": True, "ambient_native_helper_selections": "rejected",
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
class NativeOwnedArm64ScalarObject:
    object_bytes: bytes
    text_bytes: bytes
    core_sha256: str
    input_sha256: str
    source_snapshot_sha256: str
    exports: tuple[str, ...]
    frame_bytes: int
    target: str
    encoding_identity: tuple[tuple[str, str], ...]
    container_identity: tuple[tuple[str, str], ...]
    encoding_commands: tuple[tuple[str, int], ...]
    profile: str = PROFILE

    @property
    def sha256(self):
        return sha256(self.object_bytes).hexdigest()


def _emit(program, *, target, encoding_manifest, encoding_manifest_sha256,
          container_manifest, container_manifest_sha256,
          machine_plan, foreign_buffer_exports):
    profile = arm64_scalar_native_object_profile(target)
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    before = _shared(_source_snapshot)
    checked, function, block = _shared(_checked_scalar, program)
    encoding = Arm64EncodingSelection(encoding_manifest, encoding_manifest_sha256)
    container = Arm64ObjectContainerSelection(container_manifest, container_manifest_sha256)
    if dict(encoding.identity)["compiler_sha256"] != dict(container.identity)["compiler_sha256"]:
        _reject("both native owners must name the same compiler SHA256")
    encoding.check()
    container.check()
    text, frame, commands = _lower_with_encoding(function, block, encoding.encoding)
    symbol = function["name"]
    obj = container.container.wrap(target, symbol, text)
    if type(obj) is not bytes or not 0 < len(obj) <= MAX_OBJECT_BYTES:
        _reject("native-owned scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, profile["format"], profile["machine"])
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    encoding.check()
    container.check()
    if _shared(_source_snapshot) != before:
        _reject("hosted source snapshot changed during native object production")
    return NativeOwnedArm64ScalarObject(
        obj, text, checked.sha256, checked.input_sha256, before, (symbol,), frame,
        target, encoding.identity, container.identity, commands), (encoding, container)


def emit_arm64_scalar_object_with_native_owners(
        program, *, target, encoding_manifest, encoding_manifest_sha256,
        container_manifest, container_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=()):
    """Return a finite object; both instruction and container bytes come from HIA."""
    return _emit(program, target=target, encoding_manifest=encoding_manifest,
        encoding_manifest_sha256=encoding_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)[0]


def _destination(output):
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink():
        _reject("object output must be a new path")
    # Reject an already resolvable symlink ancestor before mkdir can create
    # anything beneath it. Recheck after native work and after directory creation.
    if destination.parent.resolve() != destination.parent:
        _reject("object output parent must not traverse a symlink")
    return destination


def build_arm64_scalar_object_with_native_owners(
        document, output, *, target, encoding_manifest, encoding_manifest_sha256,
        container_manifest, container_manifest_sha256):
    """Admit Core, use matching explicit owners and publish only to a new path."""
    arm64_scalar_native_object_profile(target)
    _shared(_require_hosted_selection)
    destination = _destination(output)
    image, selections = _emit(verify_program(document), target=target,
        encoding_manifest=encoding_manifest, encoding_manifest_sha256=encoding_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=())
    _destination(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    _destination(destination)

    def stable():
        for selected in selections:
            selected.check()
        if _shared(_source_snapshot) != image.source_snapshot_sha256:
            _reject("hosted source changed before or during object publication")

    with tempfile.TemporaryDirectory(prefix=".hia-native-a64-object-", dir=destination.parent) as temporary:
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
        "schema": "hepta.hia.arm64-scalar-native-object-build.v1",
        "ok": True, "status": "native_owned_arm64_scalar_object_published",
        **arm64_scalar_native_object_profile(target),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True, "encoding_identity": dict(image.encoding_identity),
        "container_identity": dict(image.container_identity),
        "native_owners_share_compiler_sha256": True,
        "compiler_sha256": dict(image.encoding_identity)["compiler_sha256"],
        "encoding_commands": dict(image.encoding_commands),
        "exports": list(image.exports), "frame_bytes": image.frame_bytes,
        "publication_receipt": receipt,
    }
