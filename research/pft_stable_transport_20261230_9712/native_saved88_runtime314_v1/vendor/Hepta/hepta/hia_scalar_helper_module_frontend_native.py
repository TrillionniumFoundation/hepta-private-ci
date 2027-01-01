"""Fixed HIA module-JSON -> HIAMODC2 byte owner, without a hosted packer.

Python allocates/custodies the original bytes and reads their bounded extents.
The HIA image performs JSON decoding, import type/effect encoding and actual
assembly/packet emission. The existing HIA helper object and linker still
perform semantic/interface checks; this representation grants no admission.
"""
from __future__ import annotations

import ctypes
import struct

from .hia_json_decode_native import arena_sizes
from .hia_json_preflight_native import (
    MAX_BYTES, MAX_DEPTH, MAX_NODES, NativeHiaJsonImage, _source_resource_path,
)

SOURCE = _source_resource_path('examples/hia_bootstrap/scalar_helper_module_frontend.hepta')
SCHEMA = 'hepta.hia.scalar-helper-module-frontend-native.v1'
INPUT_SCHEMA = 'hepta.hia.module-json.v1'
PROFILE = 'hia.scalar-helper-native-packet.v4-linux-x86_64'
OUTPUT_LIMIT = 1 << 20
MAGIC = int.from_bytes(b'HIAMODC2', 'little')


def packet_assembly(packet: bytes) -> bytes:
    """Extract the HIA-produced body; never assign type/effect codes or repack."""
    if type(packet) is not bytes or not 64 <= len(packet) <= OUTPUT_LIMIT:
        raise ValueError('invalid HIA module packet extent')
    magic, version, module_size, imports, exports, source_size, zero1, zero2 = (
        struct.unpack_from('<8Q', packet))
    if (magic != MAGIC or version != 2 or not 1 <= module_size <= 128
            or imports > 127 or exports > 128 or not 1 <= source_size <= OUTPUT_LIMIT
            or zero1 != 0 or zero2 != 0):
        raise ValueError('invalid fixed HIAMODC2 packet header')
    offset = 64 + module_size
    if offset > len(packet):
        raise ValueError('truncated HIA module name')
    for _ in range(imports):
        if offset > len(packet) or 176 > len(packet) - offset:
            raise ValueError('truncated HIA module import')
        sizes = struct.unpack_from('<3Q', packet, offset)
        if any(not 1 <= size <= 128 for size in sizes):
            raise ValueError('invalid HIA module import name extent')
        offset += 176 + sum(sizes)
        if offset > len(packet):
            raise ValueError('truncated HIA module import names')
    for _ in range(exports):
        if offset > len(packet) or 16 > len(packet) - offset:
            raise ValueError('truncated HIA module export')
        sizes = struct.unpack_from('<2Q', packet, offset)
        if any(not 1 <= size <= 128 for size in sizes):
            raise ValueError('invalid HIA module export name extent')
        offset += 16 + sum(sizes)
        if offset > len(packet):
            raise ValueError('truncated HIA module export names')
    if source_size != len(packet) - offset:
        raise ValueError('HIA module packet and assembly extents disagree')
    return packet[offset:]


class NativeScalarHelperModuleFrontend(NativeHiaJsonImage):
    """Same borrowed three-buffer ABI; a distinct source/image/schema."""

    def pack_module(self, wire: bytes, *, max_nodes: int = MAX_NODES,
                    max_depth: int = MAX_DEPTH, output_profile: str = 'flat') -> bytes:
        if (type(wire) is not bytes or len(wire) > MAX_BYTES
                or type(max_nodes) is not int or not 1 <= max_nodes <= MAX_NODES
                or type(max_depth) is not int or not 0 <= max_depth <= MAX_DEPTH
                or type(output_profile) is not str or output_profile not in ('flat', 'elf')):
            raise ValueError('outside explicit HIA module JSON representation profile')
        workspace_size, key_size = arena_sizes(len(wire), max_nodes, max_depth)
        output_size = max(OUTPUT_LIMIT, key_size)
        source = ctypes.create_string_buffer(wire, max(1, len(wire)))
        output = ctypes.create_string_buffer(output_size)
        workspace = ctypes.create_string_buffer(workspace_size)
        struct.pack_into('<QQ', workspace, 48, max_nodes, max_depth)
        struct.pack_into('<Q', workspace, 40, ('flat', 'elf').index(output_profile))
        result = self._entry(source, len(wire), output, output_size, workspace, workspace_size)
        if source.raw[:len(wire)] != wire:
            raise RuntimeError('HIA module frontend changed retained input bytes')
        if result == 0xfffffffe:
            raise OverflowError('HIA module JSON node/depth budget exceeded')
        if result == 0xfffffffa:
            raise OverflowError('HIA module packet exceeds unchanged 1 MiB compiler input')
        if result in (0xffffffff, 0xfffffffc, 0xfffffffb):
            raise ValueError('invalid JSON, duplicate key or outside fixed module representation')
        if result == 0xfffffffd:
            raise RuntimeError('HIA module frontend rejected its scratch profile')
        if not 64 <= result <= OUTPUT_LIMIT:
            raise RuntimeError('invalid HIA module frontend full-width return')
        packet = output.raw[:result]
        packet_assembly(packet)
        return packet
