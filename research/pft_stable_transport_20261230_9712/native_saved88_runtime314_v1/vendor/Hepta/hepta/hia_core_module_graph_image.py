"""Low-level fixed HIA Core module graph image bridge.

The public graph module aliases these same constants, exception and class.
No workspace parsing, publication, producer selection or build pipeline is
imported here. Image loading and entry semantics keep their original bounds.
"""
from __future__ import annotations
import ctypes
import struct
from .hia_json_preflight_native import NativeHiaJsonImage, _source_resource_path

SOURCE = _source_resource_path('examples/hia_bootstrap/core_module_graph.hepta')
SCHEMA = 'hepta.hia.core-module-graph-native.v1'
WORKSPACE_SCHEMA = 'hepta.hia.core-workspace.v1'
MAGIC = int.from_bytes(b'HIAMOD01', 'little')
RESULT = int.from_bytes(b'HIAMOR01', 'little')
NONE = (1 << 64) - 1
MAX_BYTES = 8 << 20
ERRORS = {
    0xffffffff: 'invalid normalized module facts or identifiers',
    0xfffffffe: 'insufficient result or workspace buffers',
    0xfffffffd: 'duplicate module', 0xfffffffc: 'duplicate local function',
    0xfffffffb: 'import alias collides with local function or prior alias',
    0xfffffffa: 'imported module not found', 0xfffffff9: 'imported function not found',
    0xfffffff8: 'entry module not found', 0xfffffff7: 'exported function not found',
    0xfffffff6: 'duplicate exported function', 0xfffffff5: 'imported function is private',
    0xfffffff2: 'unresolved call', 0xfffffff1: 'module dependency cycle',
}

class CoreModuleRejected(ValueError):
    pass

class NativeCoreModuleGraph(NativeHiaJsonImage):
    def run(self, wire):
        if type(wire) is not bytes or not 80 <= len(wire) <= MAX_BYTES:
            raise CoreModuleRejected('outside native Core module fact profile')
        _, nm, nf, ni, nc, nx, *_ = struct.unpack_from('<10Q', wire)
        if nm > 1024 or nf > 1024 or ni > 4096 or nc > 16384 or nx > 1024:
            raise CoreModuleRejected('invalid native Core module allocation counts')
        size = 64 + 8 * (nm + ni + nc + nx)
        source = ctypes.create_string_buffer(wire, len(wire))
        output = ctypes.create_string_buffer(size)
        state = ctypes.create_string_buffer(size + 8 * (nf + nm))
        status = self._entry(source, len(wire), output, size, state, len(state))
        if status in ERRORS:
            raise CoreModuleRejected('E_HIA_CORE_MODULE: ' + ERRORS[status])
        if status != size:
            raise CoreModuleRejected('invalid native Core module return')
        return output.raw
