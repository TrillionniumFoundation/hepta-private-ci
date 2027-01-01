"""Explicit native assembly representation; independent Core admission follows."""
from __future__ import annotations
import ctypes
import os
import struct

from .hia_json_preflight_native import NativeHiaJsonImage, _installed_json_image, _source_resource_path

SOURCE = _source_resource_path('examples/hia_bootstrap/assembly_core_frontend.hepta')
SCHEMA = 'hepta.hia.assembly-core-native.v1'
SELECTOR = 'HEPTA_HIA_ASSEMBLY_CORE_MANIFEST'
MAX_SOURCE_BYTES = 1 << 20
MAX_OUTPUT_BYTES = 8 << 20
WORKSPACE_BYTES = 65536


class NativeAssemblyCoreFrontend(NativeHiaJsonImage):
    def render(self, source: bytes) -> bytes:
        """Translate v1/v2 syntax, without granting VerifiedProgram authority."""
        return self._render(source, positions=False)[0]

    def render_with_positions(self, source: bytes) -> tuple[bytes, bytes]:
        """Return Core representation and fixed native source-position records."""
        return self._render(source, positions=True)

    def _render(self, source: bytes, *, positions: bool) -> tuple[bytes, bytes]:
        from .hia_agent_assembly import HIAAssemblyRejected
        if type(source) is not bytes:
            raise HIAAssemblyRejected('native assembly source must be UTF-8 bytes')
        if len(source) > MAX_SOURCE_BYTES:
            raise HIAAssemblyRejected('source exceeds byte budget', 'E_HIA_ASSEMBLY_LIMIT')
        original = ctypes.create_string_buffer(source, max(1, len(source)))
        output = ctypes.create_string_buffer(MAX_OUTPUT_BYTES)
        record_capacity = len(source) + 1 if positions else 0
        workspace_size = WORKSPACE_BYTES + record_capacity * 128
        workspace = ctypes.create_string_buffer(workspace_size)
        struct.pack_into('<Q', workspace, 136, int(positions))
        result = self._entry(original, len(source), output, MAX_OUTPUT_BYTES,
                             workspace, workspace_size)
        line = struct.unpack_from('<Q', workspace, 112)[0] or None
        if result == 0xfffffffe:
            raise HIAAssemblyRejected('native assembly syntax/representation budget exceeded',
                                      'E_HIA_ASSEMBLY_LIMIT', line=line)
        if result == 0xffffffff:
            raise HIAAssemblyRejected('native assembly syntax refused', line=line)
        if not 0 < result <= MAX_OUTPUT_BYTES:
            raise RuntimeError('native assembly frontend returned an invalid status')
        count = struct.unpack_from('<Q', workspace, 144)[0]
        if count > record_capacity:
            raise RuntimeError('native assembly position count exceeds its workspace')
        records = ctypes.string_at(ctypes.addressof(workspace) + WORKSPACE_BYTES, count * 128)
        return ctypes.string_at(output, result), records


def installed_frontend(manifest_path: str) -> NativeAssemblyCoreFrontend:
    return _installed_json_image(manifest_path, SOURCE, SCHEMA, NativeAssemblyCoreFrontend)


def selected_frontend() -> NativeAssemblyCoreFrontend | None:
    """Only an operator-pinned worker bundle can replace the public parser."""
    selected = os.environ.get(SELECTOR)
    if selected is None:
        from .hia_native_helpers import native_helpers_identity
        native_helpers_identity()
        return None
    if not selected:
        raise ValueError('native assembly selector must not be empty')
    from .hia_native_helpers import native_helpers_identity
    if 'native_helpers_sha256' not in native_helpers_identity():
        raise ValueError('native assembly selection requires its pinned helper bundle')
    return installed_frontend(selected)
