"""Explicit HIA container owner for two finite A64 relocatable object formats.

The native image runs on Linux x86-64. Runtime Python marshals one typed
command, a C symbol name and raw text; no pre-encoded header is supplied.
The existing anonymous immutable RX loader remains trusted native code,
not a sandbox, sealed ELF mapping or machine-refinement proof.
"""
from __future__ import annotations

import ctypes
from hashlib import sha256
import json
import re
import struct

from .hia_arm64_encoding_native import HOST
from .hia_json_preflight_native import (
    MAX_IMAGE_BYTES, NativeHiaJsonImage, _installed_json_image,
    _source_resource_path, _unique_manifest_pairs,
)
from .hia_native_helpers import _path, _read

SOURCE = _source_resource_path("examples/hia_bootstrap/arm64_object_container.hepta")
SCHEMA = "hepta.hia.arm64-object-container-native.v1"
MAGIC = int.from_bytes(b"HIAA64O1", "little")
ABI_REFUSAL = 0xfffffffd
COMMANDS = {"aarch64-linux-android": 1, "arm64-apple-macos13": 2}
MAX_NAME_BYTES = 192
MAX_TEXT_BYTES = 2464
MAX_INPUT_BYTES = 2720
MAX_OBJECT_BYTES = 4096
OUTPUT_BYTES = 4104
WORKSPACE_BYTES = 8
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,191}\Z")


def _expected_size(target, name_size, text_size):
    """Check the declared output shape, without reproducing container fields."""
    if target == "aarch64-linux-android":
        symbol_at = (64 + text_size + 7) & -8
        return ((symbol_at + 96 + name_size + 5 + 60 + 7) & -8) + 448
    symbol_at = (320 + text_size + 7) & -8
    return symbol_at + 16 + name_size + 3


class NativeArm64ObjectContainer(NativeHiaJsonImage):
    """Private byte ABI with complete refusal and unused-output checks."""

    def wrap(self, target, symbol, text):
        if type(target) is not str or target not in COMMANDS:
            raise ValueError("one exact supported A64 object target is required")
        if type(symbol) is not str or _NAME.fullmatch(symbol) is None:
            raise ValueError("one bounded ordinary ASCII C symbol is required")
        if type(text) is not bytes or not 0 < len(text) <= MAX_TEXT_BYTES or len(text) % 4:
            raise ValueError("bounded nonempty four-byte-aligned text is required")
        name = symbol.encode("ascii")
        packet = struct.pack("<8Q", MAGIC, COMMANDS[target], len(name), len(text), 0, 0, 0, 0)
        packet += name + text
        if len(packet) > MAX_INPUT_BYTES:
            raise ValueError("native A64 object packet exceeds its closed bound")
        source = ctypes.create_string_buffer(packet, len(packet))
        output = ctypes.create_string_buffer(b"\xa5" * OUTPUT_BYTES, OUTPUT_BYTES)
        workspace = ctypes.create_string_buffer(b"\x5a" * WORKSPACE_BYTES, WORKSPACE_BYTES)
        status = self._entry(source, len(packet), output, OUTPUT_BYTES, workspace, WORKSPACE_BYTES)
        if source.raw != packet:
            raise RuntimeError("native A64 object container changed its source packet")
        if status == ABI_REFUSAL:
            if output.raw != b"\xa5" * OUTPUT_BYTES or workspace.raw != b"\x5a" * WORKSPACE_BYTES:
                raise RuntimeError("native A64 object refusal changed private output")
            raise ValueError("native A64 object packet is outside the closed profile")
        if status != 0:
            raise RuntimeError("native A64 object container returned an unknown status")
        length, = struct.unpack_from("<Q", output)
        cursor, = struct.unpack_from("<Q", workspace)
        expected = _expected_size(target, len(name), len(text))
        if (length != expected or not 0 < length <= MAX_OBJECT_BYTES
                or cursor != 8 + length
                or output.raw[8 + length:] != b"\xa5" * (MAX_OBJECT_BYTES - length)):
            raise RuntimeError("native A64 object output contract differs")
        return output.raw[8:8 + length]


def installed_arm64_object_container(manifest_path: str) -> NativeArm64ObjectContainer:
    """Only an explicit local operator selection; no default or MCP route."""
    return _installed_json_image(manifest_path, SOURCE, SCHEMA, NativeArm64ObjectContainer)


class Arm64ObjectContainerSelection:
    """Capture one exact manifest/source/image and recheck ordinary-file custody."""

    def __init__(self, manifest_path, expected_sha256):
        if (type(expected_sha256) is not str
                or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None):
            raise ValueError("an exact A64 container manifest SHA256 is required")
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native A64 container manifest identity mismatch")
        value = json.loads(manifest.raw, object_pairs_hook=_unique_manifest_pairs)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                or value["schema"] != SCHEMA
                or any(type(value[key]) is not str
                       or re.fullmatch("[0-9a-f]{64}", value[key]) is None
                       for key in ("source_sha256", "image_sha256", "compiler_sha256"))):
            raise ValueError("invalid native A64 container manifest")
        source = _read(SOURCE, 1 << 20)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native A64 container source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native A64 container image identity mismatch")
        self._snapshots = ((manifest, 16384), (source, 1 << 20), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            "schema": SCHEMA, "host": HOST,
            "manifest_path": str(manifest.path), "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path), "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        self.container = installed_arm64_object_container(str(manifest.path))
        if (type(self.container) is not NativeArm64ObjectContainer
                or self.container.image_sha256 != value["image_sha256"]
                or self.container.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native A64 container loaded identity mismatch")
        self.check()

    def check(self):
        for before, limit in self._snapshots:
            after = _read(before.path, limit)
            if before.raw != after.raw or before.identity != after.identity:
                raise ValueError("native A64 container selected file changed")
