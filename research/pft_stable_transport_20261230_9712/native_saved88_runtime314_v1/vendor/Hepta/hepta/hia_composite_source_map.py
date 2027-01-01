"""Join observed composite expansion to the existing exact object-byte map."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from .hia_composite_origin import (SCHEMA, OBJECT_SCHEMA, TARGET, _nodes,
                                    _require, _wire, verify_composite_with_origin)
from .hia_source_map import _machine_elf_text
from .hia_module_source_map import _checked_location


def _source_nodes(checked):
    from .hia_program import _decode
    document, _ = _decode(checked.structured_bytes)
    return document["schema"], {path: (kind, node) for path, kind, node in _nodes(document)}


def _origin_rows(checked, origin):
    core = checked.as_dict()
    expected = {path: (kind, node) for path, kind, node in _nodes(core)}
    input_schema, source_nodes = _source_nodes(checked)
    _require(type(origin) is dict and origin.get("schema") == SCHEMA
             and origin.get("input_schema") == input_schema and origin.get("core_schema") == core["schema"]
             and origin.get("core_sha256") == checked.sha256
             and origin.get("canonical_input_sha256") == checked.input_sha256
             and origin.get("complete_structural_inventory") is True
             and origin.get("whole_core_admission_checked") is True
             and origin.get("source_byte_spans") is False
             and origin.get("machine_locations") is False
             and origin.get("mapping_grants_admission") is False
             and type(origin.get("nodes")) is list,
             "composite object map requires its complete admitted origin inventory")
    rows = {}
    fields = {"primitive_path", "kind", "primitive_node_sha256", "source_paths",
              "related_source_paths", "synthetic", "reason"}
    for row in origin["nodes"]:
        _require(type(row) is dict and set(row) == fields,
                 "composite structural origin framing differs")
        path = row["primitive_path"]
        _require(type(path) is str and path in expected and path not in rows,
                 "composite structural origin is foreign or repeated")
        kind, node = expected[path]
        _require(row["kind"] == kind and row["primitive_node_sha256"] == sha256(_wire(node)).hexdigest()
                 and type(row["synthetic"]) is bool and type(row["reason"]) is str,
                 "composite structural origin differs from the actual primitive node")
        for field in ("source_paths", "related_source_paths"):
            values = row[field]
            _require(type(values) is list and all(type(p) is str and p in source_nodes for p in values)
                     and len(values) == len(set(values)),
                     "composite origin names an unknown source occurrence")
        if row["reason"] == "task_helper":
            _require(row["synthetic"] and not row["source_paths"] and row["related_source_paths"]
                     and all(source_nodes[p][0] == "operation" for p in row["related_source_paths"]),
                     "shared helper origin must remain synthetic with all request occurrences")
        else:
            _require(not row["related_source_paths"] and len(row["source_paths"]) == 1,
                     "ordinary elaboration origin must name its actual source occurrence")
            source_kind = source_nodes[row["source_paths"][0]][0]
            wanted = {"source_function": "function", "source_block": "block",
                      "operation_expansion": "operation", "terminator_expansion": "terminator"}
            _require(row["reason"] in wanted and source_kind == wanted[row["reason"]],
                     "composite origin kind differs from the captured expansion event")
            if row["reason"] == "terminator_expansion":
                term = source_nodes[row["source_paths"][0]][1]
                _require(kind in {"block", "operation", "terminator"}
                         and (kind == "terminator" or term["op"] == "match")
                         and row["synthetic"] == (term["op"] == "match"),
                         "terminator expansion has an unsupported synthetic relationship")
            else:
                _require(kind == source_kind and not row["synthetic"],
                         "ordinary source event has a contradictory primitive kind")
        rows[path] = row
    _require(rows.keys() == expected.keys(), "composite structural origin inventory is incomplete")
    counts = {kind + "s": sum(value[0] == kind for value in expected.values())
              for kind in ("function", "block", "operation", "terminator")}
    _require(origin.get("inventory") == counts
             and all(type(value) is int for value in origin["inventory"].values()),
             "composite structural origin counts differ")
    return rows, source_nodes


def _join(checked, origin, assembly, image, observed, implementation):
    origins, sources = _origin_rows(checked, origin)
    operations = {path: row for path, row in origins.items() if row["kind"] == "operation"}
    raw = assembly.encode("utf-8")
    _require(type(observed) is dict
             and observed.get("schema") == "hepta.hia.assembly-object-source-map.v1"
             and observed.get("core_sha256") == checked.sha256 == image.core_sha256
             and image.input_sha256 == checked.sha256
             and observed.get("source_sha256") == sha256(raw).hexdigest()
             and observed.get("object_sha256") == image.sha256 == sha256(image.object_bytes).hexdigest()
             and observed.get("object_bytes") == len(image.object_bytes)
             and observed.get("machine_text_sha256") == sha256(image.text_bytes).hexdigest()
             and observed.get("target") == image.target == TARGET
             and observed.get("machine_plan_sha256") == image.machine_plan_sha256
             and observed.get("operation_inventory_complete") is True
             and observed.get("mapping_grants_admission") is False
             and type(observed.get("nodes")) is list,
             "composite object map source/Core/object binding differs")
    section = _machine_elf_text(image.object_bytes, image.text_bytes)
    _require(observed.get("text_section") == section, "composite object map ELF section differs")
    nodes, seen, intervals = [], set(), []
    for row in observed["nodes"]:
        path = row.get("path") if type(row) is dict else None
        _require(type(path) is str and path in operations and path not in seen
                 and row.get("kind") == "instruction" and type(row.get("status")) is str
                 and row["status"] in {"mapped", "no_code"}
                 and type(row.get("locations")) is list
                 and len(row["locations"]) == (1 if row["status"] == "mapped" else 0)
                 and type(row.get("source")) is dict and row["source"].get("path") == path,
                 "composite object map observed operation inventory differs")
        seen.add(path)
        for location in row["locations"]:
            intervals.append(_checked_location(location, section, image))
        nodes.append({**deepcopy(operations[path]), "status": row["status"],
                      "generated_assembly_span": deepcopy(row["source"]),
                      "locations": deepcopy(row["locations"])})
    _require(seen == operations.keys() and type(observed.get("node_count")) is int
             and observed["node_count"] == len(nodes), "composite object operation inventory is incomplete")
    intervals.sort()
    _require(all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:])),
             "composite object operation byte ranges overlap")
    order = observed.get("emission_order")
    _require(type(order) is list and all(type(path) is str for path in order)
             and len(order) == len(nodes) and set(order) == seen,
             "composite object emission order differs")
    source_operations = origin.get("source_operations")
    _require(type(source_operations) is list, "composite source operation inventory is missing")
    inverse = {}
    for path, row in operations.items():
        if row["reason"] == "operation_expansion":
            inverse.setdefault(row["source_paths"][0], set()).add(path)
    source_seen = set()
    for row in source_operations:
        _require(type(row) is dict and set(row) == {"source_path", "primitive_paths", "status"},
                 "composite source operation framing differs")
        path, outputs = row["source_path"], row["primitive_paths"]
        _require(type(path) is str and path in sources and sources[path][0] == "operation"
                 and path not in source_seen and type(outputs) is list
                 and all(type(p) is str and p in operations and operations[p]["source_paths"] == [path]
                         for p in outputs) and len(outputs) == len(set(outputs))
                 and row["status"] == ("expanded" if outputs else "no_primitive_operations"),
                 "composite source operation expansion differs")
        _require(set(outputs) == inverse.get(path, set()),
                 "composite source operation lost an actual expansion")
        source_seen.add(path)
    _require(source_seen == {p for p, (kind, _) in sources.items() if kind == "operation"},
             "composite source operation inventory is incomplete")
    return {"schema": OBJECT_SCHEMA, "input_schema": origin["input_schema"],
            "input_sha256": origin["input_sha256"], "input_bytes": origin["input_bytes"],
            "canonical_input_sha256": checked.input_sha256, "core_sha256": checked.sha256,
            "machine_input_sha256": image.input_sha256,
            "structural_origin_sha256": sha256(_wire(origin)).hexdigest(),
            "elaboration_implementation_sha256": origin["elaboration_implementation_sha256"],
            "mapping_implementation_sha256": implementation,
            "object_sha256": image.sha256, "object_bytes": len(image.object_bytes),
            "machine_text_sha256": sha256(image.text_bytes).hexdigest(), "target": image.target,
            "profile": image.profile, "machine_plan_sha256": image.machine_plan_sha256,
            "backend_implementation_sha256": image.implementation_sha256,
            "generated_assembly": {"sha256": sha256(raw).hexdigest(), "bytes": len(raw),
                                   "object_map_sha256": sha256(_wire(observed)).hexdigest()},
            "text_section": deepcopy(section), "rel32_fixups": deepcopy(observed["rel32_fixups"]),
            "nodes": nodes, "node_count": len(nodes), "source_operations": deepcopy(source_operations),
            "emission_order": list(order), "structural_inventory": deepcopy(origin["inventory"]),
            "operation_inventory_complete": True, "source_byte_spans": False,
            "unmapped": deepcopy(observed["unmapped"]), "all_machine_bytes_mapped": False,
            "relocations_resolved": False, "mapping_grants_admission": False,
            "backend_refinement_proved": False,
            "unsupported": ["native composite function/outer owners without origin events",
                            "original JSON token spans", "shared-library offsets",
                            "virtual addresses", "loaded addresses"]}


def emit_composite_machine_with_map(program, *, target=TARGET, machine_plan=None):
    _require(type(target) is str and target == TARGET, "composite object map requires x86-64 ELF64 ET_REL")
    from .hia_agent_assembly import render_assembly
    from .hia_program_native import emit_assembly_machine_with_map
    implementation = sha256(Path(__file__).read_bytes()).hexdigest()
    checked, origin = verify_composite_with_origin(program)
    # Render the already admitted primitive projection. No source position is
    # recovered by interpreting its generated names or by running a second
    # composite elaborator under different selected owners.
    assembly = render_assembly(checked.canonical_bytes)
    image, observed = emit_assembly_machine_with_map(
        assembly, source_name="<composite-primitive-core>", target=target, machine_plan=machine_plan)
    result = _join(checked, origin, assembly, image, observed, implementation)
    _require(sha256(Path(__file__).read_bytes()).hexdigest() == implementation,
             "composite object map implementation changed during generation")
    return image, result


def locate_composite_object_instruction(program, object_bytes, source_path, *,
                                       target=TARGET, machine_plan=None):
    _require(type(object_bytes) is bytes and type(source_path) is str,
             "immutable object bytes and an original composite operation path are required")
    image, mapping = emit_composite_machine_with_map(program, target=target, machine_plan=machine_plan)
    _require(object_bytes == image.object_bytes, "object bytes differ from this composite source and plan")
    source = [row for row in mapping["source_operations"] if row["source_path"] == source_path]
    _require(len(source) == 1 and source[0]["primitive_paths"],
             "composite source operation has no emitted primitive instructions")
    by_path = {row["primitive_path"]: row for row in mapping["nodes"]}
    nodes = [by_path[path] for path in source[0]["primitive_paths"]]
    _require(any(row["status"] == "mapped" for row in nodes),
             "composite source operation has no observed instruction bytes")
    return {"schema": "hepta.hia.composite-object-source-location.v1",
            "input_sha256": mapping["input_sha256"], "core_sha256": image.core_sha256,
            "object_sha256": image.sha256, "machine_plan_sha256": image.machine_plan_sha256,
            "source_path": source_path, "nodes": deepcopy(nodes),
            "source_byte_spans": False, "mapping_grants_admission": False}
