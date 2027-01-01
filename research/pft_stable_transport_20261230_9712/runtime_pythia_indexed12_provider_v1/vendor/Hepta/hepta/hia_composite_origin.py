"""Observe actual structural elaboration without granting Core admission.

The opt-in inventory covers functions, blocks, operations and terminators. It
names original JSON paths, not JSON token spans or assembly source positions.
Native function/outer protocols without origin events remain unsupported.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from .hia_program import HIAProgramRejected, VerifiedProgram, MAX_BYTES, MAX_NODES, _decode
from .hia_schema import COMPOSITE_SCHEMAS

SCHEMA = "hepta.hia.composite-elaboration-origin.v1"
OBJECT_SCHEMA = "hepta.hia.composite-object-source-map.v1"
TARGET = "x86_64-unknown-linux-gnu"
_KINDS = ("function", "block", "operation", "terminator")


class CompositeOriginRejected(HIAProgramRejected):
    def __init__(self, message):
        super().__init__(message, "E_HIA_COMPOSITE_ORIGIN")
        self.phase = "source_origin"


def _require(condition, message):
    if not condition:
        raise CompositeOriginRejected(message)


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _implementation():
    paths = (Path(__file__), Path(__file__).with_name("hia_program_composite.py"))
    return sha256(_wire({p.name: sha256(p.read_bytes()).hexdigest() for p in paths})).hexdigest()


def composite_origin_profile():
    return {"schema": SCHEMA, "input_schemas": sorted(COMPOSITE_SCHEMAS),
            "api": "hepta.hia_core_api.verify_composite_with_origin",
            "validation_api": "hepta.hia_core_api.validate_composite_origin",
            "structural_kinds": list(_KINDS), "source_byte_spans": False,
            "max_origin_bytes": MAX_BYTES,
            "function_and_outer_owner": "actual hosted reference elaborator",
            "native_function_or_outer_origins": False,
            "object_map_schema": OBJECT_SCHEMA, "object_targets": [TARGET],
            "object_map_api": "hepta.hia_core_api.emit_composite_machine_with_map",
            "object_query_api": "hepta.hia_core_api.locate_composite_object_instruction",
            "module_object_source_map": {
                "schema": "hepta.hia.composite-module-object-source-map.v1",
                "api": "hepta.hia_core_api.emit_composite_module_workspace_machine_with_map",
                "query_api": "hepta.hia_core_api.locate_composite_module_object_instruction",
                "targets": [TARGET], "selection": "explicit original inputs by integer module index",
                "default_enabled": False, "closed_composite_providers_only": True,
                "workspace_wire_changed": False, "source_byte_spans": False,
                "generated_and_canonical_assembly_spans": True,
                "location_domain": "ELF64 ET_REL section and object file offsets",
                "loaded_addresses": False, "MCP_available": False,
                "mapping_grants_admission": False, "mapping_grants_execution": False,
            },
            "nominal_cross_module_linking": False, "MCP_available": False,
            "mapping_grants_admission": False, "mapping_grants_execution": False}


def _nodes(document):
    """Enumerate actual containers; never decode generated names into paths."""
    for fi, function in enumerate(document["functions"]):
        fp = f"/functions/{fi}"
        yield fp, "function", function
        for bi, block in enumerate(function["blocks"]):
            bp = f"{fp}/blocks/{bi}"
            yield bp, "block", block
            for oi, operation in enumerate(block["ops"]):
                yield f"{bp}/ops/{oi}", "operation", operation
            yield bp + "/term", "terminator", block["term"]


class _ElaborationOriginCapture:
    """Per-invocation bindings recorded by the real elaborator's append sites."""

    def __init__(self, document, canonical, original):
        self.source = document
        self.canonical = canonical
        self.original = original
        self.source_objects = {}
        self.source_operations = {}
        self.records = {}
        self.helper_requests = {}
        self.current = None
        # A malformed source still receives its original semantic refusal.
        # Register only actual containers; this is not a second shape checker.
        functions = document.get("functions")
        if type(functions) is list:
            for fi, function in enumerate(functions):
                fp = f"/functions/{fi}"
                self._source(function, fp, "function")
                blocks = function.get("blocks") if type(function) is dict else None
                if type(blocks) is not list:
                    continue
                for bi, block in enumerate(blocks):
                    bp = f"{fp}/blocks/{bi}"
                    self._source(block, bp, "block")
                    if type(block) is not dict:
                        continue
                    operations = block.get("ops")
                    if type(operations) is list:
                        for oi, operation in enumerate(operations):
                            path = f"{bp}/ops/{oi}"
                            self._source(operation, path, "operation")
                            self.source_operations[path] = None
                    term = block.get("term")
                    self._source(term, bp + "/term", "terminator")
                    cases = term.get("cases") if type(term) is dict else None
                    if type(cases) is list:
                        for ci, case in enumerate(cases):
                            self._source(case, f"{bp}/term/cases/{ci}", "case")

    def _source(self, node, path, kind):
        if type(node) is dict:
            _require(id(node) not in self.source_objects, "source container has aliased occurrences")
            self.source_objects[id(node)] = (node, path, kind)

    def at(self, source):
        row = self.source_objects.get(id(source))
        self.current = row[1:] if row is not None and row[0] is source else None

    def _path(self, source):
        row = self.source_objects.get(id(source))
        _require(row is not None and row[0] is source, "origin event names no captured source container")
        return row[1]

    def _record(self, kind, node, sources, *, synthetic=False, reason="elaboration", helper=None):
        key = (kind, id(node))
        _require(key not in self.records, "primitive origin event is repeated")
        _require(len(self.records) < MAX_NODES, "primitive origin inventory exceeds finite node budget")
        self.records[key] = (node, sha256(_wire(node)).hexdigest(), tuple(sources),
                             synthetic, reason, helper)

    def operation(self, source, emitted):
        path = self._path(source)
        _require(path in self.source_operations and self.source_operations[path] is None,
                 "source operation event is missing or repeated")
        self.source_operations[path] = tuple(id(node) for node in emitted)
        for node in emitted:
            self._record("operation", node, (path,), reason="operation_expansion")

    def terminator(self, source_block, source_term, blocks, previous_operations):
        source = self._path(source_term)
        _require(bool(blocks), "terminator produced no original primitive block")
        for index, block in enumerate(blocks):
            self._record("block", block,
                         (self._path(source_block),) if index == 0 else (source,),
                         synthetic=index != 0,
                         reason="source_block" if index == 0 else "terminator_expansion")
            first = previous_operations if index == 0 else 0
            for node in block["ops"][first:]:
                self._record("operation", node, (source,), synthetic=True,
                             reason="terminator_expansion")
            self._record("terminator", block["term"], (source,),
                         synthetic=index != 0 or source_term["op"] == "match",
                         reason="terminator_expansion")

    def function(self, source, lowered):
        self._record("function", lowered, (self._path(source),), reason="source_function")

    def helper_request(self, key):
        _require(self.current is not None and self.current[1] == "operation",
                 "task helper request lacks its actual source operation")
        paths = self.helper_requests.setdefault(key, {})
        paths.setdefault(self.current[0], None)

    def helper(self, key, function):
        _require(key in self.helper_requests, "helper was not requested by a captured operation")
        for _, kind, node in _nodes({"functions": [function]}):
            self._record(kind, node, (), synthetic=True, reason="task_helper", helper=key)

    def unchanged(self):
        _require(_wire(self.source) == self.canonical,
                 "composite input changed during observed elaboration")

    def _row(self, path, kind, node):
        record = self.records.get((kind, id(node)))
        _require(record is not None and record[0] is node
                 and record[1] == sha256(_wire(node)).hexdigest(),
                 "primitive node has no unchanged actual origin event")
        _, digest, sources, synthetic, reason, helper = record
        related = () if helper is None else self.helper_requests.get(helper, ())
        _require(helper is None or bool(related), "synthetic helper has no retained triggering operations")
        return {"primitive_path": path, "kind": kind, "primitive_node_sha256": digest,
                "source_paths": list(sources), "related_source_paths": list(related),
                "synthetic": synthetic, "reason": reason}

    def document(self, checked, lowered, implementation):
        self.unchanged()
        _require(checked.canonical_bytes == _wire(lowered), "admitted Core differs from observed elaboration")
        nodes = [self._row(path, kind, node) for path, kind, node in _nodes(lowered)]
        _require(len(nodes) == len(self.records), "origin events and primitive inventory differ")
        _require(all(value is not None for value in self.source_operations.values()),
                 "source operation inventory is incomplete")
        by_identity = {id(node): path for path, kind, node in _nodes(lowered) if kind == "operation"}
        source_operations = []
        for path, emitted in self.source_operations.items():
            _require(all(identifier in by_identity for identifier in emitted),
                     "source operation names a foreign primitive output")
            source_operations.append({"source_path": path,
                "primitive_paths": [by_identity[identifier] for identifier in emitted],
                "status": "expanded" if emitted else "no_primitive_operations"})
        result = {"schema": SCHEMA, "input_schema": self.source["schema"],
                "input_sha256": sha256(self.original).hexdigest(), "input_bytes": len(self.original),
                "canonical_input_sha256": checked.input_sha256,
                "core_schema": lowered["schema"], "core_sha256": checked.sha256,
                "elaboration_implementation_sha256": implementation,
                "function_and_outer_owner": "actual hosted reference elaborator",
                "nodes": nodes, "source_operations": source_operations,
                "inventory": {kind + "s": sum(row["kind"] == kind for row in nodes) for kind in _KINDS},
                "complete_structural_inventory": True, "whole_core_admission_checked": True,
                "source_byte_spans": False, "machine_locations": False,
                "mapping_grants_admission": False}
        _require(len(_wire(result)) <= MAX_BYTES, "composite origin exceeds its finite byte budget")
        return result

    def _bind(self, error, origin):
        error.source_sha256 = sha256(self.original).hexdigest()
        error.source_bytes = len(self.original)
        if origin is not None:
            context = error.location if type(error.location) is dict else {}
            error.location = {**context, "composite_origin": {
                **origin, "input_schema": self.source["schema"],
                "input_sha256": error.source_sha256, "input_bytes": error.source_bytes,
                "source_byte_spans": False, "mapping_grants_admission": False}}

    def elaboration_refusal(self, error):
        origin = None if self.current is None else {
            "source_paths": [self.current[0]], "kind": self.current[1],
            "stage": "elaboration", "synthetic": False, "related_source_paths": []}
        self._bind(error, origin)

    def primitive_refusal(self, error, lowered):
        """Use checker context and actual nodes; unknown context stays unlocated."""
        try:
            origin = self._primitive_refusal_origin(error.location, lowered)
        except (KeyError, IndexError, TypeError, ValueError, UnicodeError, OverflowError, RecursionError):
            # A malformed generated container has already received its Core
            # refusal. Optional origin lookup must never replace that error.
            origin = None
        self._bind(error, origin)

    def _primitive_refusal_origin(self, context, lowered):
        origin = None
        known_kinds = {"function", "block", "instruction", "terminator",
                       "duplicate_function", "duplicate_block", "duplicate_definition"}
        if (type(context) is dict and context.get("kind") in known_kinds
                and (context.get("kind") not in {"instruction", "terminator"} or "block" in context)):
            functions = lowered["functions"]
            fi = context.get("function_index")
            if "function_index" not in context:
                matches = [i for i, fn in enumerate(functions) if fn.get("name") == context.get("function")]
                fi = matches[0] if len(matches) == 1 else None
            if (type(fi) is int and 0 <= fi < len(functions)
                    and functions[fi].get("name") == context.get("function")):
                fn = functions[fi]
                path, kind, node = f"/functions/{fi}", "function", fn
                if "block" in context:
                    blocks = fn["blocks"]
                    bi = context.get("block_index")
                    if "block_index" not in context:
                        matches = [i for i, block in enumerate(blocks) if block.get("id") == context.get("block")]
                        bi = matches[0] if len(matches) == 1 else None
                    if not (type(bi) is int and 0 <= bi < len(blocks)
                            and blocks[bi].get("id") == context["block"]):
                        node = None
                    else:
                        path += f"/blocks/{bi}"
                        kind, node = "block", blocks[bi]
                        if context.get("kind") == "instruction":
                            oi = context.get("operation")
                            if type(oi) is int and 0 <= oi < len(node["ops"]):
                                path += f"/ops/{oi}"
                                kind, node = "operation", node["ops"][oi]
                            else:
                                node = None
                        elif context.get("kind") == "terminator":
                            path += "/term"
                            kind, node = "terminator", node["term"]
                if node is not None:
                    origin = {**self._row(path, kind, node), "stage": "primitive_admission"}
        return origin


