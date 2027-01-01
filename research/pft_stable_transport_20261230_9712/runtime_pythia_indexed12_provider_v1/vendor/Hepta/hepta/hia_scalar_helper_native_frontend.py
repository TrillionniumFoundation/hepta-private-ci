"""Explicit four-image helper rendering; existing v1/v2 defaults are unchanged.

The HIA Core JSON frontend owns per-module assembly spelling. JSON admission,
graph materialization, module slicing, framing and publication remain hosted.
The v2 helper object and existing linker still own their original byte ABI.
"""
from __future__ import annotations

from .hia_scalar_modules import _build_scalar_workspace
from .hia_scalar_module_object_native import NATIVE_RENDER_PROFILE as PROFILE


def build_native_rendered_scalar_helper_workspace(
        document, destination, *, entry,
        graph_manifest, graph_manifest_sha256,
        object_manifest, object_manifest_sha256,
        linker_manifest, linker_manifest_sha256,
        frontend_manifest, frontend_manifest_sha256):
    """Require the fixed fourth owner; there is no Python-renderer fallback."""
    if frontend_manifest is None or frontend_manifest_sha256 is None:
        raise ValueError('the native frontend manifest and SHA256 are both required')
    return _build_scalar_workspace(
        document, destination, entry=entry,
        graph_manifest=graph_manifest, graph_manifest_sha256=graph_manifest_sha256,
        object_manifest=object_manifest, object_manifest_sha256=object_manifest_sha256,
        linker_manifest=linker_manifest, linker_manifest_sha256=linker_manifest_sha256,
        helper_v2=True, frontend_manifest=frontend_manifest,
        frontend_manifest_sha256=frontend_manifest_sha256)
