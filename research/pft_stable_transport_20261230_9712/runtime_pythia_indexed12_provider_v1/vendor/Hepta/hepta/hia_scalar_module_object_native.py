"""Explicit Linux x86-64 typed scalar module and existing HIA linker images.

Trusted native images; this is not an executable sandbox. Selection maps code.
Graph/render/emit/link call only their fixed native entries. No Agent/MCP selection is added.
"""
from __future__ import annotations
import ctypes
from hashlib import sha256
import re
import struct
from .hia_json_preflight_native import (
    MAX_IMAGE_BYTES, NativeHiaJsonImage, _installed_json_image, _source_resource_path,
)
from .hia_native_helpers import _decode, _path, _read
from .hia_core_module_graph_image import (
    NativeCoreModuleGraph, SOURCE as GRAPH_SOURCE, SCHEMA as GRAPH_SCHEMA,
)
from .hia_core_json_frontend_native import (
    NativeCoreJsonFrontend, SOURCE as FRONTEND_SOURCE, SCHEMA as FRONTEND_SCHEMA,
)
from .hia_scalar_helper_module_frontend_native import (
    NativeScalarHelperModuleFrontend, SOURCE as MODULE_FRONTEND_SOURCE,
    SCHEMA as MODULE_FRONTEND_SCHEMA,
)

SOURCES = {
    'object': _source_resource_path('examples/hia_bootstrap/scalar_module_object.hepta'),
    'helper-object': _source_resource_path('examples/hia_bootstrap/scalar_helper_module_object.hepta'),
    'linker': _source_resource_path('examples/hia_bootstrap/elf_static_linker.hepta'),
}
SOURCE = SOURCES['object']
SCHEMA = 'hepta.hia.scalar-module-object-native.v1'
PROFILE = 'hia.scalar-module-slots.v1-linux-x86_64'
HELPER_SOURCE = SOURCES['helper-object']
HELPER_SCHEMA = 'hepta.hia.scalar-helper-module-object-native.v2'
HELPER_PROFILE = 'hia.scalar-helper-slots.v2-linux-x86_64'
NATIVE_RENDER_PROFILE = 'hia.scalar-helper-native-render.v3-linux-x86_64'
HELPER_MAGIC = int.from_bytes(b'HIAMODC2', 'little')
LINK_SOURCE = SOURCES['linker']
LINK_SCHEMA = 'hepta.hia.elf-linker-native.v1'
MAGIC = int.from_bytes(b'HIAMODC1', 'little')
LIMIT = 1 << 20
LINK_LIMIT = 8 << 20
LINK_WORKSPACE = 16 << 20

class NativeScalarModuleObject(NativeHiaJsonImage):
    def emit_module(self, packet: bytes) -> bytes:
        if type(packet) is not bytes or not 64 <= len(packet) <= LIMIT:
            raise ValueError('typed scalar module packet exceeds the unchanged 1 MiB limit')
        source = ctypes.create_string_buffer(packet, len(packet))
        output = ctypes.create_string_buffer(b'\xa5' * LIMIT, LIMIT)
        workspace = ctypes.create_string_buffer(LIMIT)
        result = self._entry(source, len(packet), output, LIMIT, workspace, LIMIT)
        if source.raw != packet:
            raise RuntimeError('native module producer changed input bytes')
        if result in (0xffffffff, 0xfffffffe):
            if output.raw != b'\xa5' * LIMIT:
                raise RuntimeError('native module refusal modified output')
            if result == 0xfffffffe:
                raise OverflowError('native module object exceeds unchanged capacity')
            raise ValueError('outside pure scalar one-block typed module profile')
        if not 64 <= result <= LIMIT:
            raise RuntimeError('native module producer returned an invalid full-width length')
        obj = output.raw[:result]
        if (obj[:7] != b'\x7fELF\x02\x01\x01'
                or struct.unpack_from('<HH', obj, 16) != (1, 62)
                or output.raw[result:] != b'\xa5' * (LIMIT - result)):
            raise RuntimeError('native module producer output shape differs')
        return obj

class NativeScalarHelperModuleObject(NativeScalarModuleObject):
    """The same bounded byte ABI, selected by its independent v2 source/image."""


