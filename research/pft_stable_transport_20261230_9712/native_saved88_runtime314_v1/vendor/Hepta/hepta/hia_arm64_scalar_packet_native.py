"""Selected native HIA Core JSON to name-preserving HIALOW01 packets.

This is a bounded representation owner, not semantic Core admission or an A64
backend. Callers still admit the exact Core and scalar target before emission;
the separate HIA lowerer independently checks all names, uses and widths.
"""
from __future__ import annotations

import ctypes
from hashlib import sha256
import re
import struct

from .hia_json_decode_native import arena_sizes
from .hia_json_preflight_native import (
    MAX_BYTES, MAX_IMAGE_BYTES, NativeHiaJsonImage, _installed_json_image,
    _source_resource_path,
)
from .hia_native_helpers import _decode, _path, _read

SOURCE = _source_resource_path("examples/hia_bootstrap/arm64_scalar_packet.hepta")
SCHEMA = "hepta.hia.arm64-scalar-packet-native.v1"
HOST = "linux-x86_64-lp64"
CORE_MAX_NODES = 262144
CORE_MAX_DEPTH = 64
MAX_PACKET_BYTES = 30432
MAGIC = int.from_bytes(b"HIALOW01", "little")


class NativeArm64ScalarPacket(NativeHiaJsonImage):
    """One immutable Core wire per native representation invocation."""

    def pack_core(self, wire: bytes) -> bytes:
        if type(wire) is not bytes or len(wire) > MAX_BYTES:
            raise ValueError("a bounded exact Core byte string is required")
        arena_size, key_size = arena_sizes(
            len(wire), CORE_MAX_NODES, CORE_MAX_DEPTH)
        output_size = max(MAX_PACKET_BYTES, key_size)
        source = ctypes.create_string_buffer(wire, max(1, len(wire)))
        output = ctypes.create_string_buffer(output_size)
        workspace = ctypes.create_string_buffer(arena_size)
        result = self._entry(
            source, len(wire), output, output_size, workspace, arena_size)
        if source.raw[:len(wire)] != wire:
            raise RuntimeError("native scalar packet changed its source bytes")
        if result == 0xfffffffe:
            raise OverflowError("HIA scalar packet exceeds Core node/depth limits")
        if result == 0xfffffffc:
            raise ValueError("HIA scalar packet: duplicate decoded object key")
        if result == 0xffffffff:
            raise ValueError("HIA scalar packet: invalid JSON syntax or Unicode")
        if result == 0xfffffffb:
            raise ValueError("Core is outside the finite scalar packet representation")
        if result == 0xfffffffd:
            raise RuntimeError("native scalar packet rejected its scratch profile")
        if not 192 <= result <= MAX_PACKET_BYTES:
            raise RuntimeError("native scalar packet returned an invalid length")
        packet = output.raw[:result]
        magic, params, ops, width, returned, r0, r1, r2 = struct.unpack_from("<8Q", packet)
        if (magic != MAGIC or params > 6 or ops > 64 or params + ops < 1
                or result != 192 + (params + ops) * 432
                or width not in (8, 32, 64) or not 1 <= returned <= 128
                or (r0, r1, r2) != (0, 0, 0)):
            raise RuntimeError("native scalar packet output header differs")
        return packet


def installed_arm64_scalar_packet(manifest_path: str) -> NativeArm64ScalarPacket:
    return _installed_json_image(
        manifest_path, SOURCE, SCHEMA, NativeArm64ScalarPacket)


class Arm64ScalarPacketSelection:
    """Fixed manifest/source/image custody; image mapping is not a packet call."""

    def __init__(self, manifest_path, expected_sha256):
        if (type(expected_sha256) is not str
                or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None):
            raise ValueError("an exact scalar packet manifest SHA256 is required")
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native scalar packet manifest identity mismatch")
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256",
                "compiler_sha256"} or value["schema"] != SCHEMA
                or any(type(value[name]) is not str or
                       re.fullmatch("[0-9a-f]{64}", value[name]) is None
                       for name in ("source_sha256", "image_sha256",
                                    "compiler_sha256"))):
            raise ValueError("invalid native scalar packet manifest")
        source = _read(SOURCE, 1 << 20)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native scalar packet source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native scalar packet image identity mismatch")
        self._snapshots = (
            (manifest, 16384), (source, 1 << 20), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            "schema": SCHEMA, "host": HOST,
            "manifest_path": str(manifest.path),
            "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path), "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        self.packet = installed_arm64_scalar_packet(str(manifest.path))
        if (type(self.packet) is not NativeArm64ScalarPacket
                or self.packet.image_sha256 != value["image_sha256"]
                or self.packet.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native scalar packet loaded identity mismatch")
        self.check()

    def check(self):
        for before, maximum in self._snapshots:
            if _read(before.path, maximum) != before:
                raise ValueError("native scalar packet selected file changed")
