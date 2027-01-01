"""Exact parser spans and observed object ranges, separate from Core bytes."""
from __future__ import annotations
from copy import deepcopy
from hashlib import sha256
import json


def _source_name(value):
    if type(value) is not str or not value or len(value) > 4096 or any(ord(c) < 32 for c in value):
        raise ValueError("source_name must be a nonempty bounded display name without controls")
    return value


def source_map_document(raw, source_name, core_sha256, locations):
    return {"schema": "hepta.hia.assembly-source-map.v1",
        "source_name": _source_name(source_name),
        "source_sha256": sha256(raw).hexdigest(), "source_bytes": len(raw),
        "core_sha256": core_sha256,
        "columns": "one-based Unicode code points; exclusive end",
        "byte_offsets": "zero-based UTF-8; exclusive end; original CRLF preserved",
        "nodes": deepcopy(locations), "mapping_grants_admission": False}


def locate_diagnostic(error, locations, source_name):
    """Use checker-provided structural context; never guess from error text."""
    context = getattr(error, "location", None)
    if not context:
        return {}
    function_locations = [row for row in locations if row.get("function") == context.get("function")]
    if "function_index" in context:
        function_path = "/functions/" + str(context["function_index"])
        function_locations = [row for row in function_locations
                              if row["path"] == function_path or row["path"].startswith(function_path + "/")]
    matching = function_locations
    if "block" in context:
        matching = [row for row in matching if row.get("block") == context["block"]]
    kind = context.get("kind")
    definition_prefix = None
    if kind == "duplicate_definition" and "definition_list" in context and "function_index" in context:
        definition_prefix = "/functions/" + str(context["function_index"]) + context["definition_list"] + "/"
        path = definition_prefix + str(context["definition_index"])
        candidates = [row for row in matching if row["kind"] == "value_definition" and row["path"] == path]
    elif kind == "duplicate_definition":
        # The checker stops at the first repeated SSA definition. A later
        # third definition must not move that refusal forward in the source.
        # Function parameters describe the entry signature, not an additional
        # block definition; (*) does introduce the corresponding block values.
        # Use structural function paths so a repeated function spelling cannot
        # join two independent definition inventories.
        seen_functions, candidates = set(), []
        for row in function_locations:
            if (row["kind"] not in {"value_definition", "expanded_value_definition"}
                    or row.get("function") != context.get("function")
                    or row.get("value") != context.get("value")):
                continue
            function_path, separator, _ = row["path"].partition("/blocks/")
            if not separator:
                continue
            if function_path in seen_functions and row.get("block") == context.get("block"):
                candidates = [row]
                break
            seen_functions.add(function_path)
    elif kind == "instruction":
        suffix = "/ops/" + str(context["operation"])
        candidates = [row for row in matching if row["kind"] == kind and row["path"].endswith(suffix)]
    elif kind == "duplicate_function":
        candidates = [row for row in matching if row["kind"] == "function"]
    elif kind == "duplicate_block" and "function_index" in context:
        path = "/functions/" + str(context["function_index"]) + "/blocks/" + str(context["block_index"])
        candidates = [row for row in matching if row["kind"] == "block" and row["path"] == path]
    else:
        candidates = [row for row in matching if row["kind"] == kind]
    if not candidates:
        return {"core_location": deepcopy(context)}
    primary = candidates[0]
    related_names = set(getattr(error, "related_values", ()))
    related_locations = function_locations
    related_kinds = {"value_definition"}
    if kind == "duplicate_definition" and definition_prefix is None:
        function_path = primary["path"].split("/blocks/", 1)[0] + "/"
        related_locations = [row for row in locations[:locations.index(primary)]
                             if row["path"].startswith(function_path)]
        related_kinds.add("expanded_value_definition")
    related = [deepcopy(row) for row in related_locations
               if row["kind"] in related_kinds and row.get("value") in related_names
               and row.get("function") == context.get("function") and row != primary]
    if definition_prefix is not None:
        previous_path = definition_prefix + str(context["previous_definition_index"])
        related = [deepcopy(row) for row in function_locations
                   if row["kind"] == "value_definition" and row["path"] == previous_path]
    elif kind == "duplicate_function":
        previous_path = "/functions/" + str(context["previous_function_index"])
        related = [deepcopy(row) for row in locations
                   if row["kind"] == "function" and row["path"] == previous_path
                   and row.get("function") == context.get("function")]
    elif kind == "duplicate_block" and "function_index" in context:
        previous_path = "/functions/" + str(context["function_index"]) + "/blocks/" + str(context["previous_block_index"])
        related = [deepcopy(row) for row in function_locations
                   if row["kind"] == "block" and row["path"] == previous_path]
    return {"source_name": _source_name(source_name), "line": primary["line"],
            "column": primary["column"], "span": deepcopy(primary),
            "related": related, "core_location": deepcopy(context)}


