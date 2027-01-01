"""Hosted Android arm64 scalar ELF objects for a finite current Core profile.

This explicit object route shares the fixed integer lowering used by the
macOS scalar producer. It does not enable the x86 CLI/MCP producer, ARM
selfhosting, Bionic/JNI/App delivery, or a backend-refinement proof. No external
compiler, assembler, linker or device execution participates in object emission.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_arm64_scalar import (
    CORE_SCHEMA, WIDTHS, OPCODES, MAX_PARAMS, MAX_OPERATIONS, MAX_OBJECT_BYTES,
    MacOSArm64ScalarRejected, _checked_scalar, _lower_checked_scalar_a64,
    _require_hosted_selection, _source_snapshot,
)
from .hia_machine_aarch64_elf import write_elf_object
from .hia_program import verify_program
from .object_symbols import inspect_object_symbols

TARGET = "aarch64-linux-android"
PROFILE = "hepta.hia.program.android-arm64-scalar-object-hosted.v1"
EM_AARCH64 = 183


class AndroidArm64ScalarRejected(ValueError):
    """The exact request is outside this hosted Android scalar object profile."""


def _reject(message):
    raise AndroidArm64ScalarRejected("E_HIA_ANDROID_ARM64_SCALAR: " + message)


def _shared(function, *args):
    """Retain shared refusal semantics while naming this public target."""
    try:
        return function(*args)
    except MacOSArm64ScalarRejected as error:
        message = str(error).removeprefix("E_HIA_MACOS_ARM64_SCALAR: ")
        raise AndroidArm64ScalarRejected("E_HIA_ANDROID_ARM64_SCALAR: " + message) from error


def android_arm64_scalar_object_profile():
    """Detached discovery; no device execution, admission or proof is implied."""
    return {
        "profile": PROFILE, "target": TARGET, "producer": "hosted-python",
        "core_schemas": [CORE_SCHEMA], "scalar_types": sorted(WIDTHS),
        "opcodes": sorted(OPCODES), "functions": 1, "blocks": 1,
        "max_parameters": MAX_PARAMS, "max_operations": MAX_OPERATIONS,
        "results": 1, "effects": [], "kind": "object", "format": "ELF64",
        "machine": EM_AARCH64, "relocations": 0,
        "publication": "new-path-only", "native_helper_selections": "rejected",
        "machine_plan_supported": False, "foreign_buffer_exports_supported": False,
        "llvm_ir_used": False, "external_assembler_used": False,
        "external_linker_used": False, "fallback_used": False,
        "self_hosted": False, "mcp_producer_available": False,
        "backend_refinement_proved": False, "native_execution_established": False,
        "bionic_jni_or_app_delivery_qualified": False,
        "whole_native_delivery_qualified": False,
        "source_identity_scope": "hosted-python-file-snapshot.v1",
        "abi_scope": "unsigned register scalars; x18 untouched; no FP/SIMD or whole-ABI proof",
    }


@dataclass(frozen=True)
class AndroidArm64ScalarObject:
    object_bytes: bytes
    text_bytes: bytes
    core_sha256: str
    input_sha256: str
    source_snapshot_sha256: str
    exports: tuple[str, ...]
    frame_bytes: int
    profile: str = PROFILE
    target: str = TARGET

    @property
    def sha256(self):
        return sha256(self.object_bytes).hexdigest()


def emit_android_arm64_scalar_object(program, *, target=TARGET, machine_plan=None,
                                     foreign_buffer_exports=()):
    """Reverify current Core and directly return one finite Android ELF object."""
    if type(target) is not str or target != TARGET:
        _reject("only explicit Android arm64 scalar object target is supported")
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    before = _shared(_source_snapshot)
    checked, function, block = _shared(_checked_scalar, program)
    text, frame = _shared(_lower_checked_scalar_a64, function, block)
    symbol = function["name"]
    obj = write_elf_object(text, [
        {"name": symbol, "offset": 0, "size": len(text), "global": True}
    ], [])
    if len(obj) > MAX_OBJECT_BYTES:
        _reject("Android scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, "ELF64", EM_AARCH64)
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    if _shared(_source_snapshot) != before:
        _reject("hosted source snapshot changed during emission")
    return AndroidArm64ScalarObject(obj, text, checked.sha256, checked.input_sha256,
                                   before, (symbol,), frame)


def build_android_arm64_scalar_object(document, output, *, target=TARGET):
    """Public hosted API: checked Core to a newly published Android scalar object."""
    _shared(_require_hosted_selection)
    image = emit_android_arm64_scalar_object(verify_program(document), target=target)
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink():
        _reject("object output must be a new path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.parent.resolve() != destination.parent:
        _reject("object output parent must not traverse a symlink")
    with tempfile.TemporaryDirectory(prefix=".hia-android-scalar-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "program.o"
        with stage.open("xb") as stream:
            stream.write(image.object_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        if _shared(_source_snapshot) != image.source_snapshot_sha256:
            _reject("hosted source changed before object publication")
        published = False
        try:
            receipt = publish_verified(stage, destination, image.object_bytes)
            published = True
            if _shared(_source_snapshot) != image.source_snapshot_sha256:
                _reject("hosted source changed during object publication")
            verify_published(stage, destination, image.object_bytes)
        except BaseException:
            if published:
                withdraw_own_link(stage, destination)
            raise
    return {
        "schema": "hepta.hia.android-arm64-scalar-object-build.v1",
        "ok": True, "status": "hosted_direct_android_arm64_scalar_object_published",
        **android_arm64_scalar_object_profile(),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True, "exports": list(image.exports),
        "frame_bytes": image.frame_bytes, "publication_receipt": receipt,
        "loaded_python_correspondence_proved": False,
    }
