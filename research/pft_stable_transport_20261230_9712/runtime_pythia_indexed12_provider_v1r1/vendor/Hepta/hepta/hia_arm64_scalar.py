"""Hosted macOS arm64 scalar object emission for a finite current Core profile.

The public entry is deliberately separate from the x86 CLI/MCP producer.
Admission uses the current HIA checker, then a closed one-block scalar domain.
No LLVM, assembler, linker or target execution participates in object emission.
This is not the old branch's loaded-source contract, a selfhost compiler, a
backend-refinement proof, or a common installation/release qualification.

Numeric A64 encodings derive from this repository's direct component at
a4bc3058714120355fa18611cf9f041c92edc416, hia_machine_aarch64_direct.py.
Repository licensing is unchanged; no original license notice was removed.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import tempfile

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_machine_aarch64_macho import write_macho_object, CPU_TYPE_ARM64
from .hia_program import VerifiedProgram, verify_program
from .object_symbols import inspect_object_symbols

TARGET = "arm64-apple-macos13"
PROFILE = "hepta.hia.program.macos-arm64-scalar-object-hosted.v1"
CORE_SCHEMA = "hepta.hia.program.v8"
WIDTHS = {"u8": 8, "u32": 32, "u64": 64}
OPCODES = frozenset({"const", "int.add.wrap", "int.sub.wrap", "int.mul.wrap"})
MAX_PARAMS = 6
MAX_OPERATIONS = 64
MAX_OBJECT_BYTES = 65536
_RESERVED_EXPORTS = frozenset({
    "main", "start", "_start", "_init", "_fini", "__gmon_start__",
    "__cxa_finalize", "__dso_handle",
})


class MacOSArm64ScalarRejected(ValueError):
    """The exact request is outside this hosted macOS scalar object profile."""


def _reject(message):
    raise MacOSArm64ScalarRejected("E_HIA_MACOS_ARM64_SCALAR: " + message)


def macos_arm64_scalar_object_profile():
    """Detached discovery; no target execution, admission or proof is implied."""
    return {
        "profile": PROFILE, "target": TARGET, "producer": "hosted-python",
        "core_schemas": [CORE_SCHEMA], "scalar_types": sorted(WIDTHS),
        "opcodes": sorted(OPCODES), "functions": 1, "blocks": 1,
        "max_parameters": MAX_PARAMS, "max_operations": MAX_OPERATIONS,
        "results": 1, "effects": [], "kind": "object", "format": "MACHO64",
        "publication": "new-path-only", "native_helper_selections": "rejected",
        "machine_plan_supported": False, "foreign_buffer_exports_supported": False,
        "llvm_ir_used": False, "external_assembler_used": False,
        "external_linker_used": False, "fallback_used": False,
        "self_hosted": False, "mcp_producer_available": False,
        "backend_refinement_proved": False, "native_execution_established": False,
        "whole_native_delivery_qualified": False,
        "source_identity_scope": "hosted-python-file-snapshot.v1",
    }


def _require_hosted_selection():
    # A new explicit Core composition does not reinterpret this v1 profile.
    from .hia_native_helpers import core_arm64_composition_selected
    if core_arm64_composition_selected():
        _reject("this hosted profile does not accept the native Core ARM64 composition")
    # Do not silently bypass or reinterpret an operator-selected native owner.
    # The selected-input/runtime binding from the old branch is not ported.
    selected = sorted(key for key, value in os.environ.items()
                      if key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST") and value)
    if selected:
        _reject("this hosted profile does not accept native helper selections: " + ", ".join(selected))


def _source_snapshot():
    """Hash current package files after the unchanged hosted-v1 selection guard."""
    _require_hosted_selection()
    return _package_source_snapshot()


def _package_source_snapshot():
    """Mechanical package hashing; each version enforces its own selection first."""
    root = Path(__file__).resolve().parent
    rows = {}
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if relative.parts[0] == "_data":
            continue
        if path.is_symlink() or not path.is_file():
            _reject("ordinary installed Python source files are required")
        rows[relative.as_posix()] = sha256(path.read_bytes()).hexdigest()
    if not rows:
        _reject("installed Python source snapshot is unavailable")
    return sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class MacOSArm64ScalarObject:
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


class _ScalarA64:
    """Only the fixed registers/instructions used by the admitted leaf lowerer."""

    def __init__(self):
        self.data = bytearray()

    def word(self, value):
        if type(value) is not int or not 0 <= value < 1 << 32:
            _reject("invalid internal A64 word")
        self.data.extend(struct.pack("<I", value))

    @staticmethod
    def register(value):
        if type(value) is not int or value not in {*range(6), 9, 10, 16, 29}:
            _reject("register outside the closed scalar lowering")
        return value

    def move(self, destination, source):
        self.word(0xaa0003e0 | (self.register(source) << 16) | self.register(destination))

    def constant(self, register, value):
        register = self.register(register)
        if type(value) is not int or not 0 <= value < 1 << 64:
            _reject("constant outside the unsigned machine word")
        self.word(0xd2800000 | ((value & 0xffff) << 5) | register)
        for half in range(1, 4):
            part = (value >> (half * 16)) & 0xffff
            if part:
                self.word(0xf2800000 | (half << 21) | (part << 5) | register)

    def normalize(self, register, typ):
        register = self.register(register)
        width = WIDTHS[typ]
        if width < 64:
            shift = 64 - width
            # LSL followed by LSR gives the same zero-extended wrapping value.
            self.word(0xd3400000 | (width << 16) | ((width - 1) << 10)
                      | (register << 5) | register)
            self.word(0xd3400000 | (shift << 16) | (63 << 10)
                      | (register << 5) | register)

    def address(self, slot):
        if type(slot) is not int or not 8 <= slot <= 560 or slot % 8:
            _reject("scalar stack slot exceeds the closed frame")
        self.word(0xd1000000 | (slot << 10) | (29 << 5) | 16)

    def load(self, register, slot):
        self.address(slot)
        self.word(0xf9400000 | (16 << 5) | self.register(register))

    def store(self, slot, register):
        self.address(slot)
        self.word(0xf9000000 | (16 << 5) | self.register(register))


def _checked_scalar(program):
    if not isinstance(program, VerifiedProgram) or program.structured_bytes is not None:
        _reject("immutable explicit primitive VerifiedProgram is required")
    checked = verify_program(program)
    if (checked.canonical_bytes != program.canonical_bytes
            or checked.input_sha256 != program.input_sha256):
        _reject("reverified Core identity changed")
    document = checked.as_dict()
    if document["schema"] != CORE_SCHEMA or len(document["functions"]) != 1:
        _reject("exact primitive v8 and one function are required")
    function = document["functions"][0]
    name = function["name"]
    if (name in _RESERVED_EXPORTS or name.startswith("__")
            or checked.scalar_entrypoints != frozenset({name})):
        _reject("exactly one ordinary public scalar export is required")
    if (function["effects"] or len(function["params"]) > MAX_PARAMS
            or len(function["returns"]) != 1
            or function["returns"][0] not in WIDTHS
            or any(p["type"] not in WIDTHS for p in function["params"])):
        _reject("function is outside the effect-free unsigned register scalar ABI")
    if len(function["blocks"]) != 1:
        _reject("one block is required")
    block = function["blocks"][0]
    if (block["id"] != function["entry"] or block["term"]["op"] != "ret"
            or len(block["ops"]) > MAX_OPERATIONS):
        _reject("bounded straight-line block with one scalar return is required")
    for operation in block["ops"]:
        if (operation["op"] not in OPCODES or len(operation["out"]) != 1
                or operation["out"][0]["type"] not in WIDTHS):
            _reject("operation is outside const and unsigned wrapping arithmetic")
    return checked, function, block


def _lower_checked_scalar_a64(function, block):
    """Shared fixed A64 lowering after the caller rechecks the closed Core."""
    values = list(block["params"]) + [op["out"][0] for op in block["ops"]]
    slots = {value["name"]: 8 * (index + 1) for index, value in enumerate(values)}
    frame = (len(values) * 8 + 15) & -16
    code = _ScalarA64()
    code.word(0xa9bf7bfd)  # STP x29,x30,[sp,#-16]!
    code.word(0x910003fd)  # MOV x29,sp
    if frame:
        code.word(0xd10003ff | (frame << 10))  # SUB sp,sp,#frame
    for index, parameter in enumerate(block["params"]):
        code.move(9, index)
        code.normalize(9, parameter["type"])
        code.store(slots[parameter["name"]], 9)
    for operation in block["ops"]:
        result = operation["out"][0]
        if operation["op"] == "const":
            code.constant(9, operation["attrs"]["value"])
        else:
            code.load(9, slots[operation["args"][0]])
            code.load(10, slots[operation["args"][1]])
            opcode = {"int.add.wrap": 0xab000000, "int.sub.wrap": 0xeb000000,
                      "int.mul.wrap": 0x9b007c00}[operation["op"]]
            code.word(opcode | (10 << 16) | (9 << 5) | 9)
        code.normalize(9, result["type"])
        code.store(slots[result["name"]], 9)
    code.load(0, slots[block["term"]["values"][0]])
    code.normalize(0, function["returns"][0])
    code.word(0x910003bf)  # MOV sp,x29
    code.word(0xa8c17bfd)  # LDP x29,x30,[sp],#16
    code.word(0xd65f03c0)  # RET
    text = bytes(code.data)
    return text, frame


def emit_macos_arm64_scalar_object(program, *, target=TARGET, machine_plan=None,
                                   foreign_buffer_exports=()):
    """Reverify current Core and directly return a finite macOS Mach-O object."""
    if type(target) is not str or target != TARGET:
        _reject("only explicit macOS 13 arm64 scalar object target is supported")
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    before = _source_snapshot()
    checked, function, block = _checked_scalar(program)
    text, frame = _lower_checked_scalar_a64(function, block)
    symbol = function["name"]
    obj = write_macho_object(text, [
        {"name": symbol, "offset": 0, "size": len(text), "global": True}
    ], [], platform="macos")
    if len(obj) > MAX_OBJECT_BYTES:
        _reject("macOS scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, "MACHO64", CPU_TYPE_ARM64)
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    if _source_snapshot() != before:
        _reject("hosted source snapshot changed during emission")
    return MacOSArm64ScalarObject(obj, text, checked.sha256, checked.input_sha256,
                                 before, (symbol,), frame)


def build_macos_arm64_scalar_object(document, output, *, target=TARGET):
    """Public hosted API: checked Core to a newly published macOS scalar object."""
    _require_hosted_selection()
    image = emit_macos_arm64_scalar_object(verify_program(document), target=target)
    destination = Path(output).absolute()
    if destination.exists() or destination.is_symlink():
        _reject("object output must be a new path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.parent.resolve() != destination.parent:
        _reject("object output parent must not traverse a symlink")
    with tempfile.TemporaryDirectory(prefix=".hia-macos-scalar-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "program.o"
        with stage.open("xb") as stream:
            stream.write(image.object_bytes)
            stream.flush()
            os.fsync(stream.fileno())
        if _source_snapshot() != image.source_snapshot_sha256:
            _reject("hosted source changed before object publication")
        published = False
        try:
            receipt = publish_verified(stage, destination, image.object_bytes)
            published = True
            if _source_snapshot() != image.source_snapshot_sha256:
                _reject("hosted source changed during object publication")
            verify_published(stage, destination, image.object_bytes)
        except BaseException:
            if published:
                withdraw_own_link(stage, destination)
            raise
    return {
        "schema": "hepta.hia.macos-arm64-scalar-object-build.v1",
        "ok": True, "status": "hosted_direct_macos_arm64_scalar_object_published",
        **macos_arm64_scalar_object_profile(),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True, "exports": list(image.exports),
        "frame_bytes": image.frame_bytes, "publication_receipt": receipt,
        "loaded_python_correspondence_proved": False,
    }