def publish_source_map(store, mapping):
    """Publish all spans with the complete JSON page inside its byte budget."""
    pages, nodes = [], []
    limit = 256 * 1024

    def document(rows):
        return {"schema": "hepta.hia.assembly-source-map-page.v1",
                "source_sha256": mapping["source_sha256"],
                "core_sha256": mapping["core_sha256"], "nodes": rows}

    def wire_size(value):
        # Source positions contain only JSON strings, integers and booleans.
        # This is the same compact UTF-8 representation as AgentStore.json.
        return len(json.dumps(value, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":"), allow_nan=False).encode())

    overhead = wire_size(document([]))
    size = overhead

    def publish(rows):
        page = document(rows)
        if wire_size(page) > limit:
            raise ValueError("source-map page exceeds its bounded artifact size")
        return store.json(page, "source-map")

    for row in mapping["nodes"]:
        width = wire_size(row)
        if overhead + width > limit:
            raise ValueError("source-map row exceeds the bounded artifact page")
        if nodes and size + 1 + width > limit:
            pages.append(publish(nodes))
            nodes, size = [], overhead
        size += width + bool(nodes)
        nodes.append(row)
    if nodes:
        pages.append(publish(nodes))
    index = {key: deepcopy(value) for key, value in mapping.items() if key != "nodes"}
    index.update(schema="hepta.hia.assembly-source-map-index.v1", pages=pages,
                 node_count=len(mapping["nodes"]), complete=True)
    if wire_size(index) > limit:
        raise ValueError("source-map index exceeds its bounded artifact size")
    return store.json(index, "source-map")


