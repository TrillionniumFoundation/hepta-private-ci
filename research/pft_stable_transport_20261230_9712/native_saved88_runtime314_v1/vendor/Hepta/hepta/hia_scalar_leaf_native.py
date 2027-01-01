"""Explicit cold-bound HIA-owned scalar leaf object production.

The host verifies primitive Core and serializes its closed v1 plan.  The
selected HIA executable independently admits the frame, SSA references and
register interference and writes every instruction and ELF byte.  Operator
pins select trusted code; they are not a correctness proof. No MCP selector is
added and the existing hosted leaf producer is unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct
import tempfile
import time

from . import hia_scalar_leaf_protocol as wire
from .hia_program import HIAProgramRejected, _decode as decode_program, verify_program
from .hia_program_selfhost import (SelfhostBuildRejected, _digest, _read, _decode,
    _require_host, _inspect_executable, _sealed_executable, _run)
from .hia_json_preflight_native import _source_resource_path
from .object_symbols import inspect_object_symbols
from .hia_scalar_leaf import _scope, _hosted_producer, ScalarLeafRejected

SOURCE_FILES = (
    "examples/hia_bootstrap/scalar_leaf_native.hepta",
    "examples/hia_bootstrap/selfhost.hepta",
    "docs/HIA_SELFHOST_CORE_SUPPORT.json",
    "hepta/hia_scalar_leaf_native.py",
    "hepta/hia_scalar_leaf_protocol.py",
    "hepta/hia_program_selfhost.py",
    "hepta/hia_json_preflight_native.py",
    "hepta/hia_scalar_leaf.py",
    "hepta/hia_program.py",
    "hepta/clang_capture.py",
    "hepta/object_symbols.py",
)
MAX_MANIFEST_BYTES = 16384
MAX_SOURCE_BYTES = 1 << 20
MAX_EXECUTABLE_BYTES = 1 << 20


class NativeScalarLeafRejected(ValueError):
    def __init__(self, code, message):
        self.code = code
        self.capture = None
        super().__init__(code + ": " + message)


def require(condition, message, code="E_HIA_NATIVE_LEAF"):
    if not condition:
        raise NativeScalarLeafRejected(code, message)


def _source_path(name):
    if name.startswith("hepta/"):
        return Path(__file__).resolve().parent / name.split("/", 1)[1]
    return _source_resource_path(name)


def _rethrow(error):
    if isinstance(error, NativeScalarLeafRejected):
        raise error
    failure = NativeScalarLeafRejected("E_HIA_NATIVE_LEAF", str(error))
    failure.capture = getattr(error, "capture", None)
    raise failure from error


def _independent_producer_scope():
    # This existing guard only checks selected legacy backend controllers.
    # It neither emits bytes nor admits a machine plan. This producer has no
    # reviewed composition profile for those separate native helper owners.
    try:
        _hosted_producer()
    except ScalarLeafRejected as error:
        _rethrow(error)


def _frame(checked, machine_plan):
    """Representation only: liveness and register policy belong to HIA."""
    try:
        function, block = _scope(checked)
        plan, _ = decode_program(machine_plan)
    except (HIAProgramRejected, ScalarLeafRejected) as error:
        _rethrow(error)
    require(type(plan) is dict and set(plan) ==
            {"schema", "profile", "core_sha256", "value_registers"},
            "v1 plan fields must be exact; future instruction forms are unsupported")
    require(plan["schema"] == wire.PLAN_SCHEMA and plan["profile"] == wire.PROFILE
            and plan["core_sha256"] == checked.sha256,
            "v1 plan profile or Core identity differs")
    names = [function["params"][0]["name"]]
    names.extend(op["out"][0]["name"] for op in block["ops"])
    values = {name: index for index, name in enumerate(names)}
    registers = plan["value_registers"]
    require(type(registers) is dict and set(registers) == set(values)
            and all(type(value) is str for value in registers.values()),
            "every SSA definition needs one explicit register spelling")
    # Unsupported spellings are a native-invalid register tag, never a
    # substituted valid register or inferred allocation.
    register = lambda name: wire.VALUE_REGISTERS.get(registers[name], 16)
    name = function["name"].encode("ascii")
    frame = bytearray(struct.pack("<8Q", wire.MAGIC, wire.FRAME_VERSION,
        len(block["ops"]), values[block["term"]["values"][0]], len(name),
        register(names[0]), 0, 0))
    for op in block["ops"]:
        arguments = op["args"]
        frame.extend(struct.pack("<8Q", wire.OPCODES[op["op"]],
            register(op["out"][0]["name"]),
            values[arguments[0]] if arguments else 0,
            values[arguments[1]] if len(arguments) == 2 else 0,
            op["attrs"]["value"] if op["op"] == "const" else 0, 0, 0, 0))
    frame.extend(name)
    require(len(frame) <= wire.MAX_FRAME, "serialized v1 input exceeds its frame bound")
    return bytes(frame), json.dumps(plan, sort_keys=True, separators=(",", ":"),
                                  allow_nan=False).encode("utf-8"), function["name"]


def producer_manifest_value(executable, *, compiler_sha256, image_sha256,
                            source_sha256, cold_report_sha256):
    """Construct an operator record after an admitted current-source build."""
    raw = Path(executable).read_bytes()
    _inspect_executable(raw)
    require(all(_digest(value) for value in
                (compiler_sha256, image_sha256, cold_report_sha256)),
            "compiler, image and completed cold digests are required")
    require(type(source_sha256) is dict and set(source_sha256) == set(SOURCE_FILES)
            and all(_digest(value) for value in source_sha256.values()),
            "producer source inventory differs")
    return {"schema": wire.MANIFEST_SCHEMA, "profile": wire.PRODUCER_PROFILE,
            "target": wire.TARGET, "output_profile": "elf-relocatable",
            "executable_path": Path(executable).name,
            "executable_sha256": sha256(raw).hexdigest(),
            "executable_bytes": len(raw), "compiler_sha256": compiler_sha256,
            "image_sha256": image_sha256, "source_sha256": source_sha256,
            "cold_report_sha256": cold_report_sha256}


class _Selection:
    protocol = wire
    source_files = SOURCE_FILES

    def __init__(self, path, expected_sha256):
        wire = self.protocol
        source_files = self.source_files
        _require_host()
        require(_digest(expected_sha256), "exact lowercase manifest SHA256 required")
        manifest = _read(path, MAX_MANIFEST_BYTES)
        require(sha256(manifest.raw).hexdigest() == expected_sha256,
                "producer manifest differs from the operator pin")
        value = _decode(manifest.raw)
        fields = {"schema", "profile", "target", "output_profile", "executable_path",
                  "executable_sha256", "executable_bytes", "compiler_sha256",
                  "image_sha256", "source_sha256", "cold_report_sha256"}
        require(type(value) is dict and set(value) == fields,
                "producer selection has missing or unknown fields")
        require(value["schema"] == wire.MANIFEST_SCHEMA
                and value["profile"] == wire.PRODUCER_PROFILE
                and value["target"] == wire.TARGET
                and value["output_profile"] == "elf-relocatable",
                "unsupported producer selection profile")
        filename = value["executable_path"]
        require(type(filename) is str and filename and Path(filename).name == filename
                and filename not in {".", ".."}, "producer executable must be a sibling file")
        require(all(_digest(value[key]) for key in ("executable_sha256",
                "compiler_sha256", "image_sha256", "cold_report_sha256")),
                "producer selection requires executable, compiler, image and cold pins")
        require(type(value["executable_bytes"]) is int
                and 176 < value["executable_bytes"] <= MAX_EXECUTABLE_BYTES,
                "producer executable size is outside the bounded profile")
        sources = value["source_sha256"]
        require(type(sources) is dict and set(sources) == set(source_files)
                and all(_digest(digest) for digest in sources.values()),
                "producer source inventory differs")
        self.snapshots = [(manifest, MAX_MANIFEST_BYTES)]
        for name in source_files:
            snapshot = _read(_source_path(name), MAX_SOURCE_BYTES)
            require(sha256(snapshot.raw).hexdigest() == sources[name],
                    "installed producer source differs: " + name)
            self.snapshots.append((snapshot, MAX_SOURCE_BYTES))
        executable = _read(manifest.path.parent / filename, MAX_EXECUTABLE_BYTES)
        require(len(executable.raw) == value["executable_bytes"]
                and sha256(executable.raw).hexdigest() == value["executable_sha256"],
                "producer executable differs from its exact pin")
        _inspect_executable(executable.raw)
        self.snapshots.append((executable, MAX_EXECUTABLE_BYTES))
        self.value, self.sha256, self.executable = value, expected_sha256, executable.raw
        self.check()

    def check(self):
        for original, limit in self.snapshots:
            require(_read(original.path, limit) == original,
                    "producer source or executable changed during the operation")


@dataclass(frozen=True)
class NativeScalarLeafMachine:
    object_bytes: bytes
    text_bytes: bytes
    core_sha256: str
    input_sha256: str
    plan_bytes: bytes
    implementation_sha256: str
    export: str
    producer_receipt: dict
    profile: str = wire.PROFILE
    target: str = wire.TARGET
    scalar_instruction_profile: str | None = None


def _inspect_object(raw, export):
    require(type(raw) is bytes and 64 <= len(raw) <= wire.OUTPUT_BYTES,
            "native producer returned an oversized or empty object")
    require(raw[:16] == b"\x7fELF\x02\x01\x01" + bytes(9),
            "native producer did not return canonical ELF64")
    header = struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)
    section_at = header[5]
    require(header == (1, 62, 1, 0, 0, section_at, 0, 64, 0, 0, 64, 7, 5)
            and 64 <= section_at <= len(raw) - 448 and section_at + 448 == len(raw),
            "native object header is outside the single-leaf ET_REL profile")
    section = struct.unpack_from("<IIQQQQIIQQ", raw, section_at + 64)
    text_length = section[5]
    require(section == (1, 1, 6, 0, 64, text_length, 0, 0, 16, 0)
            and 14 <= text_length <= 10 * wire.MAX_OPS + 14
            and 64 + text_length <= section_at,
            "native object text is outside the bounded leaf profile")
    symbols = inspect_object_symbols(raw, "ELF64", 62)
    require(symbols["defined"] == frozenset({export}) and not symbols["undefined"],
            "native object imports or exports differ from the leaf frame")
    return raw[64:64 + text_length]


def _budget(timeout_seconds):
    require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
            and 0 < timeout_seconds <= 60, "native leaf deadline must be finite and in (0,60]")
    return time.monotonic() + timeout_seconds


def _remaining(deadline):
    result = deadline - time.monotonic()
    require(result > 0, "native leaf exhausted its original total deadline",
            "E_HIA_NATIVE_LEAF_TIMEOUT")
    return result


def _emit_internal(program, machine_plan, manifest, manifest_sha256, deadline):
    try:
        _require_host()
        _independent_producer_scope()
        checked = verify_program(program)
        _remaining(deadline)
        frame, plan_bytes, export = _frame(checked, machine_plan)
        selection = _Selection(manifest, manifest_sha256)
        _remaining(deadline)
        fd, seals = _sealed_executable(selection.executable)
        try:
            with tempfile.TemporaryDirectory(prefix="hia-native-leaf-") as directory:
                data, capture = _run(fd, frame, _remaining(deadline), directory, deadline=deadline)
        finally:
            os.close(fd)
        _remaining(deadline)
        text = _inspect_object(data, export)
        selection.check()
        _independent_producer_scope()
        _remaining(deadline)
        identity = sha256(json.dumps(selection.value["source_sha256"], sort_keys=True,
            separators=(",", ":")).encode("ascii")).hexdigest()
        receipt = {"schema": "hepta.hia.native-scalar-leaf-emission.v1",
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
            "claims": {"native_frame_and_plan_admission": True,
                       "native_instruction_and_elf_bytes": True,
                       "python_emitter_used": False, "external_assembler_used": False,
                       "external_linker_used": False, "fallback_used": False,
                       "compiler_executed": True, "generated_program_executed": False,
                       "independent_final_byte_proof": False,
                       "operator_pin_is_correctness_proof": False,
                       "whole_language_soundness_proved": False,
                       "production_mcp_activated": False}}
        return NativeScalarLeafMachine(data, text, checked.sha256,
            checked.input_sha256, plan_bytes, identity, export, receipt), selection
    except (SelfhostBuildRejected, HIAProgramRejected, ScalarLeafRejected, OSError) as error:
        _rethrow(error)


def emit_native_scalar_leaf(program, *, machine_plan, manifest, manifest_sha256,
                            timeout_seconds=10.0):
    """Emit an explicit v1 ET_REL object; never search a plan or claim proof.

    The paired operator manifest pin is required on each call. No environment
    variable or selected legacy backend helper can replace this producer.
    The original total deadline covers verification, capture and native work.
    """
    image, _selection = _emit_internal(program, machine_plan, manifest,
                                      manifest_sha256, _budget(timeout_seconds))
    return image
