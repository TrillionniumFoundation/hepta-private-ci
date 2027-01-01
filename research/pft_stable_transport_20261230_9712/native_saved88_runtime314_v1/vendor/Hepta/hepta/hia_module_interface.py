"""Explicit typed module contracts over the existing HIA native graph.

The v1 wrapper deterministically adapts to the unchanged core-workspace.v1
wire. Name resolution, visibility and dependency order remain native graph
policy; types, effects and loan ownership remain whole-Core admission. This
module compares declared contracts with that same run's resolved functions.
It does not introduce an evaluator, package resolver or machine proof.
"""
from __future__ import annotations

from hashlib import sha256
import math
import struct
import time

from .hia_core_module_graph_native import (
    MAX_BYTES, WORKSPACE_SCHEMA as LEGACY_WORKSPACE_SCHEMA,
    NativeCoreModuleGraph, _bind_workspace_input, link_workspace as _link_legacy_workspace,
)
from .hia_program import EFFECTS, TYPES, HIAProgramRejected, _ident, verify_program
from .hia_program_tools import bounded_json_wire, decode_json
from .hia_schema import PRIMITIVE_SCHEMAS

INTERFACE_SCHEMA = "hepta.hia.module-interface.v1"
WORKSPACE_SCHEMA = "hepta.hia.module-workspace.v1"
MODULE_OBJECT_MAP_SCHEMA = "hepta.hia.module-object-source-map.v1"
TARGET = "x86_64-unknown-linux-gnu"
TARGETS = frozenset({TARGET})
_SIGNATURE = {"params", "results", "effects", "return_loans"}