class NativeModuleElfLinker(NativeHiaJsonImage):
    def link(self, objects: tuple[bytes, ...], entry: bytes) -> bytes:
        if (type(objects) is not tuple or not 1 <= len(objects) <= 64
                or any(type(obj) is not bytes or not 64 <= len(obj) <= LIMIT for obj in objects)
                or type(entry) is not bytes or not 1 <= len(entry) <= 128):
            raise ValueError('outside finite module linker input profile')
        packet = (struct.pack('<4Q', int.from_bytes(b'HIALNK01', 'little'),
                              len(objects), len(entry), 0)
                  + entry + b''.join(struct.pack('<Q', len(obj)) + obj for obj in objects))
        if len(packet) > LINK_LIMIT:
            raise OverflowError('module linker frame exceeds its existing 8 MiB limit')
        source = ctypes.create_string_buffer(packet, len(packet))
        output = ctypes.create_string_buffer(b'\xa5' * LINK_LIMIT, LINK_LIMIT)
        workspace = ctypes.create_string_buffer(LINK_WORKSPACE)
        result = self._entry(source, len(packet), output, LINK_LIMIT, workspace, LINK_WORKSPACE)
        if source.raw != packet:
            raise RuntimeError('native linker changed object frame')
        if result in (0xffffffff, 0xfffffffe):
            if output.raw != b'\xa5' * LINK_LIMIT:
                raise RuntimeError('native linker refusal modified output')
            if result == 0xfffffffe:
                raise OverflowError('native module link exceeds existing linker capacity')
            raise ValueError('native HIA linker refused module symbols or relocations')
        if not 64 <= result <= LINK_LIMIT:
            raise RuntimeError('native linker returned an invalid full-width length')
        result_bytes = output.raw[:result]
        if (result_bytes[:7] != b'\x7fELF\x02\x01\x01'
                or struct.unpack_from('<HH', result_bytes, 16) != (2, 62)
                or output.raw[result:] != b'\xa5' * (LINK_LIMIT - result)):
            raise RuntimeError('native linker output shape differs')
        return result_bytes

class ModuleImageSelection:
    """Closed image roles with complete manifest/source/image custody."""
    def __init__(self, role: str, manifest_path, expected_sha256: str):
        roles = {
            'graph': (GRAPH_SOURCE, GRAPH_SCHEMA, NativeCoreModuleGraph),
            'object': (SOURCE, SCHEMA, NativeScalarModuleObject),
            'helper-object': (HELPER_SOURCE, HELPER_SCHEMA, NativeScalarHelperModuleObject),
            'core-frontend': (FRONTEND_SOURCE, FRONTEND_SCHEMA, NativeCoreJsonFrontend),
            'helper-module-frontend': (MODULE_FRONTEND_SOURCE, MODULE_FRONTEND_SCHEMA,
                                       NativeScalarHelperModuleFrontend),
            'linker': (LINK_SOURCE, LINK_SCHEMA, NativeModuleElfLinker),
        }
        if type(role) is not str or role not in roles:
            raise ValueError('unknown typed module image role')
        if type(expected_sha256) is not str or re.fullmatch('[0-9a-f]{64}', expected_sha256) is None:
            raise ValueError('an exact selected manifest SHA256 is required')
        source_path, schema, factory = roles[role]
        manifest = _read(_path(manifest_path), 16384)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError('module image manifest identity mismatch')
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                'schema', 'source_sha256', 'image_path', 'image_sha256', 'compiler_sha256'}
                or value['schema'] != schema
                or any(type(value[k]) is not str or re.fullmatch('[0-9a-f]{64}', value[k]) is None
                       for k in ('source_sha256', 'image_sha256', 'compiler_sha256'))):
            raise ValueError('invalid typed module image manifest')
        source = _read(source_path, 1 << 20)
        image = _read(_path(value['image_path'], manifest.path.parent), MAX_IMAGE_BYTES)
        if (sha256(source.raw).hexdigest() != value['source_sha256']
                or sha256(image.raw).hexdigest() != value['image_sha256']):
            raise ValueError('typed module source/image identity mismatch')
        self._snapshots = ((manifest, 16384), (source, 1 << 20), (image, MAX_IMAGE_BYTES))
        self.identity = tuple(sorted({
            'role': role, 'schema': schema, 'host': 'linux-x86_64-lp64',
            'manifest_path': str(manifest.path), 'manifest_sha256': expected_sha256,
            'source_sha256': value['source_sha256'], 'image_path': str(image.path),
            'image_sha256': value['image_sha256'], 'compiler_sha256': value['compiler_sha256'],
        }.items()))
        self.native = _installed_json_image(str(manifest.path), source_path, schema, factory)
        if (type(self.native) is not factory
                or self.native.image_sha256 != value['image_sha256']
                or self.native.admitted_source_sha256 != value['source_sha256']):
            raise ValueError('loaded typed module image identity mismatch')
        self.check()

    def check(self):
        for original, maximum in self._snapshots:
            if _read(original.path, maximum) != original:
                raise ValueError('selected typed module file changed')
