"""Join actual native module origins to observed primitive object bytes."""
from __future__ import annotations
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from .hia_source_map import MachineSourceMapRejected, _machine_elf_text
from .hia_module_interface import MODULE_OBJECT_MAP_SCHEMA as SCHEMA, TARGET
_FUNCTION_SOURCE = re.compile(r"/modules/(?:0|[1-9][0-9]*)/core/functions/(?:0|[1-9][0-9]*)")


def _wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _require(condition, message):
    if not condition:
        raise MachineSourceMapRejected(message)


def _origin_index(checked, origin):
    """Check the captured structural roster without resolving any names."""
    data = checked.as_dict()
    expected, operations = {}, {}
    counts = dict(functions=0, blocks=0, operations=0, terminators=0)
    for fi, function in enumerate(data["functions"]):
        fp = f"/functions/{fi}"
        expected[fp] = ("function", fp)
        counts["functions"] += 1
        for bi, block in enumerate(function["blocks"]):
            bp = f"{fp}/blocks/{bi}"
            expected[bp] = ("block", fp)
            expected[bp + "/term"] = ("terminator", fp)
            counts["blocks"] += 1
            counts["terminators"] += 1
            for oi, operation in enumerate(block["ops"]):
                op = f"{bp}/ops/{oi}"
                expected[op] = ("operation", fp)
                operations[op] = operation
                counts["operations"] += 1
    claims = dict(complete_structural_inventory=True, whole_core_admission_checked=True,
                  source_byte_spans=False, machine_locations=False,
                  second_name_resolution=False)
    _require(type(origin) is dict
             and origin.get("schema") == "hepta.hia.core-workspace-origin.v1"
             and origin.get("linked_core_sha256") == checked.sha256
             and type(origin.get("source_schema")) is str
             and origin.get("claims") == claims
             and all(type(origin["claims"].get(k)) is bool for k in claims)
             and type(origin.get("nodes")) is list and type(origin.get("calls")) is list,
             "module object map requires the actual admitted structural origin")
    for field in ("workspace_input_sha256", "materialization_workspace_sha256",
                  "native_graph_input_sha256", "native_graph_result_sha256",
                  "native_image_sha256", "linked_core_sha256"):
        digest = origin.get(field)
        _require(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest) is not None,
                 "module object map origin identity is malformed")
    by_linked, source_paths = {}, set()
    for row in origin["nodes"]:
        _require(type(row) is dict and set(row) == {"kind", "source_path", "linked_path"},
                 "module object map structural node framing differs")
        path, source = row["linked_path"], row["source_path"]
        _require(type(path) is str and type(source) is str
                 and path in expected and path not in by_linked
                 and source not in source_paths and row["kind"] == expected[path][0],
                 "module object map structural node inventory differs")
        by_linked[path] = row
        source_paths.add(source)
    _require(by_linked.keys() == expected.keys(),
             "module object map structural inventory is incomplete")
    for path, row in by_linked.items():
        fp = expected[path][1]
        source_function = by_linked[fp]["source_path"]
        _require(_FUNCTION_SOURCE.fullmatch(source_function) is not None
                 and row["source_path"] == source_function + path[len(fp):],
                 "module object map source path is not its captured function occurrence")
    call_paths = [path for path, op in operations.items() if op["op"] == "call"]
    inventory = dict(counts, call_sites=len(call_paths), nodes=len(expected))
    _require(origin.get("inventory") == inventory
             and all(type(v) is int for v in origin["inventory"].values())
             and len(origin["calls"]) == len(call_paths),
             "module object map structural counts differ")
    for index, (call, path) in enumerate(zip(origin["calls"], call_paths, strict=True)):
        _require(type(call) is dict and set(call) == {
            "native_call_index", "native_target_function_index", "source_path",
            "linked_path", "provider_source_path", "provider_linked_path"},
            "module object map call framing differs")
        target = call["native_target_function_index"]
        _require(type(call["native_call_index"]) is int and call["native_call_index"] == index
                 and type(target) is int and 0 <= target < len(data["functions"]),
                 "module object map native call index differs")
        provider = f"/functions/{target}"
        _require(call["linked_path"] == path
                 and call["source_path"] == by_linked[path]["source_path"]
                 and call["provider_linked_path"] == provider
                 and call["provider_source_path"] == by_linked[provider]["source_path"]
                 and operations[path]["attrs"]["function"] == data["functions"][target]["name"],
                 "module object map captured native provider differs")
    return by_linked, operations


