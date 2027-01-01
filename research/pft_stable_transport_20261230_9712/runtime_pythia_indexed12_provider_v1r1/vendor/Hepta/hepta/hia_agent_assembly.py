"""Compact, deterministic spelling of checked primitive HIA Core.

This frontend supplies syntax only. Types, effects, ownership, calls, CFG edges,
integer modes and attributes stay explicit, and the existing whole-program
verifier remains the sole semantic authority. No expression synthesis, repair,
automatic cast, inferred cleanup, optimizer, or second evaluator lives here.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
import re

from .hia_json_preflight import preflight_hia_json
from .hia_program import HIAProgramRejected, VerifiedProgram, verify_program
from .hia_program_tools import HIAEditRejected, decode_json
from .hia_schema import SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9, supports_feature

ASSEMBLY_SCHEMA = "hepta.hia.agent-assembly.v1"
WIRE_HEADER = "hia-asm.v1"
AUTHORING_HEADER = "hia-asm.v2"
WIRE_HEADERS = (WIRE_HEADER, AUTHORING_HEADER)
CORE_SCHEMAS = frozenset({SCHEMA_V6, SCHEMA_V7, SCHEMA_V8, SCHEMA_V9})
MAX_SOURCE_BYTES = 1024 * 1024
MAX_LINES = 16384
MAX_LINE_BYTES = 16384
MAX_FUNCTIONS = 256
MAX_BLOCKS = 4096
MAX_OPERATIONS = 16384
MAX_LIST_ITEMS = 256
MAX_ATTRIBUTE_NODES = 2048
MAX_ATTRIBUTE_DEPTH = 16

_NAME = r"[A-Za-z_][A-Za-z_0-9]{0,127}"
_OPCODE = r"[A-Za-z_][A-Za-z_0-9.]{0,127}"
_HEADER = re.compile(rf"(?:{re.escape(WIRE_HEADER)}|{re.escape(AUTHORING_HEADER)})\s+(\S+)\s+({_NAME})")
_FUNCTION = re.compile(
    rf"fn\s+({_NAME})\(([^()]*)\)\s*->\s*\(([^()]*)\)"
    rf"\s+effects\(([^()]*)\)\s+entry\(({_NAME})\)"
    rf"(?:\s+return_loans\(([^()]*)\))?")
_BLOCK = re.compile(rf"block\s+({_NAME})\(([^()]*)\)")
_INSTRUCTION = re.compile(rf"([^=]+)\s*=\s*({_OPCODE})\(([^()]*)\)(?:\s+(.*))?")
_SHORT_CONST = re.compile(r"([^=]+)\s*=\s*const\s+(-?[0-9]+|true|false|null)")
_SHORT_CALL = re.compile(rf"([^=]+)\s*=\s*call\s+({_NAME})\(([^()]*)\)")
_RETURN = re.compile(r"ret\(([^()]*)\)")
_JUMP = re.compile(rf"jump\s+({_NAME})\(([^()]*)\)")
_BRANCH = re.compile(rf"branch\s+({_NAME})\s+({_NAME})\(([^()]*)\)\s+({_NAME})\(([^()]*)\)")
_TRAP = re.compile(rf"trap\s+({_NAME})")
_SOURCE_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufeff]")


def assembly_language_profile():
    """Detached syntax metadata; parser and Core checks retain authority."""
    return {
        "schema": "hepta.hia.assembly-language-profile.v1",
        "canonical_header": WIRE_HEADER, "accepted_headers": list(WIRE_HEADERS),
        "v1_grammar_preserved": True,
        "v2_conveniences": ["hash comments outside strings", "entry block (*)", "typed const literal", "typed call callee(arguments)"],
        "convenience_lowering": "deterministic syntax expansion to the same explicit Core",
        "selfhost_compiler_text_input": "canonical hia-asm.v1 after public frontend admission",
        "core_schemas": sorted(CORE_SCHEMAS), "parameter_types": "explicit",
        "integer_overflow": "explicit opcode or cast mode",
        "ownership_and_release": "explicit operations",
        "effects": "explicit function declaration and checked call propagation",
        "return_loans": "explicit formal-name/null origins in v8/v9",
        "canonical_renderer": "hepta.hia_agent_assembly.render_assembly",
        "canonical_core_authority": "hepta.hia_program.verify_program",
        "semantic_context_inference": False,
        "source_map_api": "hepta.hia_agent_assembly.assemble_program_with_map",
        "normalization_provenance_api": "hepta.hia_agent_assembly.canonicalize_assembly(include_provenance=True)",
        "normalization_provenance_schema": "hepta.hia.assembly-normalization-provenance.v1",
        "object_source_map_api": "hepta.hia_program_native.emit_assembly_machine_with_map",
        "object_source_map_schema": "hepta.hia.assembly-object-source-map.v1",
        "object_source_map_scope": {
            "target": "x86_64-unknown-linux-gnu", "object_type": "ELF ET_REL",
            "source_kind": "primitive assembly", "instruction_ranges_only": True,
            "module_inputs": False, "composite_inputs": False, "loaded_addresses": False,
        },
        "surface_rules": {
            "header": _HEADER.pattern, "function": _FUNCTION.pattern,
            "block": _BLOCK.pattern, "instruction": _INSTRUCTION.pattern,
            "return": _RETURN.pattern, "jump": _JUMP.pattern,
            "branch": _BRANCH.pattern, "trap": _TRAP.pattern,
            "v2_const": _SHORT_CONST.pattern, "v2_call": _SHORT_CALL.pattern},
        "surface_rule_scope": "lexical recognizers; parser state and Core admission remain mandatory",
        "syntax_limits": {"source_bytes": MAX_SOURCE_BYTES, "lines": MAX_LINES,
            "line_bytes": MAX_LINE_BYTES, "functions": MAX_FUNCTIONS,
            "blocks": MAX_BLOCKS, "operations": MAX_OPERATIONS,
            "list_items": MAX_LIST_ITEMS, "attribute_depth": MAX_ATTRIBUTE_DEPTH},
        "max_source_bytes": MAX_SOURCE_BYTES, "max_lines": MAX_LINES,
    }


def probe_assembly_header(source):
    """Separate an explicit assembly marker from a recognized header version.

    This selects a parser, not an admitted version. Unknown markers must reach
    the assembly syntax refusal. Leading comments still qualify only for v2.
    JSON retains its own input limits.
    """
    result = {"assembly_marked": False, "accepted_header": None}
    raw = source.encode("utf-8") if type(source) is str else source
    if type(raw) is not bytes:
        return result
    leading_comments = False
    for row in raw.split(b"\n"):
        row = row.strip(b" \t\r")
        if not row:
            continue
        if row.startswith(b"#"):
            leading_comments = True
            continue
        result["assembly_marked"] = row.startswith(b"hia-asm.")
        for header in WIRE_HEADERS:
            prefix = header.encode("ascii")
            if row.startswith(prefix):
                try:
                    tail = row[len(prefix):].decode("utf-8")
                except UnicodeError:
                    return result
                if (not tail or tail[0].isspace()) and not (leading_comments and header == WIRE_HEADER):
                    result["accepted_header"] = header
                    return result
        return result
    return result


def declared_assembly_header(source):
    """Return only a recognized version; unknown markers grant no admission."""
    return probe_assembly_header(source)["accepted_header"]


def _without_comment(line):
    quoted = escaped = False
    for index, char in enumerate(line):
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char == "#":
            return line[:index].rstrip(" \t")
    return line


class HIAAssemblyRejected(HIAProgramRejected):
    """A bounded syntax/representation refusal or the original Core refusal."""

    def __init__(self, message, code="E_HIA_ASSEMBLY", *, line=None, phase="syntax"):
        self.line = line
        self.column = None
        self.source_span = None
        self.related_locations = []
        self.phase = phase
        super().__init__((f"line {line}: " if line is not None else "") + message, code)


def _reject(message, *, line=None, limit=False):
    raise HIAAssemblyRejected(message, "E_HIA_ASSEMBLY_LIMIT" if limit else "E_HIA_ASSEMBLY",
                              line=line)


def _source(value):
    if type(value) not in (str, bytes):
        _reject("source must be UTF-8 text or bytes")
    if len(value) > MAX_SOURCE_BYTES:
        _reject("source exceeds byte budget", limit=True)
    try:
        raw = value.encode("utf-8") if type(value) is str else value
        if len(raw) > MAX_SOURCE_BYTES:
            _reject("source exceeds byte budget", limit=True)
        text = raw.decode("utf-8")
    except UnicodeError as exc:
        raise HIAAssemblyRejected("source is not valid UTF-8") from exc
    # LF and optional CRLF are the only line separators. Do not let Unicode
    # splitlines(), NUL, BOM or terminal controls change visible tokenization.
    # The pattern is the exact rejected set from the character-wise check:
    # ASCII controls except TAB/LF/CR, plus BOM. UTF-8 and source-size checks
    # still precede it, and the separate CRLF/line checks still follow it.
    if _SOURCE_CONTROL.search(text) is not None:
        _reject("unsupported control character or byte-order mark")
    lines = text.split("\n")
    if len(lines) > MAX_LINES:
        _reject("source exceeds line budget", limit=True)
    for number, line in enumerate(lines, 1):
        if len(line.encode("utf-8")) > MAX_LINE_BYTES:
            _reject("line exceeds byte budget", line=number, limit=True)
        if "\r" in line.removesuffix("\r"):
            _reject("carriage return must be part of CRLF", line=number)
    return raw, lines


def _items(value, line):
    if not value.strip():
        return []
    parts = [part.strip() for part in value.split(",")]
    if len(parts) > MAX_LIST_ITEMS:
        _reject("list exceeds item budget", line=line, limit=True)
    if any(not part for part in parts):
        _reject("empty list item", line=line)
    return parts


def _names(value, line):
    parts = _items(value, line)
    if any(re.fullmatch(_NAME, part) is None for part in parts):
        _reject("expected explicit ASCII names", line=line)
    return parts


def _parameters(value, line):
    result = []
    for part in _items(value, line):
        match = re.fullmatch(rf"({_NAME})\s*:\s*({_NAME})", part)
        if match is None:
            _reject("expected name:type for every value", line=line)
        result.append({"name": match[1], "type": match[2]})
    return result


def _attrs(value, line):
    if value is None:
        return {}
    try:
        preflight_hia_json(value, max_nodes=MAX_ATTRIBUTE_NODES,
                          max_depth=MAX_ATTRIBUTE_DEPTH)
        from . import hia_native_helpers
        if (not os.environ.get("HEPTA_HIA_JSON_PREFLIGHT_MANIFEST")
                and not os.environ.get("HEPTA_HIA_JSON_DECODE_MANIFEST")
                and hia_native_helpers._CORE_ARM64_BINDING is None
                and len(value) <= MAX_LINE_BYTES
                and len(value.encode("utf-8")) <= MAX_LINE_BYTES):
            # This fresh, stricter scan already excludes duplicate keys and
            # nonfinite numbers. The same stdlib decoder constructs the value;
            # a second scan with the broader Agent budgets adds no admission.
            # Any Core binding, including non-JSON profiles, keeps the original
            # owner/check path. Probing it here would move its failures outside
            # decode_json's original wrapping.
            try:
                attrs = json.loads(value)
            except OverflowError as exc:
                raise HIAEditRejected(
                    "E_HIA_EDIT: JSON node/depth budget exceeded before decoding"
                ) from exc
            except ValueError as exc:
                raise HIAEditRejected("E_HIA_EDIT: invalid JSON: " + str(exc)) from exc
            except RecursionError as exc:
                raise HIAEditRejected("E_HIA_EDIT: invalid JSON") from exc
        else:
            # Preserve all selected/broken native owners and their checks.
            # Larger direct internal calls retain the original byte budget.
            attrs = decode_json(value)
    except (ValueError, OverflowError, HIAEditRejected) as exc:
        raise HIAAssemblyRejected("attributes require bounded strict JSON", line=line) from exc
    if type(attrs) is not dict:
        _reject("attributes must be one JSON object", line=line)
    return attrs


def _json_member_string_span(text, member):
    """Return the exact string contents of one already-admitted JSON member."""
    decoder = json.JSONDecoder()
    position = 0
    while text[position].isspace():
        position += 1
    if text[position] != "{":
        raise ValueError("admitted attributes are not an object")
    position += 1
    while True:
        while position < len(text) and text[position].isspace():
            position += 1
        if text[position] == "}":
            return None
        key, position = decoder.raw_decode(text, position)
        while text[position].isspace():
            position += 1
        if text[position] != ":":
            raise ValueError("admitted attribute member has no separator")
        position += 1
        while text[position].isspace():
            position += 1
        start = position
        value, position = decoder.raw_decode(text, position)
        if key == member:
            return (start + 1, position - 1) if type(value) is str else None
        while text[position].isspace():
            position += 1
        if text[position] == "}":
            return None
        if text[position] != ",":
            raise ValueError("admitted attribute member has no delimiter")
        position += 1

def _parse_assembly_document(source: str | bytes, *, locations=None) -> dict:
    """Construct a fresh syntax document without granting Core authority.

    The same source, syntax and attribute bounds apply. The returned mutable
    document is not verified; public callers use assemble_program. Internal
    fixture authors may transform it before their final independent admission.
    No parsed document, VerifiedProgram or admission result is cached.
    """
    _, lines = _source(source)
    authoring = declared_assembly_header(source) == AUTHORING_HEADER
    document = None
    function = block = None
    blocks = operations = 0
    byte_offset = 0
    for number, raw in enumerate(lines, 1):
        line = raw.removesuffix("\r").strip(" \t")
        if authoring:
            line = _without_comment(line)
        line_offset = byte_offset
        byte_offset += len(raw.encode("utf-8")) + 1

        def mark(path, kind, *, match=None, group=0, value=None, start=None, end=None):
            if locations is None:
                return
            indent = len(raw) - len(raw.lstrip(" \t"))
            begin = indent + (match.start(group) if match is not None else 0) if start is None else start
            finish = indent + (match.end(group) if match is not None else len(line)) if end is None else end
            row = {"path": path, "kind": kind, "line": number, "column": begin + 1,
                   "end_line": number, "end_column": finish + 1,
                   "byte_start": line_offset + len(raw[:begin].encode("utf-8")),
                   "byte_end": line_offset + len(raw[:finish].encode("utf-8"))}
            if function is not None:
                row["function"] = function["name"]
            if block is not None:
                row["block"] = block["id"]
            if value is not None:
                row["value"] = value
            locations.append(row)

        def mark_parameters(path, match, group):
            if locations is None:
                return
            indent = len(raw) - len(raw.lstrip(" \t"))
            for index, item in enumerate(re.finditer(rf"({_NAME})\s*:\s*({_NAME})", match[group])):
                begin = indent + match.start(group) + item.start(1)
                end = indent + match.start(group) + item.end(1)
                mark(path + "/" + str(index), "value_definition", value=item[1], start=begin, end=end)

        def mark_names(path, match, group):
            if locations is None:
                return
            indent = len(raw) - len(raw.lstrip(" \t"))
            for index, item in enumerate(re.finditer(_NAME, match[group])):
                begin = indent + match.start(group) + item.start()
                end = indent + match.start(group) + item.end()
                mark(path + "/" + str(index), "value_use", value=item[0], start=begin, end=end)
        if not line:
            continue
        if document is None:
            match = _HEADER.fullmatch(line)
            if match is None or match[1] not in CORE_SCHEMAS:
                _reject("expected explicit hia-asm.v1/v2, primitive v6/v7/v8/v9 schema, and module", line=number)
            document = {"schema": match[1], "module": match[2], "functions": []}
            mark("/module", "module", match=match, group=2, value=match[2])
            continue
        if function is None:
            exports = re.fullmatch(r"exports\(([^()]*)\)", line)
            if exports is not None:
                if "exports" in document or document["functions"]:
                    _reject("exports may occur once, before all functions", line=number)
                document["exports"] = _names(exports[1], number)
                mark("/exports", "exports", match=exports)
                continue
            match = _FUNCTION.fullmatch(line)
            if match is None:
                _reject("expected explicit function header", line=number)
            if len(document["functions"]) >= MAX_FUNCTIONS:
                _reject("function inventory exceeds budget", line=number, limit=True)
            function = {"name": match[1], "params": _parameters(match[2], number),
                        "returns": _names(match[3], number), "effects": _names(match[4], number),
                        "entry": match[5], "blocks": []}
            if match[6] is not None:
                if not supports_feature(document["schema"], "parameter_loan_returns"):
                    _reject("return_loans requires explicit Core v8 or later", line=number)
                try:
                    preflight_hia_json(match[6], max_nodes=MAX_LIST_ITEMS + 1, max_depth=2)
                    origins = decode_json(match[6])
                except (ValueError, OverflowError, HIAEditRejected) as exc:
                    raise HIAAssemblyRejected("return_loans requires bounded strict JSON", line=number) from exc
                if (type(origins) is not list or len(origins) > MAX_LIST_ITEMS
                        or any(x is not None and (type(x) is not str or re.fullmatch(_NAME, x) is None)
                               for x in origins)):
                    _reject("return_loans requires a list of formal names or null", line=number)
                function["return_loans"] = origins
            document["functions"].append(function)
            block = None
            function_path = "/functions/" + str(len(document["functions"]) - 1)
            mark(function_path, "function", match=match)
            mark_parameters(function_path + "/params", match, 2)
            if match[6] is not None and locations is not None:
                indent = len(raw) - len(raw.lstrip(" \t"))
                # The complete JSON list was admitted above. Walk its actual
                # tokens so escaped names cannot disappear or shift later
                # item indices. This constructs positions, not Core authority.
                decoder = json.JSONDecoder()
                cursor = match[6].index("[") + 1
                for index, origin in enumerate(origins):
                    while match[6][cursor].isspace():
                        cursor += 1
                    begin = cursor
                    _, cursor = decoder.raw_decode(match[6], cursor)
                    end = cursor
                    if type(origin) is str:
                        begin += 1
                        end -= 1
                    mark(function_path + "/return_loans/" + str(index), "returned_loan_origin",
                         value=origin, start=indent + match.start(6) + begin,
                         end=indent + match.start(6) + end)
                    while match[6][cursor].isspace():
                        cursor += 1
                    if index + 1 < len(origins):
                        if match[6][cursor] != ",":
                            raise ValueError("admitted returned-loan list has no delimiter")
                        cursor += 1
            continue
        if line == "end":
            if block is None or "term" not in block:
                _reject("function must end after a block terminator", line=number)
            function = block = None
            continue
        match = _BLOCK.fullmatch(line)
        if match is not None:
            if block is not None and "term" not in block:
                _reject("previous block has no terminator", line=number)
            blocks += 1
            if blocks > MAX_BLOCKS:
                _reject("block inventory exceeds budget", line=number, limit=True)
            abbreviated = authoring and match[2].strip() == "*"
            if abbreviated and match[1] != function["entry"]:
                _reject("(*) is permitted only on the explicitly named entry block", line=number)
            params = [dict(p) for p in function["params"]] if abbreviated else _parameters(match[2], number)
            block = {"id": match[1], "params": params, "ops": []}
            function["blocks"].append(block)
            block_path = function_path + "/blocks/" + str(len(function["blocks"]) - 1)
            mark(block_path, "block", match=match)
            mark_parameters(block_path + "/params", match, 2)
            if abbreviated:
                for index, parameter in enumerate(params):
                    mark(block_path + "/params/" + str(index), "expanded_value_definition",
                         match=match, group=2, value=parameter["name"])
                    if locations is not None:
                        locations[-1]["origin_path"] = function_path + "/params/" + str(index)
            continue
        if block is None or "term" in block:
            _reject("expected block header or function end", line=number)
        if match := _RETURN.fullmatch(line):
            block["term"] = {"op": "ret", "values": _names(match[1], number)}
            mark_names(block_path + "/term/values", match, 1)
        elif match := _JUMP.fullmatch(line):
            block["term"] = {"op": "jump", "target": match[1], "args": _names(match[2], number)}
            mark(block_path + "/term/target", "block_reference", match=match, group=1, value=match[1])
            mark_names(block_path + "/term/args", match, 2)
        elif match := _BRANCH.fullmatch(line):
            block["term"] = {"op": "branch", "cond": match[1],
                             "then": {"target": match[2], "args": _names(match[3], number)},
                             "else": {"target": match[4], "args": _names(match[5], number)}}
            mark(block_path + "/term/cond", "value_use", match=match, group=1, value=match[1])
            for arm, target_group, args_group in (("then", 2, 3), ("else", 4, 5)):
                mark(block_path + "/term/" + arm + "/target", "block_reference",
                     match=match, group=target_group, value=match[target_group])
                mark_names(block_path + "/term/" + arm + "/args", match, args_group)
        elif match := _TRAP.fullmatch(line):
            block["term"] = {"op": "trap", "code": match[1]}
        elif authoring and (match := _SHORT_CONST.fullmatch(line)):
            operations += 1
            if operations > MAX_OPERATIONS:
                _reject("operation inventory exceeds budget", line=number, limit=True)
            block["ops"].append({"op": "const", "args": [],
                "out": _parameters(match[1], number), "attrs": _attrs('{"value":' + match[2] + '}', number)})
            operation_path = block_path + "/ops/" + str(len(block["ops"]) - 1)
            mark(operation_path, "instruction", match=match)
            mark_parameters(operation_path + "/out", match, 1)
            mark(operation_path + "/attrs", "expanded_attributes", match=match, group=2)
        elif authoring and (match := _SHORT_CALL.fullmatch(line)):
            operations += 1
            if operations > MAX_OPERATIONS:
                _reject("operation inventory exceeds budget", line=number, limit=True)
            block["ops"].append({"op": "call", "args": _names(match[3], number),
                "out": [] if match[1].strip() == "_" else _parameters(match[1], number),
                "attrs": {"function": match[2]}})
            operation_path = block_path + "/ops/" + str(len(block["ops"]) - 1)
            mark(operation_path, "instruction", match=match)
            mark_parameters(operation_path + "/out", match, 1)
            mark_names(operation_path + "/args", match, 3)
            mark(operation_path + "/attrs", "expanded_attributes", match=match, group=2)
            mark(operation_path + "/attrs/function", "function_reference", match=match, group=2, value=match[2])
        elif match := _INSTRUCTION.fullmatch(line):
            operations += 1
            if operations > MAX_OPERATIONS:
                _reject("operation inventory exceeds budget", line=number, limit=True)
            block["ops"].append({"op": match[2], "args": _names(match[3], number),
                                 "out": [] if match[1].strip() == "_" else _parameters(match[1], number),
                                 "attrs": _attrs(match[4], number)})
            operation_path = block_path + "/ops/" + str(len(block["ops"]) - 1)
            mark(operation_path, "instruction", match=match)
            mark_parameters(operation_path + "/out", match, 1)
            mark_names(operation_path + "/args", match, 3)
            attrs = block["ops"][-1]["attrs"]
            if match[4] is not None and attrs:
                mark(operation_path + "/attrs", "attributes", match=match, group=4)
                if locations is not None and match[2] == "call" and type(attrs.get("function")) is str:
                    span = _json_member_string_span(match[4], "function")
                    if span is None:
                        _reject("admitted call has no function string span", line=number)
                    base = len(raw) - len(raw.lstrip(" \t")) + match.start(4)
                    mark(operation_path + "/attrs/function", "function_reference",
                         value=attrs["function"], start=base + span[0], end=base + span[1])
        else:
            _reject("expected typed instruction or explicit terminator", line=number)
        if "term" in block:
            mark(block_path + "/term", "terminator", match=match)
    if document is None:
        _reject("missing assembly header")
    if function is not None:
        _reject("unterminated function; explicit end required", line=len(lines))
    if authoring:
        _source(_render_assembly_document(document))
    return document


def _native_assembly_selection():
    if 'HEPTA_HIA_ASSEMBLY_CORE_MANIFEST' not in os.environ:
        from .hia_native_helpers import native_helpers_identity
        native_helpers_identity()
        return None
    from .hia_assembly_core_native import selected_frontend
    selected = selected_frontend()
    if (MAX_SOURCE_BYTES, MAX_LINES, MAX_LINE_BYTES, MAX_FUNCTIONS, MAX_BLOCKS,
            MAX_OPERATIONS, MAX_LIST_ITEMS, MAX_ATTRIBUTE_NODES, MAX_ATTRIBUTE_DEPTH) != (
            1048576, 16384, 16384, 256, 4096, 16384, 256, 2048, 16) or CORE_SCHEMAS != frozenset(
            'hepta.hia.program.v'+str(v) for v in (6, 7, 8, 9)):
        raise HIAAssemblyRejected('selected native assembly frontend has fixed syntax budgets',
                                  'E_HIA_ASSEMBLY_PROFILE')
    return selected


def _native_assembly_renderer_selection():
    if 'HEPTA_HIA_ASSEMBLY_RENDERER_MANIFEST' not in os.environ:
        from .hia_native_helpers import native_helpers_identity
        native_helpers_identity()
        return None
    from .hia_assembly_renderer_native import selected_renderer
    selected = selected_renderer()
    if MAX_SOURCE_BYTES != 1048576 or CORE_SCHEMAS != frozenset(
            'hepta.hia.program.v'+str(v) for v in (6, 7, 8, 9)):
        raise HIAAssemblyRejected('selected native renderer has a fixed representation profile',
                                  'E_HIA_ASSEMBLY_PROFILE', phase='representation')
    return selected


def _assemble_native(source, source_name, frontend):
    from .hia_diagnostics import bind_assembly_diagnostic
    from .hia_source_map import _source_name, source_map_document
    from .hia_assembly_source_positions import decode_positions
    source_name = _source_name(source_name)
    raw = None
    try:
        if type(source) not in (str, bytes):
            _reject('source must be UTF-8 text or bytes')
        try:
            raw = source.encode('utf-8') if type(source) is str else source
        except UnicodeError as exc:
            raise HIAAssemblyRejected('source is not valid UTF-8') from exc
        wire, records = frontend.render_with_positions(raw)
        locations = decode_positions(raw, records)
        checked = _admit_assembly_document(wire, raw, locations, source_name=source_name)
        if _native_assembly_selection() is not frontend:
            raise ValueError('native assembly owner changed during admission')
        return checked, source_map_document(raw, source_name, checked.sha256, locations)
    except HIAAssemblyRejected as exc:
        if getattr(exc, 'source_name', None) is None:
            bind_assembly_diagnostic(exc, raw, source_name)
        raise


def assemble_program(source: str | bytes, *, source_name="<memory>") -> VerifiedProgram:
    """Translate assembly and preserve the original parser/Core refusal location."""
    native = _native_assembly_selection()
    if native is not None:
        return _assemble_native(source, source_name, native)[0]
    from .hia_diagnostics import bind_assembly_diagnostic
    from .hia_source_map import _source_name
    source_name = _source_name(source_name)
    raw = None
    try:
        raw, _ = _source(source)
        document = _parse_assembly_document(raw)
        return _admit_assembly_document(document, raw, source_name=source_name)
    except HIAAssemblyRejected as exc:
        if getattr(exc, "source_name", None) is None:
            bind_assembly_diagnostic(exc, raw, source_name)
        raise


def _admit_assembly_document(document, source, locations=None, *, source_name="<memory>"):
    """The shared admission boundary for ordinary and source-mapped assembly."""
    try:
        return verify_program(document)
    except HIAProgramRejected as exc:
        from .hia_diagnostics import bind_assembly_diagnostic
        failure = HIAAssemblyRejected(str(exc).removeprefix(exc.code + ": "), exc.code,
                                      phase="core_verification")
        failure.location = exc.location
        failure.related_values = exc.related_values
        if locations is None and exc.location is not None:
            locations = []
            _parse_assembly_document(source, locations=locations)
        bind_assembly_diagnostic(failure, source, source_name, locations=locations)
        raise failure from exc


def _render_parameters(parameters):
    return ",".join(p["name"] + ":" + p["type"] for p in parameters)


def _render_assembly_document(data: dict) -> str:
    """Spell a construction document without claiming it is valid Core.

    The input remains owned by the caller and is only read. This helper grants
    no VerifiedProgram or execution authority and performs no admission. The
    public renderer below still fully verifies both the input and round trip.
    """
    lines = [f'{WIRE_HEADER} {data["schema"]} {data["module"]}']
    if "exports" in data:
        lines.append("exports(" + ",".join(data["exports"]) + ")")
    for function in data["functions"]:
        lines.append(f'fn {function["name"]}({_render_parameters(function["params"])}) -> '
                     f'({",".join(function["returns"])}) effects({",".join(function["effects"])}) '
                     f'entry({function["entry"]})')
        if "return_loans" in function:
            lines[-1] += " return_loans(" + json.dumps(function["return_loans"], separators=(",", ":")) + ")"
        for block in function["blocks"]:
            lines.append(f'block {block["id"]}({_render_parameters(block["params"])})')
            for instruction in block["ops"]:
                outputs = _render_parameters(instruction["out"]) or "_"
                text = f'  {outputs} = {instruction["op"]}({",".join(instruction["args"])})'
                if instruction["attrs"]:
                    text += " " + json.dumps(instruction["attrs"], sort_keys=True, separators=(",", ":"),
                                             ensure_ascii=False, allow_nan=False)
                lines.append(text)
            term = block["term"]
            if term["op"] == "ret":
                text = "ret(" + ",".join(term["values"]) + ")"
            elif term["op"] == "jump":
                text = f'jump {term["target"]}({",".join(term["args"])})'
            elif term["op"] == "branch":
                left, right = term["then"], term["else"]
                text = (f'branch {term["cond"]} {left["target"]}({",".join(left["args"])}) '
                        f'{right["target"]}({",".join(right["args"])})')
            else:
                text = "trap " + term["code"]
            lines.append("  " + text)
        lines.append("end")
    return "\n".join(lines) + "\n"


def render_assembly(document) -> str:
    """Canonical compact text whose exact primitive Core round trip is checked."""
    checked = verify_program(document)
    data = checked.as_dict()
    if checked.structured_bytes is not None or data["schema"] not in CORE_SCHEMAS:
        raise HIAAssemblyRejected("render requires explicit primitive v6/v7/v8/v9 Core; use the existing adapter first",
                                  "E_HIA_ASSEMBLY_PROFILE", phase="representation")
    native = _native_assembly_renderer_selection()
    if native is None:
        rendered = _render_assembly_document(data)
    else:
        rendered = native.render(checked.canonical_bytes).decode('utf-8')
    if assemble_program(rendered).canonical_bytes != checked.canonical_bytes:
        raise HIAAssemblyRejected("renderer changed canonical Core", "E_HIA_ASSEMBLY_ROUNDTRIP",
                                  phase="representation")
    if native is not None and _native_assembly_renderer_selection() is not native:
        raise ValueError('native assembly renderer changed during round-trip admission')
    return rendered


def assemble_program_with_map(source: str | bytes, *, source_name="<memory>"):
    """Return admitted Core and exact original spans, without changing Core."""
    native = _native_assembly_selection()
    if native is not None:
        return _assemble_native(source, source_name, native)
    from .hia_diagnostics import bind_assembly_diagnostic
    from .hia_source_map import _source_name, source_map_document
    source_name = _source_name(source_name)
    raw, locations = None, []
    try:
        raw, _ = _source(source)
        document = _parse_assembly_document(raw, locations=locations)
        checked = _admit_assembly_document(document, raw, locations, source_name=source_name)
    except HIAAssemblyRejected as exc:
        if getattr(exc, "source_name", None) is None:
            bind_assembly_diagnostic(exc, raw, source_name, locations=locations)
        raise
    return checked, source_map_document(raw, source_name, checked.sha256, locations)


def canonicalize_assembly(source: str | bytes, *, source_name="<memory>",
                          include_provenance=False) -> dict:
    """Format to v1 with exact Core identity and optional parser provenance."""
    if type(include_provenance) is not bool:
        raise TypeError("include_provenance must be a bool")
    if include_provenance:
        original, original_mapping = assemble_program_with_map(source, source_name=source_name)
    else:
        original = assemble_program(source, source_name=source_name)
    text = render_assembly(original)
    if include_provenance:
        migrated, canonical_mapping = assemble_program_with_map(text, source_name="<canonical>")
    else:
        migrated = assemble_program(text)
    if migrated.canonical_bytes != original.canonical_bytes:
        raise HIAAssemblyRejected("migration changed canonical Core", "E_HIA_ASSEMBLY_ROUNDTRIP")
    raw, _ = _source(source)
    result = {"schema": "hepta.hia.assembly-migration.v1", "source_header": declared_assembly_header(raw),
              "canonical_header": WIRE_HEADER, "source_sha256": sha256(raw).hexdigest(),
              "canonical_source_sha256": sha256(text.encode()).hexdigest(),
              "core_sha256": original.sha256, "core_schema": original.as_dict()["schema"],
              "canonical_core_bytes_equal": True, "implicit_core_version_upgrade": False,
              "source": text}
    if include_provenance:
        from .hia_source_map import _normalization_provenance_document
        try:
            result["normalization_provenance"] = _normalization_provenance_document(
                raw, text.encode("utf-8"), original, original_mapping, canonical_mapping,
                authoring=result["source_header"] == AUTHORING_HEADER)
        except ValueError as exc:
            raise HIAAssemblyRejected(str(exc), "E_HIA_ASSEMBLY_PROVENANCE",
                                      phase="representation") from exc
    return result


def diagnose_assembly(source: str | bytes, *, source_name="<memory>", include_source_map=False) -> dict:
    """Stable source diagnostic; accepted syntax/Core grants no native authority."""
    from .hia_diagnostics import assembly_rejection
    try:
        checked, mapping = assemble_program_with_map(source, source_name=source_name)
    except HIAProgramRejected as exc:
        return assembly_rejection(exc)
    result = {"schema": "hepta.hia.assembly-diagnostic.v1", "accepted": True,
              "deployment_authority": False, "safety_certificate": False,
              "native_artifact_created": False, "diagnostic": None,
              "source_sha256": mapping["source_sha256"], "source_bytes": mapping["source_bytes"],
              "core_sha256": checked.sha256, "core_schema": checked.as_dict()["schema"]}
    if include_source_map:
        result["source_map"] = mapping
    return result