def _normalization_node_inventory(document):
    """Semantic paths for the parser's spans; this constructs no positions."""
    expected, origins, expanded_attributes = {}, {}, set()

    def add(path, kind, context=None, value=None):
        row = {"path": path, "kind": kind, **(context or {})}
        if value is not None:
            row["value"] = value
        expected[path] = row

    def names(path, values, context, kind="value_use"):
        for index, value in enumerate(values):
            add(path + "/" + str(index), kind, context, value)

    add("/module", "module", value=document["module"])
    if "exports" in document:
        add("/exports", "exports")
    for function_index, function in enumerate(document["functions"]):
        function_path = "/functions/" + str(function_index)
        context = {"function": function["name"]}
        add(function_path, "function", context)
        names(function_path + "/params", [p["name"] for p in function["params"]],
              context, "value_definition")
        if "return_loans" in function:
            names(function_path + "/return_loans", function["return_loans"],
                  context, "returned_loan_origin")
        for block_index, block in enumerate(function["blocks"]):
            block_path = function_path + "/blocks/" + str(block_index)
            context = {"function": function["name"], "block": block["id"]}
            add(block_path, "block", context)
            names(block_path + "/params", [p["name"] for p in block["params"]],
                  context, "value_definition")
            if block["id"] == function["entry"]:
                for index, parameter in enumerate(block["params"]):
                    if (index < len(function["params"])
                            and parameter == function["params"][index]):
                        origins[block_path + "/params/" + str(index)] = (
                            function_path + "/params/" + str(index))
            for operation_index, operation in enumerate(block["ops"]):
                path = block_path + "/ops/" + str(operation_index)
                add(path, "instruction", context)
                names(path + "/out", [p["name"] for p in operation["out"]],
                      context, "value_definition")
                names(path + "/args", operation["args"], context)
                if operation["attrs"]:
                    add(path + "/attrs", "attributes", context)
                    if ((operation["op"] == "const"
                         and set(operation["attrs"]) == {"value"})
                            or (operation["op"] == "call"
                                and set(operation["attrs"]) == {"function"})):
                        expanded_attributes.add(path + "/attrs")
                if (operation["op"] == "call"
                        and type(operation["attrs"].get("function")) is str):
                    add(path + "/attrs/function", "function_reference", context,
                        operation["attrs"]["function"])
            path, term = block_path + "/term", block["term"]
            if term["op"] == "ret":
                names(path + "/values", term["values"], context)
            elif term["op"] == "jump":
                add(path + "/target", "block_reference", context, term["target"])
                names(path + "/args", term["args"], context)
            elif term["op"] == "branch":
                add(path + "/cond", "value_use", context, term["cond"])
                for arm in ("then", "else"):
                    add(path + "/" + arm + "/target", "block_reference", context,
                        term[arm]["target"])
                    names(path + "/" + arm + "/args", term[arm]["args"], context)
            add(path, "terminator", context)
    return expected, origins, expanded_attributes


def _normalization_parser_index(raw, mapping, core_sha256, expected, origins,
                                expanded_attributes, *, authoring):
    """Check complete parser-node identities and their original UTF-8 bounds."""
    fields = {"schema", "source_name", "source_sha256", "source_bytes",
              "core_sha256", "columns", "byte_offsets", "nodes",
              "mapping_grants_admission"}
    if (type(raw) is not bytes or type(mapping) is not dict or set(mapping) != fields
            or mapping["schema"] != "hepta.hia.assembly-source-map.v1"
            or mapping["source_sha256"] != sha256(raw).hexdigest()
            or type(mapping["source_bytes"]) is not int
            or mapping["source_bytes"] != len(raw)
            or mapping["core_sha256"] != core_sha256
            or mapping["mapping_grants_admission"] is not False
            or mapping["columns"] != "one-based Unicode code points; exclusive end"
            or mapping["byte_offsets"] != "zero-based UTF-8; exclusive end; original CRLF preserved"
            or type(mapping["nodes"]) is not list):
        raise ValueError("normalization parser map source/Core binding differs")
    _source_name(mapping["source_name"])
    lines, offsets, offset = raw.decode("utf-8").split("\n"), [], 0
    for line in lines:
        offsets.append(offset)
        offset += len(line.encode("utf-8")) + 1
    positions = {"line", "column", "end_line", "end_column", "byte_start", "byte_end"}
    rows = {}
    for row in mapping["nodes"]:
        if type(row) is not dict or type(row.get("path")) is not str:
            raise ValueError("normalization parser node is malformed")
        path = row["path"]
        if path in rows or path not in expected:
            raise ValueError("normalization parser path is duplicate or unexpected")
        semantic = expected[path]
        kind, extras = row.get("kind"), set()
        if kind == "expanded_value_definition":
            if not authoring or path not in origins or row.get("origin_path") != origins[path]:
                raise ValueError("normalization expanded formal origin differs")
            kind, extras = "value_definition", {"origin_path"}
        elif kind == "expanded_attributes":
            if not authoring or path not in expanded_attributes:
                raise ValueError("normalization attribute expansion differs")
            kind = "attributes"
        if (kind != semantic["kind"] or set(row) != set(semantic) | positions | extras
                or any(row[key] != value for key, value in semantic.items() if key != "kind")):
            raise ValueError("normalization parser node semantic identity differs")
        if any(type(row[key]) is not int for key in positions):
            raise ValueError("normalization parser span requires integer positions")
        number, begin, end = row["line"], row["column"] - 1, row["end_column"] - 1
        if number < 1 or number > len(lines) or row["end_line"] != number:
            raise ValueError("normalization parser line differs")
        line = lines[number - 1].removesuffix("\r")
        if not 0 <= begin < end <= len(line):
            raise ValueError("normalization parser columns differ")
        if (row["byte_start"] != offsets[number - 1] + len(line[:begin].encode("utf-8"))
                or row["byte_end"] != offsets[number - 1] + len(line[:end].encode("utf-8"))):
            raise ValueError("normalization parser UTF-8 byte positions differ")
        rows[path] = row
    if rows.keys() != expected.keys():
        raise ValueError("normalization parser is missing an admitted Core path")
    return rows