def _checked_location(location, section, image):
    fields = {"domain", "section_index", "section_name", "section_offset_start",
              "section_offset_end", "object_file_offset_start", "object_file_offset_end",
              "bytes_sha256"}
    _require(type(location) is dict and set(location) == fields,
             "module object map observed location framing differs")
    for name in ("section_index", "section_offset_start", "section_offset_end",
                 "object_file_offset_start", "object_file_offset_end"):
        _require(type(location[name]) is int, "module object map requires integer byte offsets")
    a, b = location["section_offset_start"], location["section_offset_end"]
    _require(location["domain"] == "elf64-et-rel-text-section-and-object-file"
             and location["section_index"] == section["index"]
             and location["section_name"] == ".text"
             and 0 <= a < b <= len(image.text_bytes)
             and location["object_file_offset_start"] == section["file_offset"] + a
             and location["object_file_offset_end"] == section["file_offset"] + b
             and location["bytes_sha256"] == sha256(image.text_bytes[a:b]).hexdigest(),
             "module object map observed location differs from actual object bytes")
    return a, b


def _join_object_map(checked, origin, assembly, image, observed, implementation):
    origins, operations = _origin_index(checked, origin)
    raw = assembly.encode("utf-8")
    _require(type(observed) is dict
             and observed.get("schema") == "hepta.hia.assembly-object-source-map.v1"
             and observed.get("core_sha256") == checked.sha256 == image.core_sha256
             and observed.get("source_sha256") == sha256(raw).hexdigest()
             and observed.get("object_sha256") == image.sha256 == sha256(image.object_bytes).hexdigest()
             and observed.get("object_bytes") == len(image.object_bytes)
             and observed.get("machine_text_sha256") == sha256(image.text_bytes).hexdigest()
             and observed.get("target") == image.target == TARGET
             and observed.get("machine_plan_sha256") == image.machine_plan_sha256
             and observed.get("mapping_grants_admission") is False
             and observed.get("operation_inventory_complete") is True
             and type(observed.get("nodes")) is list,
             "module object map source/Core/actual object binding differs")
    section = _machine_elf_text(image.object_bytes, image.text_bytes)
    _require(observed.get("text_section") == section,
             "module object map actual ELF section differs")
    nodes, seen, intervals = [], set(), []
    for row in observed["nodes"]:
        path = row.get("path") if type(row) is dict else None
        _require(type(path) is str and path in operations and path not in seen
                 and row.get("kind") == "instruction"
                 and type(row.get("status")) is str and row["status"] in {"mapped", "no_code"}
                 and type(row.get("locations")) is list
                 and len(row["locations"]) == (1 if row["status"] == "mapped" else 0)
                 and type(row.get("source")) is dict and row["source"].get("path") == path,
                 "module object map observed operation inventory differs")
        seen.add(path)
        for location in row["locations"]:
            intervals.append(_checked_location(location, section, image))
        nodes.append(dict(source_path=origins[path]["source_path"], linked_path=path,
                          kind="operation", generated_assembly_span=deepcopy(row["source"]),
                          status=row["status"], locations=deepcopy(row["locations"])))
    _require(seen == operations.keys()
             and observed.get("node_count") == len(nodes)
             and type(observed.get("node_count")) is int,
             "module object map observed operation inventory is incomplete")
    intervals.sort()
    _require(all(left[1] <= right[0] for left, right in zip(intervals, intervals[1:])),
             "module object map observed instruction ranges overlap")
    emission_order = observed.get("emission_order")
    _require(type(emission_order) is list and all(type(p) is str for p in emission_order)
             and len(emission_order) == len(nodes) and set(emission_order) == seen,
             "module object map actual emission order differs")
    return dict(
        schema=SCHEMA, source_schema=origin["source_schema"],
        workspace_input_sha256=origin["workspace_input_sha256"],
        materialization_workspace_sha256=origin["materialization_workspace_sha256"],
        structural_origin_sha256=sha256(_wire(origin)).hexdigest(),
        native_graph_input_sha256=origin["native_graph_input_sha256"],
        native_graph_result_sha256=origin["native_graph_result_sha256"],
        native_image_sha256=origin["native_image_sha256"],
        linked_core_sha256=checked.sha256, object_sha256=image.sha256,
        object_bytes=len(image.object_bytes), machine_text_sha256=sha256(image.text_bytes).hexdigest(),
        target=image.target, profile=image.profile, machine_plan_sha256=image.machine_plan_sha256,
        backend_implementation_sha256=image.implementation_sha256,
        mapping_implementation_sha256=implementation,
        generated_assembly=dict(source_name=observed["source_name"],
                                sha256=sha256(raw).hexdigest(), bytes=len(raw),
                                object_map_sha256=sha256(_wire(observed)).hexdigest(),
                                origin="actual canonical rendering of the admitted linked Core"),
        text_section=deepcopy(section), rel32_fixups=deepcopy(observed["rel32_fixups"]),
        calls=deepcopy(origin["calls"]), nodes=nodes, node_count=len(nodes),
        emission_order=[origins[p]["source_path"] for p in emission_order],
        structural_inventory=deepcopy(origin["inventory"]),
        operation_inventory_complete=True, source_byte_spans=False,
        offsets="zero-based ELF64 ET_REL section and object file; exclusive end",
        unmapped=deepcopy(observed["unmapped"]),
        unsupported=["composite source origins", "original JSON token spans",
                     "shared-library offsets", "virtual addresses", "loaded addresses"],
        all_machine_bytes_mapped=False, relocations_resolved=False,
        mapping_grants_admission=False, backend_refinement_proved=False)