class ModuleInterfaceRejected(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(code + ": " + message)


def _require(condition, message, code="E_HIA_MODULE_INTERFACE"):
    if not condition:
        raise ModuleInterfaceRejected(code, message)


def _wire(value):
    return bounded_json_wire(value, MAX_BYTES, ensure_ascii=False)


def _freeze(value):
    if type(value) in (str, bytes):
        _require(0 < len(value) <= MAX_BYTES, "input exceeds the existing workspace byte limit")
    if type(value) is str:
        raw = value.encode("utf-8")
    elif type(value) is bytes:
        raw = value
    else:
        raw = _wire(value)
    _require(0 < len(raw) <= MAX_BYTES, "input exceeds the existing workspace byte limit")
    return decode_json(raw), raw


def _keys(value, keys, where):
    _require(type(value) is dict and set(value) == set(keys),
             where + " requires exactly " + ", ".join(sorted(keys)))


def _target(target):
    _require(type(target) is str and target in TARGETS,
             "explicit supported target required: " + TARGET, "E_HIA_MODULE_TARGET")
    return target


def _targets(targets):
    _require(type(targets) is list and 0 < len(targets) <= len(TARGETS)
             and all(type(t) is str and t in TARGETS for t in targets)
             and len(targets) == len(set(targets)),
             "interface targets must explicitly name supported targets", "E_HIA_MODULE_TARGET")
    return sorted(targets)


def module_interface_profile():
    """Describe this explicit API; discovery never admits an interface or image."""
    return {
        "profile": "hia.module-interface.native-graph.v1",
        "interface_schema": INTERFACE_SCHEMA, "workspace_schema": WORKSPACE_SCHEMA,
        "legacy_workspace_schema": LEGACY_WORKSPACE_SCHEMA,
        "core_schemas": sorted(PRIMITIVE_SCHEMAS), "targets": sorted(TARGETS),
        "namespace": "existing ASCII Core module identifiers; native graph resolves names",
        "signature_fields": sorted(_SIGNATURE), "return_loans": "zero-based parameter index or null per result",
        "interface_effects": sorted(EFFECTS), "primitive_types": sorted(TYPES),
        "compatibility": "exact types, effect set and returned-loan positions",
        "adapter": "explicit deterministic wrapper-to-core-workspace.v1; old wire unchanged",
        "link_api": "hepta.hia_core_api.link_module_workspace",
        "build_api": "hepta.hia_core_api.build_module_workspace",
        "structural_origin": {
            "api": "hepta.hia_core_api.link_module_workspace",
            "legacy_api": "hepta.hia_core_module_graph_native.link_workspace",
            "selection": "include_provenance=True", "default_enabled": False,
            "schema": "hepta.hia.core-workspace-origin.v1",
            "structural_only": True, "source_byte_spans": False, "machine_locations": False,
            "native_graph_input_and_result_bound": True,
        },
        "object_source_map": {
            "api": "hepta.hia_module_source_map.emit_module_workspace_machine_with_map",
            "query_api": "hepta.hia_module_source_map.locate_module_object_instruction",
            "schema": MODULE_OBJECT_MAP_SCHEMA, "targets": [TARGET],
            "selection": "explicit API call", "default_enabled": False,
            "source_locations": "module structural paths", "source_byte_spans": False,
            "generated_assembly_spans": True, "machine_locations": True,
            "location_domain": "ELF64 ET_REL section and object file offsets",
            "loaded_addresses": False, "mapping_grants_admission": False,
        },
        "build_backend": "native", "kinds": ["object", "shared"],
        "native_graph_required": True, "whole_linked_core_admission_required": True,
        "hosted_contract_comparison": True, "nominal_type_linking": False,
        "package_filesystem_resolution": False, "MCP_available": True,
        "MCP_import": {
            "format": "module-workspace-json.v1",
            "producer_profile": "hepta.hia.agent.typed-scalar-workspace-elf.v1",
            "operator_selection_required": True, "compile_only": True,
            "target": TARGET, "max_modules": 64,
            "native_entries_per_build": "one graph, one object per module, one linker",
            "outer_wrapper_and_legacy_projection_retained": True,
            "whole_native_delivery_qualified": False,
        },
        "existing_typed_producer_format_changed": False,
        "interface_record_grants_execution_authority": False,
        "backend_refinement_proved": False, "whole_language_self_hosted": False,
    }


def _signature(function):
    """Erase formal spelling only after actual Core admission established it."""
    positions = {p["name"]: index for index, p in enumerate(function["params"])}
    return {"params": [p["type"] for p in function["params"]],
            "results": list(function["returns"]), "effects": sorted(function["effects"]),
            "return_loans": [None if origin is None else positions[origin]
                             for origin in function.get("return_loans", [None] * len(function["returns"]))]}


def _checked_signature(row, schema):
    for field in _SIGNATURE:
        _require(type(row[field]) is list, "signature " + field + " must be a list")
    _require(all(type(t) is str and t in TYPES for t in row["params"] + row["results"]),
             "signature type is outside primitive Core")
    effects = row["effects"]
    _require(all(type(e) is str and e in EFFECTS for e in effects)
             and len(effects) == len(set(effects)), "unknown or repeated signature effect")
    _require(len(row["return_loans"]) == len(row["results"]),
             "return_loans must contain one entry per result")
    for typ, origin in zip(row["results"], row["return_loans"]):
        if typ in {"readbuf", "mutbuf"}:
            _require(schema in {"hepta.hia.program.v8", "hepta.hia.program.v9"}
                     and type(origin) is int and 0 <= origin < len(row["params"])
                     and row["params"][origin] in {"readbuf", "mutbuf"}
                     and (typ != "mutbuf" or row["params"][origin] == "mutbuf"),
                     "borrowed result requires a compatible zero-based loan parameter position")
        else:
            _require(origin is None, "nonloan result requires a null return_loans entry")
    return {"params": list(row["params"]), "results": list(row["results"]),
            "effects": sorted(effects), "return_loans": list(row["return_loans"])}


def _interface(value):
    _keys(value, {"schema", "namespace", "core_schema", "targets", "imports", "exports"}, "module interface")
    _require(value["schema"] == INTERFACE_SCHEMA, "explicit module-interface.v1 required")
    _ident(value["namespace"], "module namespace")
    schema = value["core_schema"]
    _require(type(schema) is str and schema in PRIMITIVE_SCHEMAS, "primitive Core schema required")
    targets = _targets(value["targets"])
    _require(type(value["imports"]) is list and type(value["exports"]) is list,
             "module imports and exports must be lists")
    imports, exports = [], []
    for row in value["imports"]:
        _keys(row, _SIGNATURE | {"alias", "namespace", "symbol"}, "import contract")
        for field in ("alias", "namespace", "symbol"):
            _ident(row[field], "import " + field)
        imports.append({key: row[key] for key in ("alias", "namespace", "symbol")}
                       | _checked_signature(row, schema))
    for row in value["exports"]:
        _keys(row, _SIGNATURE | {"symbol"}, "export contract")
        _ident(row["symbol"], "export symbol")
        exports.append({"symbol": row["symbol"], **_checked_signature(row, schema)})
    return {"schema": INTERFACE_SCHEMA, "namespace": value["namespace"], "core_schema": schema,
            "targets": targets, "imports": imports, "exports": exports}


def describe_module_interface(program, *, exports, targets):
    """Describe selected module-visible functions of a closed admitted Core.

    Module visibility is separate from foreign ABI exports. Open imported
    modules must use adapt_workspace_interfaces so the native graph resolves
    their actual definitions before any signatures are described.
    """
    selected_targets = _targets(targets)
    checked = verify_program(program)
    _require(checked.structured_bytes is None, "module interfaces require explicit primitive Core")
    document = checked.as_dict()
    _require(type(exports) is list and all(type(name) is str for name in exports)
             and len(exports) == len(set(exports)), "explicit distinct export names required")
    functions = {fn["name"]: fn for fn in document["functions"]}
    _require(all(name in functions for name in exports), "export is absent from admitted Core")
    return {"schema": INTERFACE_SCHEMA, "namespace": document["module"],
            "core_schema": document["schema"], "targets": selected_targets, "imports": [],
            "exports": [{"symbol": name, **_signature(functions[name])} for name in exports]}


def validate_module_interface(program, interface):
    """Check a closed module declaration against real admitted Core bodies."""
    frozen, raw = _freeze(interface)
    contract = _interface(frozen)
    _require(not contract["imports"], "open imports require native workspace linking")
    checked = verify_program(program)
    actual = describe_module_interface(checked, exports=[row["symbol"] for row in contract["exports"]],
                                       targets=contract["targets"])
    _require(contract == actual, "declared closed-module interface differs from admitted Core",
             "E_HIA_MODULE_CONTRACT")
    return {"schema": "hepta.hia.module-interface-validation.v1", "status": "VERIFIED_INTERFACE",
            "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
            "interface_sha256": sha256(_wire(contract)).hexdigest(),
            "interface_input_sha256": sha256(raw).hexdigest(), "interface": contract,
            "whole_core_admission_checked": True, "backend_refinement_proved": False,
            "execution_authority_granted": False}


class _GraphObservation:
    """Retain the same native invocation used by the existing materializer."""
    def __init__(self, native):
        _require(isinstance(native, NativeCoreModuleGraph),
                 "an explicit existing NativeCoreModuleGraph is required")
        self.native = native
        self.image_sha256 = native.image_sha256
        self.packet = self.result = None

    def run(self, packet):
        _require(self.packet is None, "native graph must run exactly once for this link")
        self.packet = packet
        self.result = self.native.run(packet)
        _require(self.native.image_sha256 == self.image_sha256, "native graph selection changed")
        return self.result


def _resolve(workspace, native, *, include_provenance=False):
    document, raw = _freeze(workspace)
    observation = _GraphObservation(native)
    options = {"include_provenance": True} if include_provenance else {}
    try:
        checked, receipt = _link_legacy_workspace(document, native=observation, **options)
    except HIAProgramRejected as error:
        _bind_workspace_input(error, raw, document['schema'])
        raise
    # The original linker has already checked every count, target index,
    # public export and result-header field and admitted the complete Core.
    _, nm, _, ni, *_ = struct.unpack_from("<10Q", observation.packet)
    targets = struct.unpack_from("<" + str(ni) + "Q", observation.result, 64 + 8 * nm)
    receipt = {**receipt, "native_graph_input_sha256": sha256(observation.packet).hexdigest(),
               "native_graph_result_sha256": sha256(observation.result).hexdigest()}
    return document, checked, receipt, targets


def _resolved_interfaces(document, checked, graph, targets, target):
    functions = checked.as_dict()["functions"]
    rows = graph["function_names"]
    _require(len(rows) == len(functions)
             and all(row["linked_name"] == fn["name"] for row, fn in zip(rows, functions)),
             "native function indexes differ from the admitted Core inventory")
    by_module = [{} for _ in document["modules"]]
    for index, row in enumerate(rows):
        by_module[row["module_index"]][row["source_name"]] = functions[index]
    interfaces, bindings, cursor = [], [], 0
    for module_index, module in enumerate(document["modules"]):
        core = module["core"]
        imports = []
        for imported in module["imports"]:
            function_index = targets[cursor]
            cursor += 1
            resolved = rows[function_index]
            namespace = document["modules"][resolved["module_index"]]["core"]["module"]
            _require(namespace == imported["module"] and resolved["source_name"] == imported["symbol"],
                     "native graph target differs from the supplied import declaration")
            signature = _signature(functions[function_index])
            imports.append({"alias": imported["alias"], "namespace": namespace,
                            "symbol": resolved["source_name"], **signature})
            bindings.append({"namespace": core["module"], "alias": imported["alias"],
                             "provider_namespace": namespace, "symbol": resolved["source_name"],
                             "native_function_index": function_index,
                             "linked_name": resolved["linked_name"],
                             "signature_sha256": sha256(_wire(signature)).hexdigest()})
        interfaces.append({"schema": INTERFACE_SCHEMA, "namespace": core["module"],
            "core_schema": core["schema"], "targets": [target], "imports": imports,
            "exports": [{"symbol": name, **_signature(by_module[module_index][name])}
                        for name in module["exports"]]})
    return interfaces, bindings


def adapt_workspace_interfaces(workspace, *, native, target):
    """Explicitly describe an old workspace after native graph and Core checks.

    These inferred contracts describe the current providers. They are not an
    independently supplied consumer requirement. Callers may retain/review the
    wrapper and subsequently submit it to link_module_workspace.
    """
    _target(target)
    document, checked, graph, targets = _resolve(workspace, native)
    interfaces, bindings = _resolved_interfaces(document, checked, graph, targets, target)
    wrapper = {"schema": WORKSPACE_SCHEMA, "target": target, "entry": document["entry"],
               "modules": [{"core": module["core"], "interface": interface}
                           for module, interface in zip(document["modules"], interfaces)]}
    return wrapper, {"schema": "hepta.hia.module-interface-adapter.v1",
                     "legacy_workspace_sha256": graph["workspace_sha256"],
                     "typed_workspace_sha256": sha256(_wire(wrapper)).hexdigest(),
                     "linked_core_sha256": checked.sha256, "graph": graph,
                     "imports": bindings, "contracts_inferred_from_actual_providers": True,
                     "independent_consumer_requirements_proved": False,
                     "execution_authority_granted": False}


def _adapt_typed(workspace, target):
    value, raw = _freeze(workspace)
    _keys(value, {"schema", "target", "entry", "modules"}, "typed module workspace")
    _require(value["schema"] == WORKSPACE_SCHEMA, "explicit module-workspace.v1 required")
    _require(type(value["target"]) is str and value["target"] == target,
             "workspace target differs from explicit selected target", "E_HIA_MODULE_TARGET")
    _require(type(value["modules"]) is list and 1 <= len(value["modules"]) <= 1024,
             "module count exceeds existing native graph profile")
    interfaces, modules = [], []
    for item in value["modules"]:
        _keys(item, {"core", "interface"}, "typed module")
        contract = _interface(item["interface"])
        _require(target in contract["targets"], "selected target is outside module interface",
                 "E_HIA_MODULE_TARGET")
        core = item["core"]
        _require(type(core) is dict and core.get("module") == contract["namespace"]
                 and core.get("schema") == contract["core_schema"],
                 "module namespace/Core schema differs from its interface", "E_HIA_MODULE_CONTRACT")
        interfaces.append(contract)
        modules.append({"core": core,
                        "imports": [{"alias": row["alias"], "module": row["namespace"],
                                     "symbol": row["symbol"]} for row in contract["imports"]],
                        "exports": [row["symbol"] for row in contract["exports"]]})
    return {"schema": LEGACY_WORKSPACE_SCHEMA, "entry": value["entry"], "modules": modules}, interfaces, raw


def _link_module_workspace_with_projection(workspace, *, native, target,
                                           include_provenance=False):
    """Link exact typed contracts through the existing native graph and Core.

    All target declarations are checked before executing the graph. Supplied
    interfaces are compared with the resolved admitted functions of that one
    invocation, including unused imports and module-visible private ABI loans.
    """
    _require(type(include_provenance) is bool, "include_provenance must be a bool")
    _target(target)
    legacy, required, raw = _adapt_typed(workspace, target)
    try:
        document, checked, graph, targets = _resolve(
            legacy, native, include_provenance=include_provenance)
    except HIAProgramRejected as error:
        _bind_workspace_input(error, raw, WORKSPACE_SCHEMA)
        raise
    actual, bindings = _resolved_interfaces(document, checked, graph, targets, target)
    for declared, observed in zip(required, actual):
        for section in ("imports", "exports"):
            _require(len(declared[section]) == len(observed[section]),
                     "declared and resolved interface inventories differ", "E_HIA_MODULE_CONTRACT")
            for index, (expected, found) in enumerate(zip(declared[section], observed[section])):
                differences = sorted(key for key in expected if expected[key] != found[key])
                _require(not differences,
                         declared["namespace"] + " " + section + "[" + str(index) + "] differs in "
                         + ", ".join(differences), "E_HIA_MODULE_CONTRACT")
    report = {"schema": "hepta.hia.module-interface-link.v1", "status": "VERIFIED_UNPUBLISHED",
              "target": target, "workspace_schema": WORKSPACE_SCHEMA,
              "workspace_input_sha256": sha256(raw).hexdigest(),
              "interface_sha256": sha256(_wire(required)).hexdigest(),
              "legacy_workspace_sha256": graph["workspace_sha256"],
              "linked_core_sha256": checked.sha256, "interfaces": required,
              "imports": bindings, "graph": graph,
              "claims": {"native_graph_resolution_used": True, "whole_core_admission_checked": True,
                         "declared_module_contracts_checked": True, "target_contracts_checked": True,
                         "returned_loan_parameter_positions_checked": True,
                         "old_workspace_wire_changed": False, "fallback_used": False,
                         "backend_refinement_proved": False, "execution_authority_granted": False,
                         "MCP_available": False, "whole_language_self_hosted": False}}
    if include_provenance:
        origin = graph.pop("structural_origin")
        # Projection preserves the Core arrays, but its JSON input is different.
        report["structural_origin"] = {
            **origin, "source_schema": WORKSPACE_SCHEMA,
            "workspace_input_sha256": sha256(raw).hexdigest(),
        }
    # Retain exactly the deterministic bytes consumed by the original graph
    # materializer. The outer module document has a different source identity.
    # Both installed production and the public API use this same invocation;
    # the adapter must not resolve imports a second time.
    projection = bounded_json_wire(legacy, MAX_BYTES)
    _require(sha256(projection).hexdigest() == report["legacy_workspace_sha256"],
             "deterministic workspace projection differs from the native graph input")
    return checked, report, projection


def link_module_workspace(workspace, *, native, target, include_provenance=False):
    """Check declared contracts with one native graph and whole-Core admission."""
    checked, report, _projection = _link_module_workspace_with_projection(
        workspace, native=native, target=target, include_provenance=include_provenance)
    return checked, report


def _module_build_deadline(target, kind, timeout_seconds):
    _target(target)
    _require(type(kind) is str and kind in {"object", "shared"}, "object or shared output required")
    _require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
             and 0 < timeout_seconds <= 300, "build timeout must be in (0,300] seconds")
    return time.monotonic() + timeout_seconds


