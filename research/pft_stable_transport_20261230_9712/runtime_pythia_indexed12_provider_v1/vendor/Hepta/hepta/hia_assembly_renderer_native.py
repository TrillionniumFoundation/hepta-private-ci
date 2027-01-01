"""Pinned HIA primitive v6/v7/v8/v9 Core to assembly text; no machine ABI."""
from __future__ import annotations
import os
from .hia_core_json_frontend_native import NativeCoreJsonFrontend
from .hia_json_preflight_native import _installed_json_image, _source_resource_path, MAX_NODES, MAX_DEPTH

SOURCE = _source_resource_path('examples/hia_bootstrap/assembly_renderer.hepta')
SCHEMA = 'hepta.hia.assembly-renderer-native.v1'
SELECTOR = 'HEPTA_HIA_ASSEMBLY_RENDERER_MANIFEST'

class NativeAssemblyRenderer(NativeCoreJsonFrontend):
    def render(self, wire: bytes, *, max_nodes: int = MAX_NODES, max_depth: int = MAX_DEPTH) -> bytes:
        """Marshal the existing arena ABI into a distinct presentation image."""
        try:
            return super().render(wire, max_nodes=max_nodes, max_depth=max_depth, output_profile='flat')
        except ValueError as error:
            raise ValueError('outside primitive v6/v7/v8/v9 assembly presentation') from error

def installed_renderer(manifest_path: str) -> NativeAssemblyRenderer:
    return _installed_json_image(manifest_path, SOURCE, SCHEMA, NativeAssemblyRenderer)

def selected_renderer() -> NativeAssemblyRenderer | None:
    selected = os.environ.get(SELECTOR)
    if selected is None:
        from .hia_native_helpers import native_helpers_identity
        native_helpers_identity()
        return None
    if not selected:
        raise ValueError('native assembly renderer selector must not be empty')
    from .hia_native_helpers import native_helpers_identity
    if 'native_helpers_sha256' not in native_helpers_identity():
        raise ValueError('native assembly renderer requires its pinned helper bundle')
    return installed_renderer(selected)