def verify_composite_with_origin(program):
    """Admit the actual elaboration and return a separate structural sidecar."""
    from .hia_program import verify_program
    from .hia_program_composite import elaborate_program
    expected = program if isinstance(program, VerifiedProgram) else None
    if expected is not None:
        _require(type(expected.structured_bytes) is bytes, "an explicit composite input is required")
        program = expected.structured_bytes
    document, canonical = _decode(program)
    _require(type(document) is dict and type(document.get("schema")) is str
             and document["schema"] in COMPOSITE_SCHEMAS,
             "an explicit supported composite schema is required")
    original = program if type(program) is bytes else program.encode("utf-8") if type(program) is str else canonical
    implementation = _implementation()
    capture = _ElaborationOriginCapture(document, canonical, original)
    try:
        lowered = elaborate_program(document, _origin_capture=capture)
    except HIAProgramRejected as error:
        capture.elaboration_refusal(error)
        raise
    capture.unchanged()
    try:
        core = verify_program(lowered)
    except HIAProgramRejected as error:
        capture.primitive_refusal(error, lowered)
        raise
    checked = VerifiedProgram(core.canonical_bytes, canonical)
    if expected is not None and (checked.canonical_bytes != expected.canonical_bytes
                                 or checked.structured_bytes != expected.structured_bytes):
        raise HIAProgramRejected("structured input and executable core differ", "E_HIA_CORE")
    origin = capture.document(checked, lowered, implementation)
    _require(_implementation() == implementation, "origin implementation changed during generation")
    return checked, origin


def validate_composite_origin(program, origin):
    """Re-elaborate and re-admit before comparing any supplied metadata."""
    checked, actual = verify_composite_with_origin(program)
    _require(type(origin) is dict, "a structural origin document is required")
    submitted, _ = _decode(origin)
    _require(_wire(submitted) == _wire(actual), "origin differs from this actual composite elaboration")
    return checked, deepcopy(actual)