def _normalization_provenance_document(raw, canonical_raw, checked,
                                       source_mapping, canonical_mapping, *, authoring):
    """Join actual admitted parser maps; retained data grants no Core authority.

    Callers obtain both maps from assemble_program_with_map and compare both
    admitted Core byte strings before reaching this construction helper. This
    function checks their complete semantic node inventories and byte bounds;
    it never recovers positions by searching for a repeated value spelling.
    """
    expected, origins, expanded_attributes = _normalization_node_inventory(checked.as_dict())
    original = _normalization_parser_index(
        raw, source_mapping, checked.sha256, expected, origins, expanded_attributes,
        authoring=authoring)
    canonical = _normalization_parser_index(
        canonical_raw, canonical_mapping, checked.sha256, expected, origins,
        expanded_attributes, authoring=False)
    nodes = []
    for path, row in original.items():
        pair = {"path": path, "kind": expected[path]["kind"],
                "source": deepcopy(row), "canonical": deepcopy(canonical[path])}
        if row["kind"] == "expanded_value_definition":
            pair["source_origin"] = deepcopy(original[row["origin_path"]])
        nodes.append(pair)

    def digest(value):
        return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()

    return {"schema": "hepta.hia.assembly-normalization-provenance.v1",
            "source_name": source_mapping["source_name"],
            "canonical_source_name": canonical_mapping["source_name"],
            "source_sha256": source_mapping["source_sha256"], "source_bytes": len(raw),
            "canonical_source_sha256": canonical_mapping["source_sha256"],
            "canonical_source_bytes": len(canonical_raw), "core_sha256": checked.sha256,
            "source_map_sha256": digest(source_mapping),
            "canonical_source_map_sha256": digest(canonical_mapping),
            "columns": source_mapping["columns"], "byte_offsets": source_mapping["byte_offsets"],
            "basis": "exact structural paths from original and canonical parser maps",
            "nodes": nodes, "node_count": len(nodes), "complete": True,
            "mapping_grants_admission": False}


class MachineSourceMapRejected(ValueError):
    """Actual source/emission/object observations cannot be joined exactly."""