def _build_linked_module(checked, interfaces, output, *, target, kind, linker, deadline):
    """Emit an already admitted snapshot without resolving its imports again."""
    remaining = deadline - time.monotonic()
    _require(remaining > 0, "build deadline exhausted after interface validation")
    from .hia_program_native import emit_program_machine, compile_program_machine
    image = emit_program_machine(checked, target=target)
    _require(image.core_sha256 == checked.sha256, "direct emitter received another Core")
    remaining = deadline - time.monotonic()
    _require(remaining > 0, "build deadline exhausted after direct emission")
    built = compile_program_machine(image, program=checked, output=output, kind=kind,
                                    linker=linker, timeout_seconds=remaining)
    _require(built["core_sha256"] == checked.sha256, "direct backend built another Core")
    return {"schema": "hepta.hia.module-interface-build.v1", "status": "VERIFIED_CORE_DIRECT_BUILD",
            "target": target, "kind": kind, "interfaces": interfaces, "native": built,
            "binding": {"linked_core_sha256": checked.sha256,
                        "interface_sha256": interfaces["interface_sha256"],
                        "workspace_input_sha256": interfaces["workspace_input_sha256"],
                        "native_graph_image_sha256": interfaces["graph"]["native_image_sha256"],
                        "object_sha256": built["object_sha256"], "artifact_sha256": built["artifact_sha256"]},
            "claims": {"module_contracts_checked": True, "exact_linked_core_built": True,
                       "direct_machine_code": True, "llvm_codegen_used": False,
                       "fallback_used": False, "backend_refinement_proved": False,
                       "generated_program_executed": False, "MCP_available": False}}


def build_module_workspace(workspace, output, *, native, target, kind="object",
                           linker="ld", timeout_seconds=60):
    """Check module contracts, then build that exact Core with the direct backend.

    This hosted API does not change the installed Typed producer's accepted
    format or operator selection. Native graph and backend implementations
    remain trusted; an interface receipt is not a machine-refinement proof.
    """
    deadline = _module_build_deadline(target, kind, timeout_seconds)
    checked, interfaces = link_module_workspace(workspace, native=native, target=target)
    return _build_linked_module(checked, interfaces, output, target=target, kind=kind,
                                linker=linker, deadline=deadline)
