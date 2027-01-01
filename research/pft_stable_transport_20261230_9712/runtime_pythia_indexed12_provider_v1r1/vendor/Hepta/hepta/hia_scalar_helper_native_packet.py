"""Explicit four-image helper pipeline whose HIA frontend emits the packet.

The selected new image owns import type/effect encoding and HIAMODC2 framing,
as well as the existing HIA Core assembly rendering. Whole Core admission,
module slicing, JSON transport and filesystem publication remain hosted.
This source-tree build does not activate MCP or execute the linked ELF.
"""
from __future__ import annotations

from .hia_scalar_modules import _build_scalar_workspace
from .hia_scalar_helper_module_frontend_native import PROFILE


def build_native_packet_scalar_helper_workspace(
        document, destination, *, entry,
        graph_manifest, graph_manifest_sha256,
        object_manifest, object_manifest_sha256,
        linker_manifest, linker_manifest_sha256,
        frontend_manifest, frontend_manifest_sha256):
    """Require the fixed module frontend; no Python renderer/packet fallback."""
    if frontend_manifest is None or frontend_manifest_sha256 is None:
        raise ValueError('the native module frontend manifest and SHA256 are both required')
    return _build_scalar_workspace(
        document, destination, entry=entry,
        graph_manifest=graph_manifest, graph_manifest_sha256=graph_manifest_sha256,
        object_manifest=object_manifest, object_manifest_sha256=object_manifest_sha256,
        linker_manifest=linker_manifest, linker_manifest_sha256=linker_manifest_sha256,
        helper_v2=True, frontend_manifest=frontend_manifest,
        frontend_manifest_sha256=frontend_manifest_sha256, native_packet=True)