def _machine_json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _machine_elf_text(object_bytes, text_bytes):
    """Read the actual ET_REL section table; never assume a text file offset."""
    import struct
    from .object_structure import qualified_object

    def require(condition, message):
        if not condition:
            raise MachineSourceMapRejected(message)

    require(type(object_bytes) is bytes and type(text_bytes) is bytes
            and qualified_object(object_bytes, "ELF64", 62),
            "machine source map requires a bounded x86-64 ELF64 ET_REL object")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", object_bytes)
    require(header[1:4] == (1, 62, 1) and header[4:6] == (0, 0)
            and header[7:12] == (0, 64, 0, 0, 64),
            "machine source map ELF header differs from the direct object profile")
    shoff, count, strings_index = header[6], header[12], header[13]
    require(0 < strings_index < count, "machine source map ELF section-name table is absent")
    sections = [struct.unpack_from("<IIQQQQIIQQ", object_bytes, shoff + 64 * i)
                for i in range(count)]
    require(sections[0] == (0,) * 10, "machine source map ELF null section differs")
    strings_row = sections[strings_index]
    require(strings_row[1] == 3 and strings_row[4] >= 64
            and strings_row[5] <= len(object_bytes) - strings_row[4],
            "machine source map ELF section-name table is invalid")
    strings = object_bytes[strings_row[4]:strings_row[4] + strings_row[5]]
    names = []
    occupied = [(0, 64), (shoff, shoff + count * 64)]
    for index, row in enumerate(sections):
        at = row[0]
        require(at < len(strings), "machine source map ELF section name is out of bounds")
        end = strings.find(b"\0", at)
        require(end >= at, "machine source map ELF section name is unterminated")
        try:
            name = strings[at:end].decode("ascii")
        except UnicodeError as exc:
            raise MachineSourceMapRejected("machine source map ELF section name is not ASCII") from exc
        names.append(name)
        if index and row[5]:
            require(row[1] != 8 and row[4] >= 64 and row[5] <= len(object_bytes) - row[4],
                    "machine source map ELF section does not name actual file bytes")
            occupied.append((row[4], row[4] + row[5]))
    require(len(names) == len(set(names))
            and set(names) == {"", ".text", ".rela.text", ".symtab", ".strtab",
                              ".shstrtab", ".note.GNU-stack"},
            "machine source map ELF section inventory differs from the direct profile")
    occupied.sort()
    require(all(left[1] <= right[0] for left, right in zip(occupied, occupied[1:])),
            "machine source map ELF section/header file ranges overlap")
    text_index = names.index(".text")
    text = sections[text_index]
    require(text[1:4] == (1, 6, 0) and text[8] in {16, 32, 64}
            and text[4] % text[8] == 0 and text[5] == len(text_bytes)
            and text_bytes and object_bytes[text[4]:text[4] + text[5]] == text_bytes,
            "machine source map actual ELF text bytes differ from final emission")
    require(all(i == text_index or not (row[2] & 4) for i, row in enumerate(sections)),
            "machine source map object has another executable section")
    rela = sections[names.index(".rela.text")]
    require(rela[1] == 4 and rela[7] == text_index
            and rela[6] == names.index(".symtab") and rela[9] == 24 and rela[5] % 24 == 0,
            "machine source map relocation section differs")
    relocations = []
    for offset in range(rela[4], rela[4] + rela[5], 24):
        position, info, addend = struct.unpack_from("<QQq", object_bytes, offset)
        require(1 <= position <= len(text_bytes) - 4 and info & 0xffffffff == 4
                and addend == -4 and text_bytes[position - 1] == 0xe8
                and text_bytes[position:position + 4] == b"\0" * 4,
                "machine source map relocation does not name an actual PLT32 placeholder")
        relocations.append({"section_offset": position, "type": 4, "addend": addend})
    require(all(right["section_offset"] - left["section_offset"] >= 5
                for left, right in zip(relocations, relocations[1:])),
            "machine source map relocation slots overlap or are unordered")
    return {"index": text_index, "name": ".text", "file_offset": text[4],
            "bytes": text[5], "alignment": text[8], "relocations": relocations}


