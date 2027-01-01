"""Data-only typed views over already returned graph fields and original byte ranges."""
import hashlib

from bank_retention_io import clock, need, raw

GRAPH = "h36_p256_full_graph_v1.contract."
INTERVAL = "finite_census_interval_v2.interval_fixed.Interval"
NODE_COLUMNS = ("index", "layer", "progress", "terminal_ticks", "wait_ticks",
                "edges", "terminal", "wait_fee")
ACTION_COLUMNS = ("label", "child", "fee_ticks", "fee", "raw_lower",
                  "raw_upper", "value", "child_version", "wait_slots")
VALUE_COLUMNS = ("index", "value", "actions", "selected", "policy_raw", "policy_version")


def kind(value):
    return type(value).__module__ + "." + type(value).__name__


def integer(value, bits=264):
    need(type(value) is int and value.bit_length() <= bits, "VIEW_INTEGER_DOMAIN")
    return value


def pair(value):
    if value is None:
        return None
    need(kind(value) == INTERVAL, "ORIGINAL_INTERVAL_TYPE")
    lo, hi = integer(value.lo), integer(value.hi)
    need(lo <= hi, "ORIGINAL_INTERVAL_ORDER")
    return [lo, hi]


def pair_bytes(value):
    p = pair(value)
    need(p is not None, "PAIR_REQUIRED")
    return p[0].to_bytes(33, "big", signed=True) + p[1].to_bytes(33, "big", signed=True)


def sequence(value, maximum):
    need(type(value) in (list, tuple) and len(value) <= maximum, "VIEW_AXIS_CAP")
    return value