def emit_module_workspace_machine_with_map(source, *, native, target, machine_plan=None):
    """Link once and join actual emitted bytes to structural module paths.

    Assembly spans name newly generated canonical text, never original JSON.
    """
    _require(type(target) is str and target == TARGET,
             "module object map supports only x86-64 ELF64 ET_REL")
    from .hia_core_api import link_module_workspace
    from .hia_agent_assembly import render_assembly
    from .hia_program_native import emit_assembly_machine_with_map
    implementation = sha256(Path(__file__).read_bytes()).hexdigest()
    checked, receipt = link_module_workspace(
        source, native=native, target=target, include_provenance=True)
    assembly = render_assembly(checked)
    image, observed = emit_assembly_machine_with_map(
        assembly, source_name="<linked-module-core>", target=target, machine_plan=machine_plan)
    result = _join_object_map(checked, receipt["structural_origin"], assembly,
                              image, observed, implementation)
    _require(sha256(Path(__file__).read_bytes()).hexdigest() == implementation,
             "module object map implementation changed during generation")
    return image, result


def locate_module_object_instruction(source, object_bytes, source_path, *,
                                     native, target, machine_plan=None):
    """Repeat actual link/emission before returning one structural location."""
    _require(type(object_bytes) is bytes and type(source_path) is str,
             "immutable object bytes and a structural module path are required")
    image, mapping = emit_module_workspace_machine_with_map(
        source, native=native, target=target, machine_plan=machine_plan)
    _require(object_bytes == image.object_bytes,
             "object bytes differ from this workspace and machine plan")
    rows = [row for row in mapping["nodes"] if row["source_path"] == source_path]
    _require(len(rows) == 1 and rows[0]["status"] == "mapped",
             "module source path has no observed instruction bytes in this profile")
    return dict(schema="hepta.hia.module-object-source-location.v1",
                workspace_input_sha256=mapping["workspace_input_sha256"],
                linked_core_sha256=image.core_sha256, object_sha256=image.sha256,
                machine_plan_sha256=image.machine_plan_sha256,
                node=deepcopy(rows[0]), source_byte_spans=False,
                mapping_grants_admission=False)