class _MachineSourceCapture:
    """One emitter's structural identities and real operation-call byte spans.

    Temporary derived Function classes belong only to this capture. No global
    class, selected native owner, lowering method or encoder is replaced.
    """

    def __init__(self, checked, normalization):
        if checked.structured_bytes is not None:
            raise MachineSourceMapRejected("composite elaboration has no admitted source-origin map")
        if (type(normalization) is not dict
                or normalization.get("schema") != "hepta.hia.assembly-normalization-provenance.v1"
                or normalization.get("core_sha256") != checked.sha256
                or normalization.get("complete") is not True
                or normalization.get("mapping_grants_admission") is not False):
            raise MachineSourceMapRejected("machine source map normalization/Core binding differs")
        self.checked = checked
        self.normalization = deepcopy(normalization)
        self.core_wire = _machine_json_bytes(checked.as_dict())
        self.pairs = {}
        for pair in self.normalization["nodes"]:
            path = pair.get("path")
            if path in self.pairs:
                raise MachineSourceMapRejected("machine source map normalization path is duplicate")
            self.pairs[path] = pair
        self.emitter = self.code = None
        self.expected = {}
        self.paths = []
        self.records = []
        self.seen = set()
        self.classes = {}
        self.pending = self.failed = self.active = self.closed = False
        self.final = None

    def bind(self, checked, emitter):
        if (self.closed or self.active or self.emitter is not None
                or checked.canonical_bytes != self.checked.canonical_bytes
                or _machine_json_bytes(emitter.document) != self.core_wire
                or getattr(emitter, "_source_map_capture", None) is not None
                or type(emitter.c.data) not in (bytes, bytearray) or len(emitter.c.data)):
            raise MachineSourceMapRejected("machine source map cannot bind this emitter instance")
        expected, paths = {}, []
        for fi, function in enumerate(emitter.document["functions"]):
            for bi, block in enumerate(function["blocks"]):
                for oi, operation in enumerate(block["ops"]):
                    path = f"/functions/{fi}/blocks/{bi}/ops/{oi}"
                    pair = self.pairs.get(path)
                    if (id(operation) in expected or pair is None or pair.get("kind") != "instruction"
                            or pair["source"].get("path") != path
                            or pair["canonical"].get("path") != path
                            or pair["source"].get("kind") != "instruction"
                            or pair["canonical"].get("kind") != "instruction"):
                        raise MachineSourceMapRejected("machine source map operation lacks an exact parser path")
                    expected[id(operation)] = (operation, function, fi, path)
                    paths.append(path)
        if set(paths) != {path for path, pair in self.pairs.items() if pair.get("kind") == "instruction"}:
            raise MachineSourceMapRejected("machine source map parser/emitter operation inventories differ")
        self.expected, self.paths = expected, paths
        self.emitter, self.code, self.active = emitter, emitter.c, True
        emitter._source_map_capture = self

    def function_class(self, base):
        if not self.active or self.closed:
            raise MachineSourceMapRejected("machine source capture is not active")
        previous = self.classes.get(base)
        if previous is not None:
            return previous
        capture = self

        class ObservedFunction(base):
            def operation(self, instruction):
                return capture.operation(self, instruction, super().operation)

        self.classes[base] = ObservedFunction
        return ObservedFunction

    def operation(self, function, instruction, invoke):
        expected = self.expected.get(id(instruction))
        if (not self.active or self.closed or self.failed or self.pending
                or expected is None or expected[0] is not instruction
                or expected[1] is not function.fn or expected[2] != function.index
                or function.parent is not self.emitter or function.c is not self.code
                or expected[3] in self.seen):
            self.failed = True
            raise MachineSourceMapRejected("machine source operation identity is missing, duplicate or foreign")
        self.pending = True
        try:
            data = self.code.data
            if type(data) not in (bytes, bytearray):
                raise MachineSourceMapRejected("machine source cursor is not backed by actual bytes")
            begin = len(data)
            if self.records and begin < self.records[-1]["end"]:
                raise MachineSourceMapRejected("machine source emission moved an earlier cursor")
            result = invoke(instruction)
            data = self.code.data
            if type(data) not in (bytes, bytearray) or not begin <= len(data) <= 16 * 1024 * 1024:
                raise MachineSourceMapRejected("machine source emission cursor or extent differs")
            end = len(data)
            self.records.append({"path": expected[3], "begin": begin, "end": end,
                                 "emitted": bytes(data[begin:end])})
            self.seen.add(expected[3])
            return result
        except BaseException:
            self.failed = True
            raise
        finally:
            self.pending = False

    def capture_finalization(self, emitter, text_bytes, object_bytes):
        if (not self.active or self.failed or self.pending or emitter is not self.emitter
                or emitter.c is not self.code or self.seen != set(self.paths)
                or _machine_json_bytes(emitter.document) != self.core_wire):
            raise MachineSourceMapRejected("machine source emission is incomplete or its Core changed")
        if type(self.code.data) not in (bytes, bytearray):
            raise MachineSourceMapRejected("machine source final cursor is not backed by bytes")
        raw = bytes(self.code.data)
        if type(text_bytes) is not bytes or len(raw) != len(text_bytes):
            raise MachineSourceMapRejected("machine source finalization changed the emission extent")
        if len(self.records) != len(self.paths) or {r["path"] for r in self.records} != set(self.paths):
            raise MachineSourceMapRejected("machine source observed path inventory differs")
        previous_end = 0
        for row in self.records:
            if (type(row["begin"]) is not int or type(row["end"]) is not int
                    or not previous_end <= row["begin"] <= row["end"] <= len(raw)
                    or raw[row["begin"]:row["end"]] != row["emitted"]):
                raise MachineSourceMapRejected("machine source recorded bytes moved or changed")
            previous_end = row["end"]
        labels, fixups = self.code.labels, self.code.fixups
        if (type(labels) is not dict or type(fixups) is not list
                or any(type(name) is not str or type(at) is not int
                       or not 0 <= at <= len(raw) for name, at in labels.items())):
            raise MachineSourceMapRejected("machine source final label inventory differs")
        resolved, previous_fixup_end, observed_fixups = bytearray(raw), 0, []
        for row in fixups:
            if type(row) not in (tuple, list) or len(row) != 2:
                raise MachineSourceMapRejected("machine source rel32 fixup framing differs")
            offset, target = row
            if (type(offset) is not int or not 1 <= offset <= len(raw) - 4
                    or type(target) is not str or target not in labels
                    or raw[offset:offset + 4] != b"\0" * 4
                    or not (raw[offset - 1] == 0xe9
                            or (offset >= 2 and raw[offset - 2] == 0x0f
                                and 0x80 <= raw[offset - 1] <= 0x8f))
                    or offset < previous_fixup_end):
                raise MachineSourceMapRejected("machine source rel32 fixup does not name a unique branch slot")
            displacement = labels[target] - (offset + 4)
            if not -(1 << 31) <= displacement < 1 << 31:
                raise MachineSourceMapRejected("machine source rel32 displacement is out of bounds")
            previous_fixup_end = offset + 4
            resolved[offset:offset + 4] = displacement.to_bytes(4, "little", signed=True)
            observed_fixups.append({"section_offset_start": offset, "section_offset_end": offset + 4,
                                    "target_section_offset": labels[target],
                                    "encoded_displacement": displacement})
        if bytes(resolved) != text_bytes:
            raise MachineSourceMapRejected("machine source final bytes changed outside the actual rel32 fixup slots")
        section = _machine_elf_text(object_bytes, text_bytes)
        relocations = self.code.relocations
        if (type(relocations) is not list
                or any(type(row) is not dict or set(row) != {"offset", "symbol", "type", "addend"}
                       or type(row["symbol"]) is not str
                       or any(type(row[key]) is not int for key in ("offset", "type", "addend"))
                       for row in relocations)):
            raise MachineSourceMapRejected("machine source observed relocation framing differs")
        actual_relocations = sorted((row["offset"], row["type"], row["addend"])
                                    for row in relocations)
        if actual_relocations != [(row["section_offset"], row["type"], row["addend"])
                                  for row in section["relocations"]]:
            raise MachineSourceMapRejected("machine source actual ELF relocation inventory differs")
        self.final = {"object_bytes": object_bytes, "text_bytes": text_bytes, "section": section,
                      "fixups": observed_fixups,
                      "label_table_sha256": sha256(_machine_json_bytes(labels)).hexdigest()}

    def detach(self, emitter):
        if getattr(emitter, "_source_map_capture", None) is self:
            del emitter._source_map_capture
        self.active = False

    def document(self, image):
        final = self.final
        if (self.closed or self.active or self.failed or final is None
                or image.object_bytes != final["object_bytes"] or image.text_bytes != final["text_bytes"]
                or image.sha256 != sha256(final["object_bytes"]).hexdigest()
                or image.core_sha256 != self.checked.sha256
                or image.target != "x86_64-unknown-linux-gnu"):
            raise MachineSourceMapRejected("machine source final image identity differs")
        section = final["section"]
        observed = {row["path"]: row for row in self.records}
        nodes = []
        for path in self.paths:
            row, pair = observed[path], self.pairs[path]
            locations = []
            if row["begin"] != row["end"]:
                locations.append({
                    "domain": "elf64-et-rel-text-section-and-object-file",
                    "section_index": section["index"], "section_name": ".text",
                    "section_offset_start": row["begin"], "section_offset_end": row["end"],
                    "object_file_offset_start": section["file_offset"] + row["begin"],
                    "object_file_offset_end": section["file_offset"] + row["end"],
                    "bytes_sha256": sha256(final["text_bytes"][row["begin"]:row["end"]]).hexdigest()})
            nodes.append({"path": path, "kind": "instruction",
                          "source": deepcopy(pair["source"]), "canonical": deepcopy(pair["canonical"]),
                          "status": "mapped" if locations else "no_code", "locations": locations})
        normalization = self.normalization
        return {"schema": "hepta.hia.assembly-object-source-map.v1",
                "source_name": normalization["source_name"],
                "source_sha256": normalization["source_sha256"],
                "canonical_source_sha256": normalization["canonical_source_sha256"],
                "source_map_sha256": normalization["source_map_sha256"],
                "canonical_source_map_sha256": normalization["canonical_source_map_sha256"],
                "normalization_provenance_sha256": sha256(_machine_json_bytes(normalization)).hexdigest(),
                "core_sha256": image.core_sha256, "input_sha256": image.input_sha256,
                "object_sha256": image.sha256, "object_bytes": len(image.object_bytes),
                "machine_text_sha256": sha256(image.text_bytes).hexdigest(),
                "machine_text_bytes": len(image.text_bytes),
                "implementation_sha256": image.implementation_sha256,
                "machine_plan_sha256": image.machine_plan_sha256,
                "target": image.target, "profile": image.profile,
                "object_kind": "ELF64 ET_REL", "text_section": deepcopy(section),
                "offsets": "zero-based; start inclusive and end exclusive",
                "basis": "same-invocation operation identities and byte cursors, final rel32 patch checks, actual ELF sections",
                "rel32_fixups": deepcopy(final["fixups"]),
                "label_table_sha256": final["label_table_sha256"],
                "emission_order": [row["path"] for row in self.records],
                "nodes": nodes, "node_count": len(nodes), "operation_inventory_complete": True,
                "unmapped": ["function prologues", "terminators", "alignment padding",
                             "ABI wrappers", "trap stubs", "non-instruction source tokens"],
                "unsupported": ["composite source origins", "module source origins",
                                "shared-library offsets", "virtual addresses", "loaded addresses"],
                "columns": normalization["columns"], "byte_offsets": normalization["byte_offsets"],
                "all_machine_bytes_mapped": False, "relocations_resolved": False,
                "mapping_grants_admission": False, "backend_refinement_proved": False}

    def close(self):
        if self.emitter is not None:
            self.detach(self.emitter)
        self.closed = True
        self.classes.clear()
        self.expected.clear()
        self.emitter = self.code = None