class Views:
    """At most 16 bounded groups; no solver, owner, model, or Work is called."""
    def __init__(self, retainer):
        self.retainer = retainer
        self.objects, self.kept, self.byte_ranges = {}, [], {}
        self.groups, self.group_bytes = [], 0

    def remember(self, value, view):
        if id(value) in self.objects:
            return
        need(len(self.objects) < 200000, "VIEW_OBJECT_CAP")
        self.kept.append(value)
        self.objects[id(value)] = view

    def replacement(self, value):
        return self.objects.get(id(value))

    def byte_reference(self, data):
        key = (len(data), hashlib.sha256(data).hexdigest())
        old = self.byte_ranges.get(key)
        if old is None:
            return None
        need(old[0] == data, "POLICY_RANGE_HASH_COLLISION")
        return old[1]

    def group(self, label, document, cap):
        clock(self.retainer.deadline)
        data = raw(document)
        need(len(self.groups) < 16 and len(data) <= cap
             and self.group_bytes + len(data) <= 32 << 20, "VIEW_GROUP_BYTE_CAP")
        ref = self.retainer.add(label, data, provenance="new_retention_copy_of_existing_fields")
        self.group_bytes += len(data)
        self.groups.append({"label": label, "record": ref, "bytes": len(data)})
        return ref

    def record(self, value, ref, path):
        self.remember(value, {"representation": "explicit_typed_field_copy",
            "original_type": kind(value), "record": ref, "path_in_document": path})

    def axis(self, value, ref, path, count):
        self.remember(value, {"representation": "complete_existing_sequence",
            "original_type": kind(value), "record": ref,
            "path_in_document": path, "count": count})

    def nodes(self, axes, label):
        axes = [x for x in axes if x is not None]
        if not axes:
            return
        primary = sequence(axes[0], 2478)
        for axis in axes[1:]:
            sequence(axis, 2478)
            need(len(axis) == len(primary) and all(a is b for a, b in zip(axis, primary)),
                 "SAME_ORIGINAL_NODE_AXIS")
        rows, edges = [], 0
        for i, node in enumerate(primary):
            clock(self.retainer.deadline)
            need(kind(node) == GRAPH + "Node" and node.index == i, "NODE_POSITION_TYPE")
            progress = sequence(node.progress, 4)
            need(len(progress) == 4, "FOUR_PROGRESS_FIELDS")
            edge_rows = []
            for edge in sequence(node.edges, 4):
                need(kind(edge) == GRAPH + "Edge" and type(edge.action) is str
                     and edge.action.isascii() and len(edge.action) <= 64, "EDGE_TYPE")
                edge_rows.append([edge.action, integer(edge.child, 16),
                                  integer(edge.fee_ticks, 64), pair(edge.fee)])
                edges += 1
            need(edges <= 7844, "EDGE_AXIS_CAP")
            rows.append([i, integer(node.layer, 16), [integer(x, 16) for x in progress],
                integer(node.terminal_ticks, 64), integer(node.wait_ticks, 64),
                edge_rows, pair(node.terminal), pair(node.wait_fee)])
        ref = self.group(label, {"schema": "hepta.bank-retention.node-fields.v1",
            "node_columns": NODE_COLUMNS, "edge_columns": ("action", "child", "fee_ticks", "fee"),
            "interval_encoding": "exact integer endpoints; original Interval type",
            "progress_and_edge_axes_original_type": "tuple", "rows": rows,
            "is_original_scientific_serialization": False}, 8 << 20)
        for axis in axes:
            self.axis(axis, ref, ["rows"], len(primary))
        for i, node in enumerate(primary):
            self.record(node, ref, ["rows", i])
            self.axis(node.progress, ref, ["rows", i, 2], 4)
            self.axis(node.edges, ref, ["rows", i, 5], len(node.edges))
            for j, edge in enumerate(node.edges):
                self.record(edge, ref, ["rows", i, 5, j])
                if edge.fee is not None:
                    self.record(edge.fee, ref, ["rows", i, 5, j, 3])
            for field, offset in (("terminal", 6), ("wait_fee", 7)):
                if getattr(node, field) is not None:
                    self.record(getattr(node, field), ref, ["rows", i, offset])

    def pairs(self, values, original, label):
        sequence(values, 45848)
        pieces = []
        for value in values:
            clock(self.retainer.deadline)
            pieces.append(pair_bytes(value))
        generated = b"".join(pieces)
        need(len(generated) <= 3 << 20, "PAIR_WORD_CAP")
        if original is not None:
            need(type(original) is bytes and original == generated, "ORIGINAL_PAIR_BYTES_EXACT")
            data, provenance = original, "retained_original_bytes"
        else:
            data, provenance = generated, "new_retention_encoding_of_actual_interval_fields"
        ref = self.retainer.add(label, data, provenance=provenance)
        self.remember(values, {"representation": "fixed_stride_interval_words",
            "original_type": kind(values), "raw": ref, "offset": 0,
            "count": len(values), "stride": 66, "signed_endpoint_bytes": 33,
            "byte_order": "big", "element_type": INTERVAL,
            "original_bytes_were_available": original is not None})
        for i, value in enumerate(values):
            self.remember(value, {"representation": "fixed_stride_interval_words",
                "original_type": INTERVAL, "raw": ref, "offset": i * 66,
                "count": 1, "stride": 66, "signed_endpoint_bytes": 33, "byte_order": "big"})
        return ref, data

    def queries(self, local):
        values = local.get("query_values")
        if values is None:
            return
        original = None
        for row in local.get("originals", []):
            if type(row) in (list, tuple) and len(row) == 2 and row[0] == "query_bounds.bin":
                need(original is None, "ONE_QUERY_ORIGINAL")
                original = row[1]
        if original is None:
            original = local.get("query_raw_pending")
        ref, data = self.pairs(values, original, "view.query_bounds")
        prefix = local.get("query_encoding_prefix")
        if prefix is not None:
            sequence(prefix, 45848)
            need(len(prefix) <= len(values), "QUERY_ENCODING_PREFIX_LENGTH")
            for i, value in enumerate(prefix):
                clock(self.retainer.deadline)
                need(type(value) is bytes and len(value) == 66
                     and value == data[66*i:66*(i+1)], "QUERY_ENCODING_PREFIX_EXACT")
            self.remember(prefix, {"representation": "original_byte_sequence_in_one_container",
                "original_type": kind(prefix), "element_type": "builtins.bytes", "raw": ref,
                "offset": 0, "count": len(prefix), "stride": 66,
                "all_original_elements_compared_byte_for_byte": True})

    def policies(self, values, envelope):
        rows, present = [], []
        for i, value in enumerate(values):
            if value is not None:
                need(kind(value) == GRAPH + "NodeValue" and value.index == i,
                     "VALUE_POSITION_TYPE")
                policy = value.policy_raw
                need(type(policy) is bytes and 0 < len(policy) <= 512 and policy.isascii()
                     and hashlib.sha256(policy).hexdigest() == value.policy_version,
                     "ORIGINAL_POLICY_IDENTITY")
                present.append((i, value))
        original = envelope.get("numeric_words_raw")
        pending = envelope.get("compact_pending")
        if original is None and type(pending) is dict and pending.get("kind") == "numeric_words":
            original = pending.get("raw")
        if original is not None:
            need(type(original) is bytes and len(original) <= 4 << 20
                 and len(present) == len(values), "COMPLETE_NUMERIC_ORIGINAL")
            nodes = sequence(envelope["compiled_nodes"], 2478)
            need(len(nodes) == len(values), "NUMERIC_NODE_COUNT")
            offset = 0
            for i, value in present:
                clock(self.retainer.deadline)
                actions = sequence(value.actions, 5)
                policy = value.policy_raw
                end = offset + 167 + len(policy) + 198 * len(actions)
                need(end <= len(original)
                     and original[offset:offset+66] == pair_bytes(value.value)
                     and original[offset+66:offset+132] == pair_bytes(nodes[i].terminal)
                     and original[offset+132] == (255 if value.selected is None else value.selected)
                     and original[offset+133:offset+165] == bytes.fromhex(value.policy_version)
                     and int.from_bytes(original[offset+165:offset+167], "big") == len(policy)
                     and original[offset+167:offset+167+len(policy)] == policy,
                     "NUMERIC_NODE_RAW_EXACT")
                at = offset + 167 + len(policy)
                for action in actions:
                    words = b"".join(pair_bytes(getattr(action, name))
                                     for name in ("raw_lower", "raw_upper", "value"))
                    need(original[at:at+198] == words, "NUMERIC_ACTION_RAW_EXACT")
                    at += 198
                need(at == end, "NUMERIC_ROW_END")
                rows.append((i, offset + 167, policy))
                offset = end
            need(offset == len(original), "NUMERIC_EXACT_EOF")
            data, provenance = original, "original_numeric_words_with_exact_policy_ranges"
        else:
            pieces, offset = [], 0
            for i, value in present:
                rows.append((i, offset, value.policy_raw))
                pieces.append(value.policy_raw)
                offset += len(value.policy_raw)
            data, provenance = b"".join(pieces), "new_retention_concatenation_of_existing_policy_bytes"
            need(len(data) <= 2478 * 512, "POLICY_PREFIX_CONTAINER_CAP")
        ref = self.retainer.add("view.policy_container", data, provenance=provenance)
        for i, offset, policy in rows:
            need(data[offset:offset+len(policy)] == policy, "POLICY_RANGE_EXACT")
            digest = hashlib.sha256(policy).hexdigest()
            view = {"raw_ref": ref["raw_ref"], "offset": offset, "bytes": len(policy),
                    "sha256": digest, "container_sha256": ref["sha256"],
                    "provenance": provenance, "node_index": i}
            key = (len(policy), digest)
            old = self.byte_ranges.get(key)
            need(old is None or old[0] == policy, "POLICY_RANGE_COLLISION")
            self.byte_ranges[key] = (policy, view)
        return ref, provenance

    def numeric(self, local, envelope):
        values = local.get("values")
        if values is None:
            return
        sequence(values, 2478)
        policy_ref, provenance = self.policies(values, envelope)
        rows, action_count = [], 0
        for i, value in enumerate(values):
            clock(self.retainer.deadline)
            if value is None:
                rows.append(None)
                continue
            actions = []
            for action in sequence(value.actions, 5):
                need(kind(action) == GRAPH + "Action" and type(action.label) is str
                     and action.label.isascii() and len(action.label) <= 64, "ACTION_TYPE")
                child = None if action.child is None else integer(action.child, 16)
                version = action.child_version
                need(version is None or type(version) is str and len(version) == 64
                     and all(x in "0123456789abcdef" for x in version), "CHILD_VERSION")
                actions.append([action.label, child, integer(action.fee_ticks, 64),
                    pair(action.fee), pair(action.raw_lower), pair(action.raw_upper),
                    pair(action.value), version, integer(action.wait_slots, 16)])
                action_count += 1
            need(action_count <= 10259 and (value.selected is None
                 or type(value.selected) is int and 0 <= value.selected < len(actions)),
                 "VALUE_ACTION_AXIS")
            rows.append([i, pair(value.value), actions, value.selected,
                         self.byte_reference(value.policy_raw), value.policy_version])
        ref = self.group("view.numeric_fields", {"schema": "hepta.bank-retention.node-value-fields.v1",
            "node_value_columns": VALUE_COLUMNS, "action_columns": ACTION_COLUMNS,
            "interval_encoding": "exact integer endpoints; original Interval type",
            "actions_original_type": "tuple", "rows": rows, "policy_container": policy_ref,
            "policy_provenance": provenance, "is_original_scientific_serialization": False},
            16 << 20)
        self.axis(values, ref, ["rows"], len(values))
        provisional = local.get("numeric_provisional")
        if provisional is not None:
            sequence(provisional, 2478)
            need(len(provisional) == len(values) and all(a is b for a,b in zip(values, provisional)),
                 "SAME_NUMERIC_PROVISIONAL")
            self.axis(provisional, ref, ["rows"], len(values))
        for i, value in enumerate(values):
            if value is None:
                continue
            self.record(value, ref, ["rows", i])
            self.record(value.value, ref, ["rows", i, 1])
            self.axis(value.actions, ref, ["rows", i, 2], len(value.actions))
            for j, action in enumerate(value.actions):
                self.record(action, ref, ["rows", i, 2, j])
                for k, field in enumerate(("fee", "raw_lower", "raw_upper", "value"), 3):
                    self.record(getattr(action, field), ref, ["rows", i, 2, j, k])

    def compact(self, value):
        if type(value) is not dict or value.get("kind") not in ("numeric_words", "shared_fee_words"):
            return
        need(set(value) == {"kind","expected_bytes","valid_bytes","buffer","raw","current"},
             "DECLARED_COMPACT_PENDING_FIELDS")
        buffer = value["buffer"]
        expected, valid = value["expected_bytes"], value["valid_bytes"]
        need(type(expected) is int and type(valid) is int
             and 0 <= valid <= expected <= 4 << 20, "COMPACT_PREFIX_BOUNDS")
        if buffer is None:
            need(valid == 0 and value["raw"] is None, "UNALLOCATED_COMPACT_PREFIX")
            saved = None
        else:
            need(type(buffer) is bytearray and len(buffer) == expected, "ORIGINAL_COMPACT_BUFFER")
            prefix = bytes(memoryview(buffer)[:valid])
            saved = self.retainer.add("view.compact." + value["kind"] + ".valid_prefix", prefix,
                provenance="original_bytearray_valid_prefix_only")
        original = value["raw"]
        if original is not None:
            need(type(original) is bytes and buffer is not None
                 and valid == expected and original == prefix, "COMPACT_RAW_PREFIX_EXACT")
            original = self.retainer.add("view.compact." + value["kind"] + ".raw", original)
        current = value["current"]
        need(current is None or type(current) is int
             or type(current) is tuple and len(current) == 2
             and all(type(x) in (int,str) for x in current), "COMPACT_CURRENT_CURSOR")
        self.remember(value, {"representation":"complete_original_compact_pending",
            "original_type":"builtins.dict", "kind":value["kind"],"expected_bytes":expected,
            "valid_bytes":valid,"current":current,"raw":original,
            "buffer":None if buffer is None else {"original_type":"builtins.bytearray",
                "allocated_bytes":expected,"valid_prefix":saved,
                "unwritten_suffix_bytes":expected-valid,
                "unwritten_suffix_is_not_claimed_generated_output":True}})

    def prepare(self, trace, failure):
        bank = trace.get("bank_trace", {})
        envelope = trace.get("solve_trace", {}).get("envelope_trace", {})
        local = envelope.get("numeric_trace", {})
        table = trace.get("table_trace", {})
        tasks = (
            ("bank_nodes", lambda: self.nodes(
                [bank.get("topology_prefix"), bank.get("nodes")], "view.original_nodes")),
            ("compiled_nodes", lambda: self.nodes(
                [envelope.get("compiled_nodes")], "view.compiled_nodes")),
            ("query_words", lambda: self.queries(local)),
            ("numeric_fields", lambda: self.numeric(local, envelope)),
            ("fee_words", lambda: self.pairs(table["shared_fee_prefix"], table.get("fee_raw"),
                "view.shared_fee_words") if "shared_fee_prefix" in table else None),
            ("table_compact_prefix", lambda: self.compact(table.get("compact_pending"))),
            ("numeric_compact_prefix", lambda: self.compact(envelope.get("compact_pending"))))
        for label, operation in tasks:
            try:
                operation()
            except BaseException as error:
                failure.remember("typed_retention_" + label, error)
