"""Explicit operator-selected HIA cross-encoder for finite A64 commands.

The executable image runs on Linux x86-64; the returned bytes target A64.
This private typed packet never accepts an instruction word from Python.
The existing anonymous immutable RX loader remains trusted native code,
not a sandbox, a sealed ELF mapping or a backend-refinement proof.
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

SOURCE = _source_resource_path("examples/hia_bootstrap/arm64_encoding.hepta")
SCHEMA = "hepta.hia.arm64-encoding-native.v1"
HOST = "linux-x86_64-lp64"
COMMANDS = ("prologue", "move", "constant", "normalize", "load", "store",
            "add", "sub", "mul", "epilogue")
COMMAND_IDS = {name: index for index, name in enumerate(COMMANDS, 1)}
MAGIC = int.from_bytes(b"HIAA6401", "little")
ABI_REFUSAL = 0xfffffffd


class NativeArm64Encoding(NativeHiaJsonImage):
    """Ten commands, each admitted by HIA before output or cursor mutation."""

    def encode(self, command, *, destination=0, left=0, right=0, value=0, width=0):
        if type(command) is not str or command not in COMMAND_IDS:
            raise ValueError("unknown native A64 encoding command")
        operands = (destination, left, right, value, width)
        if any(type(item) is not int or not 0 <= item < 1 << 64 for item in operands):
            raise ValueError("native A64 encoding operands must be exact unsigned 64-bit integers")
        packet = struct.pack("<8Q", MAGIC, COMMAND_IDS[command], *operands, 0)
        source = ctypes.create_string_buffer(packet, 64)
        output = ctypes.create_string_buffer(b"\xa5" * 40, 40)
        workspace = ctypes.create_string_buffer(b"\x5a" * 8, 8)
        status = self._entry(source, 64, output, 40, workspace, 8)
        if source.raw != packet:
            raise RuntimeError("native A64 encoding changed its source packet")
        if status == ABI_REFUSAL:
            if output.raw != b"\xa5" * 40 or workspace.raw != b"\x5a" * 8:
                raise RuntimeError("native A64 encoding refusal changed private output")
            raise ValueError("native A64 encoding packet is outside the closed profile")
        if status != 0:
            raise RuntimeError("native A64 encoding returned an unknown status")
        length, = struct.unpack_from("<Q", output)
        cursor, = struct.unpack_from("<Q", workspace)
        lengths = {
            "prologue": {8 if value == 0 else 12},
            "move": {4}, "constant": {4, 8, 12, 16},
            "normalize": {0 if width == 64 else 8},
            "load": {8}, "store": {8}, "add": {4}, "sub": {4},
            "mul": {4}, "epilogue": {12},
        }
        if (length not in lengths[command] or cursor != 8 + length
                or output.raw[8 + length:] != b"\xa5" * (32 - length)):
            raise RuntimeError("native A64 encoding output contract differs")
        return output.raw[8:8 + length]


def installed_arm64_encoding(manifest_path: str) -> NativeArm64Encoding:
    """Load only an explicit local selection; no environment default or MCP route."""
    return _installed_json_image(manifest_path, SOURCE, SCHEMA, NativeArm64Encoding)


class Arm64EncodingSelection:
    """Capture the explicit manifest, source and image for one public emission.

    Rechecking these ordinary files complements the immutable native mapping.
    It does not prove CPython's loaded-source correspondence or qualify a cold
    compiler: the separate official builder enforces its exact-source gate.
    """

    def __init__(self, manifest_path, expected_sha256):
        if (type(expected_sha256) is not str
                or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None):
            raise ValueError("an exact A64 encoder manifest SHA256 is required")
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native A64 encoder manifest identity mismatch")
        value = json.loads(manifest.raw, object_pairs_hook=_unique_manifest_pairs)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                or value["schema"] != SCHEMA
                or any(type(value[key]) is not str
                       or re.fullmatch("[0-9a-f]{64}", value[key]) is None
                       for key in ("source_sha256", "image_sha256", "compiler_sha256"))):
            raise ValueError("invalid native A64 encoder manifest")
        source = _read(SOURCE, 1 << 20)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native A64 encoder source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native A64 encoder image identity mismatch")
        self._snapshots = ((manifest, 16384), (source, 1 << 20), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            "schema": SCHEMA, "host": HOST,
            "manifest_path": str(manifest.path), "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path), "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        self.encoding = installed_arm64_encoding(str(manifest.path))
        if (type(self.encoding) is not NativeArm64Encoding
                or self.encoding.image_sha256 != value["image_sha256"]
                or self.encoding.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native A64 encoder loaded identity mismatch")
        self.check()

    def check(self):
        for before, limit in self._snapshots:
            after = _read(before.path, limit)
            if before.raw != after.raw or before.identity != after.identity:
                raise ValueError("native A64 encoder selected file changed")
