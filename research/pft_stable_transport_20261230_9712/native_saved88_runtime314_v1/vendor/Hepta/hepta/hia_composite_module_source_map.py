"""Join actual closed composite expansions to one native module/object observation.

The typed workspace and its primitive Core stay unchanged. Original composite
inputs are a separate, explicit selection indexed by their module occurrences.
No source point is reconstructed from a generated function or value name.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from . import hia_module_source_map as module_map
from .hia_composite_origin import _require, _wire, verify_composite_with_origin
from .hia_composite_source_map import _origin_rows
from .hia_module_interface import MAX_BYTES, TARGET, _adapt_typed
from .hia_program import _decode

SCHEMA = "hepta.hia.composite-module-object-source-map.v1"
LOCATION_SCHEMA = "hepta.hia.composite-module-object-source-location.v1"


def _implementation():
    paths = (Path(__file__), Path(module_map.__file__),
             Path(__file__).with_name("hia_composite_source_map.py"))
    return {path.name: sha256(path.read_bytes()).hexdigest() for path in paths}


def _freeze_selection(workspace, composite_sources, target):
    _require(type(target) is str and target == TARGET,
             "composite module object map requires x86-64 ELF64 ET_REL")
    legacy, interfaces, raw = _adapt_typed(workspace, target)
    _require(type(composite_sources) is dict and 0 < len(composite_sources) <= len(legacy["modules"]),
             "explicit composite inputs indexed by module occurrence are required")
    selected, total = {}, 0
    for index, program in composite_sources.items():
        _require(type(index) is int and 0 <= index < len(legacy["modules"]),
                 "composite module index is outside this workspace")
        _require(not interfaces[index]["imports"],
                 "composite origins require a closed provider module")
        _require(type(program) in (dict, str, bytes),
                 "an original composite JSON input is required")
        _, canonical = _decode(program)
        original = program if type(program) is bytes else (
            program.encode("utf-8") if type(program) is str else canonical)
        total += len(original)
        _require(total <= MAX_BYTES, "selected composite inputs exceed the workspace byte limit")
        selected[index] = original
    return legacy, interfaces, raw, selected


def _source_operations(origin, origins, sources):
    rows = origin.get("source_operations")
    _require(type(rows) is list, "composite source operation inventory is missing")
    operations = {path: row for path, row in origins.items() if row["kind"] == "operation"}
    inverse = {}
    for path, row in operations.items():
        if row["reason"] == "operation_expansion":
            inverse.setdefault(row["source_paths"][0], set()).add(path)
    seen = set()
    for row in rows:
        _require(type(row) is dict and set(row) == {"source_path", "primitive_paths", "status"},
                 "composite source operation framing differs")
        path, outputs = row["source_path"], row["primitive_paths"]
        _require(type(path) is str and path in sources and sources[path][0] == "operation"
                 and path not in seen and type(outputs) is list
                 and all(type(p) is str and p in operations
                         and operations[p]["source_paths"] == [path] for p in outputs)
                 and len(outputs) == len(set(outputs))
                 and row["status"] == ("expanded" if outputs else "no_primitive_operations"),
                 "composite source operation expansion differs")
        _require(set(outputs) == inverse.get(path, set()),
                 "composite source operation lost an actual expansion")
        seen.add(path)
    _require(seen == {path for path, (kind, _) in sources.items() if kind == "operation"},
             "composite source operation inventory is incomplete")
    return rows


def _observe_composites(legacy, interfaces, selected):
    records = {}
    for index in sorted(selected):
        checked, origin = verify_composite_with_origin(selected[index])
        origins, sources = _origin_rows(checked, origin)
        expansions = _source_operations(origin, origins, sources)
        primitive = checked.as_dict()
        _require(set(primitive) in ({"schema", "module", "functions"},
                                   {"schema", "module", "functions", "exports"}),
                 "composite primitive projection has unsupported fields")
        projection = {name: primitive[name] for name in ("schema", "module", "functions")}
        expected = legacy["modules"][index]["core"]
        _require(_wire(projection) == _wire(expected),
                 "composite primitive projection differs from the selected workspace module")
        _require(origin["input_sha256"] == sha256(selected[index]).hexdigest()
                 and origin["input_bytes"] == len(selected[index]),
                 "composite origin differs from the frozen original input")
        records[index] = {
            "checked": checked, "origin": origin, "origins": origins,
            "expansions": expansions,
            "metadata": {
                "module_index": index, "namespace": projection["module"],
                "input_schema": origin["input_schema"],
                "input_sha256": origin["input_sha256"], "input_bytes": origin["input_bytes"],
                "canonical_input_sha256": checked.input_sha256,
                "primitive_core_sha256": checked.sha256,
                "workspace_core_sha256": sha256(_wire(expected)).hexdigest(),
                "foreign_abi_exports": deepcopy(primitive.get("exports", [])),
                "module_visibility_exports": [row["symbol"] for row in interfaces[index]["exports"]],
                "foreign_abi_exports_are_separate_from_module_visibility": True,
                "structural_origin_sha256": sha256(_wire(origin)).hexdigest(),
                "elaboration_implementation_sha256": origin["elaboration_implementation_sha256"],
                "structural_inventory": deepcopy(origin["inventory"]),
            },
        }
    return records


def _normalization(checked, assembly, observed):
    # Recheck the same generated canonical text with the existing parser maps.
    # This neither resolves another workspace nor emits another object.
    from .hia_agent_assembly import canonicalize_assembly
    normalized = canonicalize_assembly(
        assembly, source_name="<linked-module-core>", include_provenance=True)
    actual = normalized["normalization_provenance"]
    digest = sha256(_wire(actual)).hexdigest()
    _require(normalized["core_sha256"] == checked.sha256
             and actual["core_sha256"] == checked.sha256 and actual["complete"] is True
             and actual["mapping_grants_admission"] is False
             and observed.get("normalization_provenance_sha256") == digest,
             "module object normalization differs from this admitted linked Core")
    for field in ("source_sha256", "canonical_source_sha256",
                  "source_map_sha256", "canonical_source_map_sha256"):
        _require(observed.get(field) == actual[field],
                 "module object normalization identity differs")
    pairs = {row["path"]: row for row in actual["nodes"] if row["kind"] == "instruction"}
    _require(len(pairs) == len(observed["nodes"]),
             "module object normalization operation inventory differs")
    for row in observed["nodes"]:
        pair = pairs.get(row["path"])
        _require(pair is not None and row["source"] == pair["source"]
                 and row["canonical"] == pair["canonical"],
                 "module object original/canonical generated spans differ")
    return {**{key: deepcopy(value) for key, value in actual.items() if key != "nodes"},
            "normalization_provenance_sha256": digest}, pairs


def _join_composites(records, structural, primitive_map, observed, normalization_pairs):
    by_source = {row["source_path"]: row for row in structural["nodes"]}
    machine = {row["source_path"]: row for row in primitive_map["nodes"]}
    assembly = {row["path"]: row for row in observed["nodes"]}
    structural_nodes, nodes, source_operations = [], [], []
    for index, record in records.items():
        prefix = f"/modules/{index}/core"
        origins = record["origins"]
        _require({path[len(prefix):] for path in by_source if path.startswith(prefix + "/")}
                 == origins.keys(), "composite/module structural inventories differ")
        for path, origin in origins.items():
            workspace_path = prefix + path
            actual = by_source[workspace_path]
            _require(actual["kind"] == origin["kind"],
                     "composite/module structural kinds differ")
            joined = {**deepcopy(origin), "module_index": index,
                      "workspace_path": workspace_path, "linked_path": actual["linked_path"]}
            structural_nodes.append(joined)
            if origin["kind"] != "operation":
                continue
            row = machine.get(workspace_path)
            _require(row is not None and row["linked_path"] == actual["linked_path"],
                     "composite operation lacks its captured module/object occurrence")
            pair = normalization_pairs[row["linked_path"]]
            _require(row["generated_assembly_span"] == pair["source"]
                     and assembly[row["linked_path"]]["canonical"] == pair["canonical"],
                     "composite module operation has another normalization occurrence")
            nodes.append({**deepcopy(joined), "status": row["status"],
                          "generated_assembly_span": deepcopy(pair["source"]),
                          "canonical_generated_assembly_span": deepcopy(pair["canonical"]),
                          "locations": deepcopy(row["locations"])})
        for expansion in record["expansions"]:
            paths = [prefix + path for path in expansion["primitive_paths"]]
            source_operations.append({**deepcopy(expansion), "module_index": index,
                "workspace_paths": paths, "linked_paths": [by_source[path]["linked_path"] for path in paths]})
    _require(len(nodes) == sum(record["origin"]["inventory"]["operations"] for record in records.values()),
             "selected composite object operation inventory is incomplete")
    return structural_nodes, nodes, source_operations


def emit_composite_module_workspace_machine_with_map(
        workspace, *, composite_sources, native, target, machine_plan=None):
    """Map explicit closed composite inputs through one actual typed-module link.

    composite_sources maps integer module indexes to original JSON inputs. Each
    actual admitted expansion must equal that module's existing three-field Core
    projection. Foreign ABI exports stay separate from module-visible exports.
    The unchanged graph, whole-Core and emitter gates retain all authority.
    """
    legacy, interfaces, raw, selected = _freeze_selection(workspace, composite_sources, target)
    implementation = _implementation()
    records = _observe_composites(legacy, interfaces, selected)
    from .hia_core_api import link_module_workspace
    from .hia_agent_assembly import render_assembly
    from .hia_program_native import emit_assembly_machine_with_map
    checked, receipt = link_module_workspace(
        raw, native=native, target=target, include_provenance=True)
    assembly = render_assembly(checked)
    image, observed = emit_assembly_machine_with_map(
        assembly, source_name="<linked-module-core>", target=target, machine_plan=machine_plan)
    primitive_map = module_map._join_object_map(
        checked, receipt["structural_origin"], assembly, image, observed,
        implementation["hia_module_source_map.py"])
    _require(primitive_map["workspace_input_sha256"] == sha256(raw).hexdigest()
             and observed.get("input_sha256") == image.input_sha256 == checked.sha256,
             "composite module map workspace/machine input identity differs")
    normalization, pairs = _normalization(checked, assembly, observed)
    structural_nodes, nodes, expansions = _join_composites(
        records, receipt["structural_origin"], primitive_map, observed, pairs)
    selected_paths = {row["workspace_path"] for row in nodes}
    result = {
        "schema": SCHEMA, "source_schema": receipt["workspace_schema"],
        "workspace_input_sha256": sha256(raw).hexdigest(),
        "linked_core_sha256": checked.sha256, "machine_input_sha256": image.input_sha256,
        "object_sha256": image.sha256, "object_bytes": len(image.object_bytes),
        "machine_text_sha256": sha256(image.text_bytes).hexdigest(),
        "target": image.target, "profile": image.profile,
        "machine_plan_sha256": image.machine_plan_sha256,
        "backend_implementation_sha256": image.implementation_sha256,
        "mapping_implementation_sha256": sha256(_wire(implementation)).hexdigest(),
        "module_object_map_sha256": sha256(_wire(primitive_map)).hexdigest(),
        "module_object_map": primitive_map, "normalization": normalization,
        "composite_modules": [deepcopy(record["metadata"]) for record in records.values()],
        "structural_nodes": structural_nodes, "nodes": nodes, "node_count": len(nodes),
        "source_operations": expansions,
        "emission_order": [path for path in primitive_map["emission_order"] if path in selected_paths],
        "selected_composite_inventory_complete": True,
        "unselected_module_origins": "primitive structural paths in module_object_map",
        "source_byte_spans": False, "all_machine_bytes_mapped": False,
        "relocations_resolved": False, "mapping_grants_admission": False,
        "mapping_grants_execution": False, "backend_refinement_proved": False,
        "unsupported": ["open composite provider imports", "nominal cross-module types",
                        "native composite function/outer owners without origin events",
                        "original JSON token spans", "shared-library offsets",
                        "virtual addresses", "loaded addresses"],
    }
    _require(len(_wire(result)) <= MAX_BYTES, "composite module object map exceeds its finite byte budget")
    _require(_implementation() == implementation,
             "composite module map implementation changed during generation")
    return image, result


def locate_composite_module_object_instruction(
        workspace, object_bytes, module_index, source_path, *,
        composite_sources, native, target, machine_plan=None):
    """Rebuild the binding before returning direct ranges and distinct shared helpers."""
    _require(type(object_bytes) is bytes and type(module_index) is int
             and type(source_path) is str and type(composite_sources) is dict
             and module_index in composite_sources,
             "immutable object bytes and a selected original composite operation are required")
    image, mapping = emit_composite_module_workspace_machine_with_map(
        workspace, composite_sources=composite_sources, native=native,
        target=target, machine_plan=machine_plan)
    _require(object_bytes == image.object_bytes,
             "object bytes differ from this workspace, composite input and machine plan")
    sources = [row for row in mapping["source_operations"]
               if row["module_index"] == module_index and row["source_path"] == source_path]
    _require(len(sources) == 1 and sources[0]["workspace_paths"],
             "composite source operation has no emitted primitive instructions")
    by_workspace = {row["workspace_path"]: row for row in mapping["nodes"]}
    nodes = [by_workspace[path] for path in sources[0]["workspace_paths"]]
    _require(any(row["status"] == "mapped" for row in nodes),
             "composite source operation has no observed instruction bytes")
    related = [row for row in mapping["nodes"] if row["module_index"] == module_index
               and row["reason"] == "task_helper" and source_path in row["related_source_paths"]]
    return {
        "schema": LOCATION_SCHEMA, "workspace_input_sha256": mapping["workspace_input_sha256"],
        "composite_input_sha256": next(row["input_sha256"] for row in mapping["composite_modules"]
                                      if row["module_index"] == module_index),
        "linked_core_sha256": image.core_sha256, "object_sha256": image.sha256,
        "machine_plan_sha256": image.machine_plan_sha256, "module_index": module_index,
        "source_path": source_path, "nodes": deepcopy(nodes), "related_nodes": deepcopy(related),
        "related_nodes_are_shared_synthetic_origins": True,
        "source_byte_spans": False, "mapping_grants_admission": False,
        "mapping_grants_execution": False,
    }
