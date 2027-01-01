"""Explicit HIA owner of finite A64 scalar SSA lowering and text bytes.

Core admission and this representation-only packet marshaller remain hosted.
The Linux x86-64 HIA image resolves original names, assigns stack slots and
frames, traverses all records, and encodes the complete A64 text. No hosted
slot map, instruction command list or instruction words are accepted.
"""
from __future__ import annotations

import ctypes
from hashlib import sha256
import json
import re
import struct

from .hia_json_preflight_native import (
    MAX_IMAGE_BYTES, NativeHiaJsonImage, _installed_json_image,
    _source_resource_path, _unique_manifest_pairs,
)
from .hia_native_helpers import _path, _read

SOURCE = _source_resource_path("examples/hia_bootstrap/arm64_scalar_lowering.hepta")
SCHEMA = "hepta.hia.arm64-scalar-lowering-native.v1"
HOST = "linux-x86_64-lp64"
MAGIC = int.from_bytes(b"HIALOW01", "little")
ABI_REFUSAL = 0xfffffffd
WIDTHS = {"u8": 8, "u32": 32, "u64": 64}
OPCODES = {"const": 1, "int.add.wrap": 2, "int.sub.wrap": 3, "int.mul.wrap": 4}
MAX_PACKET_BYTES = 30432
MAX_TEXT_BYTES = 2464
OUTPUT_BYTES = 16 + MAX_TEXT_BYTES


def _name_slot(name):
    if type(name) is not str:
        raise ValueError("scalar lowering names must be exact strings")
    raw = name.encode("ascii")
    if len(raw) > 128:
        raise ValueError("scalar lowering name exceeds its fixed wire slot")
    return len(raw), raw.ljust(128, b"\0")


def scalar_lowering_packet(function, block):
    """Serialize admitted Core fields without resolving or lowering any name.

    The finite Core API must admit its immutable program before this call.
    These bounds keep marshalling bounded; HIA independently checks the
    complete packet, including every definition/use/type and padding byte.
    """
    parameters = block["params"]
    operations = block["ops"]
    if len(parameters) > 6 or len(operations) > 64:
        raise ValueError("scalar lowering packet exceeds the finite record counts")
    return_length, return_slot = _name_slot(block["term"]["values"][0])
    packet = bytearray(struct.pack(
        "<8Q", MAGIC, len(parameters), len(operations),
        WIDTHS[function["returns"][0]], return_length, 0, 0, 0))
    packet.extend(return_slot)

    def record(opcode, width, value, result_name, left_name="", right_name=""):
        if type(value) is not int or not 0 <= value < 1 << 64:
            raise ValueError("scalar lowering constants must be exact unsigned words")
        result_length, result_slot = _name_slot(result_name)
        left_length, left_slot = _name_slot(left_name)
        right_length, right_slot = _name_slot(right_name)
        packet.extend(struct.pack(
            "<6Q", opcode, width, value, result_length, left_length, right_length))
        packet.extend(result_slot)
        packet.extend(left_slot)
        packet.extend(right_slot)

    for parameter in parameters:
        record(0, WIDTHS[parameter["type"]], 0, parameter["name"])
    for operation in operations:
        result = operation["out"][0]
        opcode = OPCODES[operation["op"]]
        if opcode == 1:
            record(opcode, WIDTHS[result["type"]], operation["attrs"]["value"],
                   result["name"])
        else:
            record(opcode, WIDTHS[result["type"]], 0, result["name"],
                   operation["args"][0], operation["args"][1])
    if len(packet) > MAX_PACKET_BYTES:
        raise ValueError("scalar lowering packet exceeds its byte bound")
    return bytes(packet)


class NativeArm64ScalarLowering(NativeHiaJsonImage):
    """One complete name-preserving function packet per native invocation."""

    def lower_packet(self, packet):
        if (type(packet) is not bytes
                or not 192 <= len(packet) <= MAX_PACKET_BYTES):
            raise ValueError("a bounded exact scalar lowering packet is required")
        source = ctypes.create_string_buffer(packet, len(packet))
        output = ctypes.create_string_buffer(b"\xa5" * OUTPUT_BYTES, OUTPUT_BYTES)
        workspace = ctypes.create_string_buffer(b"\x5a" * 8, 8)
        status = self._entry(source, len(packet), output, OUTPUT_BYTES, workspace, 8)
        if source.raw != packet:
            raise RuntimeError("native scalar lowering changed its source packet")
        if status == ABI_REFUSAL:
            if (output.raw != b"\xa5" * OUTPUT_BYTES
                    or workspace.raw != b"\x5a" * 8):
                raise RuntimeError("native scalar lowering refusal changed private output")
            raise ValueError("native scalar lowering packet is outside the closed profile")
        if status != 0:
            raise RuntimeError("native scalar lowering returned an unknown status")
        length, frame = struct.unpack_from("<2Q", output)
        cursor, = struct.unpack_from("<Q", workspace)
        if (not 0 < length <= MAX_TEXT_BYTES or length % 4
                or not 16 <= frame <= 560 or frame % 16
                or cursor != 16 + length
                or output.raw[16 + length:] != b"\xa5" * (MAX_TEXT_BYTES - length)):
            raise RuntimeError("native scalar lowering output contract differs")
        return output.raw[16:16 + length], frame


def installed_arm64_scalar_lowering(manifest_path: str) -> NativeArm64ScalarLowering:
    """Load an explicit local selection through the unchanged native loader."""
    return _installed_json_image(
        manifest_path, SOURCE, SCHEMA, NativeArm64ScalarLowering)


class Arm64ScalarLoweringSelection:
    """Retain source, manifest, image and compiler identities for one emission."""

    def __init__(self, manifest_path, expected_sha256):
        if (type(expected_sha256) is not str
                or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None):
            raise ValueError("an exact scalar lowering manifest SHA256 is required")
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native scalar lowering manifest identity mismatch")
        value = json.loads(manifest.raw, object_pairs_hook=_unique_manifest_pairs)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                or value["schema"] != SCHEMA
                or any(type(value[key]) is not str
                       or re.fullmatch("[0-9a-f]{64}", value[key]) is None
                       for key in ("source_sha256", "image_sha256", "compiler_sha256"))):
            raise ValueError("invalid native scalar lowering manifest")
        source = _read(SOURCE, 1 << 20)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native scalar lowering source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native scalar lowering image identity mismatch")
        self._snapshots = ((manifest, 16384), (source, 1 << 20), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            "schema": SCHEMA, "host": HOST,
            "manifest_path": str(manifest.path), "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path), "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        self.lowering = installed_arm64_scalar_lowering(str(manifest.path))
        if (type(self.lowering) is not NativeArm64ScalarLowering
                or self.lowering.image_sha256 != value["image_sha256"]
                or self.lowering.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native scalar lowering loaded identity mismatch")
        self.check()

    def check(self):
        for before, limit in self._snapshots:
            after = _read(before.path, limit)
            if before.raw != after.raw or before.identity != after.identity:
                raise ValueError("native scalar lowering selected file changed")
