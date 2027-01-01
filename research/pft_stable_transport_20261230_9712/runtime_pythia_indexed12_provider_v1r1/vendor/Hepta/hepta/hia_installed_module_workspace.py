"""Declared module interfaces through the selected installed Typed owners.

The module wrapper is an explicit input format. Its deterministic legacy
projection is retained separately and the native graph is called once for
each admission/build. Neither the adapter nor a receipt selects executable
paths, runs the output, or grants machine-code refinement authority.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from .hia_module_interface import (
    TARGET, MAX_BYTES, _adapt_typed, _wire,
    _link_module_workspace_with_projection,
)
from .hia_program_tools import bounded_json_wire
from .hia_scalar_modules import (
    _capture_installed_scalar_scope, _check_module_images,
    _check_installed_scalar_source, _frames, _scalar_workspace_entry,
    _emit_scalar_module_workspace, _publish_scalar_module_payload,
    _scalar_module_build_record, _write_scalar_module_build_record,
)

INPUT_FORMAT = "module-workspace-json.v1"
BUILD_SCHEMA = "hepta.hia.typed-scalar-module-installed-build.v2"


def module_workspace_projection(raw):
    """Recreate only the declared deterministic projection; invoke no owner."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("module workspace requires retained bounded raw bytes")
    legacy, interfaces, _raw = _adapt_typed(raw, TARGET)
    return bounded_json_wire(legacy, MAX_BYTES), interfaces


def check_module_workspace_receipt(receipt, raw, canonical, native_image_sha256):
    """Check retained source/target/owner bindings without reissuing the graph."""
    projection, interfaces = module_workspace_projection(raw)
    if type(receipt) is not dict:
        raise ValueError("module interface receipt is not an object")
    graph = receipt.get("graph")
    if (receipt.get("schema") != "hepta.hia.module-interface-link.v1"
            or receipt.get("status") != "VERIFIED_UNPUBLISHED"
            or receipt.get("target") != TARGET
            or receipt.get("workspace_schema") != "hepta.hia.module-workspace.v1"
            or receipt.get("workspace_input_sha256") != sha256(raw).hexdigest()
            or receipt.get("interfaces") != interfaces
            or receipt.get("interface_sha256") != sha256(_wire(interfaces)).hexdigest()
            or receipt.get("legacy_workspace_sha256") != sha256(projection).hexdigest()
            or receipt.get("linked_core_sha256") != sha256(canonical).hexdigest()
            or type(graph) is not dict
            or graph.get("schema") != "hepta.hia.core-workspace-link.v1"
            or graph.get("status") != "VERIFIED_UNPUBLISHED"
            or graph.get("workspace_sha256") != sha256(projection).hexdigest()
            or graph.get("linked_core_sha256") != sha256(canonical).hexdigest()
            or graph.get("native_image_sha256") != native_image_sha256):
        raise ValueError("module receipt differs from the original wrapper, projection, Core or graph owner")
    return projection, graph


def _prepare(raw, entry, *, expected_canonical_core=None):
    if type(raw) is not bytes or not 0 < len(raw) <= 8 << 20:
        raise ValueError("installed module workspace requires bounded original raw bytes")
    scope = _capture_installed_scalar_scope()
    selections = scope[0].selections
    _check_module_images(selections, scope)
    checked, receipt, projection = _link_module_workspace_with_projection(
        raw, native=selections[0].native, target=TARGET)
    if (expected_canonical_core is not None
            and checked.canonical_bytes != expected_canonical_core):
        raise ValueError("fresh module workspace Core differs from the retained canonical candidate")
    actual_projection, graph = check_module_workspace_receipt(
        receipt, raw, checked.canonical_bytes, dict(selections[0].identity)["image_sha256"])
    if projection != actual_projection:
        raise ValueError("module projection changed after its native graph observation")
    linked, frames = _frames(projection, checked, graph, helper_v2=False)
    entry_bytes = _scalar_workspace_entry(linked, graph, entry)
    _check_installed_scalar_source(scope)
    return scope, checked, receipt, projection, frames, entry_bytes


def admit_installed_module_workspace(raw: bytes, *, entry: str):
    """One graph/contract/Core observation; no object or linker invocation."""
    scope, checked, receipt, _projection, _frames_result, _entry_bytes = _prepare(raw, entry)
    return checked, receipt, scope[2]


def build_installed_module_workspace(raw: bytes, destination, *, entry: str,
                                      expected_canonical_core: bytes):
    """Build the exact admitted projection and retain both source documents."""
    if type(expected_canonical_core) is not bytes or not expected_canonical_core:
        raise ValueError("installed module build requires its original canonical Core bytes")
    output = Path(destination)
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or output.parent.resolve(strict=True) != output.parent):
        raise ValueError("a new absolute output under an existing non-symlink parent is required")
    scope, checked, receipt, projection, frames, entry_bytes = _prepare(
        raw, entry, expected_canonical_core=expected_canonical_core)
    selections = scope[0].selections
    objects, executable = _emit_scalar_module_workspace(
        frames, entry_bytes, selections, installed_scope=scope)
    _check_installed_scalar_source(scope)
    retained, executable_path = _publish_scalar_module_payload(
        output, projection, checked, receipt["graph"], frames, objects, executable)
    with (output / "module-workspace.json").open("xb") as stream:
        stream.write(raw)
    receipt_raw = _wire(receipt)
    with (output / "module-interface.json").open("xb") as stream:
        stream.write(receipt_raw)
    record = _scalar_module_build_record(
        projection, checked, receipt["graph"],
        tuple(dict(selected.identity) for selected in selections), None,
        retained, entry, executable, objects, frames,
        helper_v2=False, native_render=False)
    del record["source_manifest"]
    record.update(
        schema=BUILD_SCHEMA, producer_profile=scope[1].profile,
        installed_binding=scope[2], ordinary_mcp_producer_selected=True,
        input_format=INPUT_FORMAT, module_workspace_sha256=sha256(raw).hexdigest(),
        module_interface_receipt=receipt,
        module_interface_receipt_sha256=sha256(receipt_raw).hexdigest(),
    )
    _check_installed_scalar_source(scope)
    _write_scalar_module_build_record(output, record)
    _check_installed_scalar_source(scope)
    return executable_path
