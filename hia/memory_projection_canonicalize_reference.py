"""Independent complete row oracle for the d5c767 canonical adapter.

This is finite component evidence. The frozen Rust calculation and downstream
generation validator remain the consumer oracle for full Rust comparisons.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import struct

NODE_TEXT = ("node_id", "canonical_entity_id", "entity_type", "label", "memory_id", "source_id")
EDGE_TEXT = ("edge_id", "canonical_relation_id", "from_node_id", "to_node_id", "relation", "memory_id", "source_id")
MIN_I64 = -(1 << 63)


@dataclass(frozen=True)
class Node:
    node_id: str = "occ:a"
    canonical_entity_id: str = "entity:a"
    entity_type: str = "kind"
    label: str = "label"
    valid_from: int = 0
    valid_to: int | None = None
    memory_id: str = "memory:a"
    memory_revision: int = 1
    source_id: str = "source:a"
    source_revision: int = 1


@dataclass(frozen=True)
class Edge:
    edge_id: str = "edge:a"
    canonical_relation_id: str = "relation:a"
    from_node_id: str = "occ:a"
    to_node_id: str = "occ:b"
    relation: str = "contains"
    valid_from: int = 0
    valid_to: int | None = None
    memory_id: str = "memory:a"
    memory_revision: int = 1
    source_id: str = "source:a"
    source_revision: int = 1


def node_pair():
    return [Node(), Node(node_id="occ:b", canonical_entity_id="entity:b", label="second")]


def source_bytes(nodes, edges):
    edge_table = 64 + 144 * len(nodes)
    payload = edge_table + 160 * len(edges)
    raw = bytearray(payload)
    for rows, names, table, stride, number_offset in (
        (nodes, NODE_TEXT, 64, 144, 96),
        (edges, EDGE_TEXT, edge_table, 160, 112),
    ):
        for index, row in enumerate(rows):
            start = table + stride * index
            for field, name in enumerate(names):
                value = getattr(row, name).encode()
                struct.pack_into("<QQ", raw, start + 16 * field, len(raw), len(value))
                raw.extend(value)
            struct.pack_into("<qQqqqQ", raw, start + number_offset,
                             row.valid_from, int(row.valid_to is not None),
                             0 if row.valid_to is None else row.valid_to,
                             row.memory_revision, row.source_revision, 0)
    struct.pack_into("<8Q", raw, 0, 1, len(nodes), len(edges), 64, edge_table, payload, len(raw), 0)
    return bytes(raw)


def workspace_size(nodes, edges):
    return 640 + 184 * (len(nodes) + len(edges))


def framed(domain, *parts):
    h = hashlib.sha256()
    for part in (domain, *parts):
        h.update(struct.pack(">Q", len(part)))
        h.update(part)
    return h.digest()


def signed(value):
    return struct.pack(">q", value)


def stable_error(value):
    raw = value.encode()
    if not raw:
        return 1
    if len(raw) > 128:
        return 2
    if b"\0" in raw:
        return 3
    if any(not (48 <= b <= 57 or 65 <= b <= 90 or 97 <= b <= 122 or b in b"._-:") for b in raw):
        return 4
    return 0


def validity(row):
    return framed(b"hepta:cognitive:kg-validity:v1", signed(row.valid_from),
                  signed(MIN_I64 if row.valid_to is None else row.valid_to))


def node_digests(node):
    fact = framed(b"hepta:cognitive:kg-node-support:v1",
                  node.node_id.encode(), node.canonical_entity_id.encode(),
                  node.entity_type.encode(), node.label.encode(), node.memory_id.encode(),
                  signed(node.memory_revision), node.source_id.encode(), signed(node.source_revision))
    kind = framed(b"hepta:cognitive:kg-node-kind:v1", node.entity_type.encode())
    payload = framed(b"hepta:cognitive:kg-node-payload:v1", node.canonical_entity_id.encode(),
                     node.entity_type.encode(), node.label.encode())
    return kind, payload, fact, validity(node)


def edge_digests(edge):
    fact = framed(b"hepta:cognitive:kg-edge-support:v1",
                  edge.edge_id.encode(), edge.from_node_id.encode(), edge.to_node_id.encode(),
                  edge.relation.encode(), edge.memory_id.encode(), signed(edge.memory_revision),
                  edge.source_id.encode(), signed(edge.source_revision))
    relation = framed(b"hepta:cognitive:kg-relation-kind:v1", edge.relation.encode())
    return relation, fact, validity(edge)


def reference(nodes, edges):
    """Full semantic rows, complete order proofs, or the first original error."""
    def error(code, index, detail=0):
        return {"header": (1, code, index, detail, len(nodes), len(edges), 0, 0)}

    first_canonical, occurrence = {}, {}
    node_hashes = []
    for index, node in enumerate(nodes):
        detail = stable_error(node.canonical_entity_id)
        if detail:
            return error(1, index, detail)
        occurrence[node.node_id] = index
        detail = stable_error(node.node_id)
        if detail:
            return error(2, index, detail)
        if node.memory_revision < 0:
            return error(3, index)
        if node.memory_revision == 0:
            return error(4, index)
        node_hashes.append(node_digests(node))
        if node.canonical_entity_id in first_canonical:
            first = nodes[first_canonical[node.canonical_entity_id]]
            if first.entity_type != node.entity_type:
                return error(5, index, 1)
            if first.label != node.label:
                return error(5, index, 2)
        else:
            first_canonical[node.canonical_entity_id] = index

    node_order = sorted(range(len(nodes)), key=lambda i: nodes[i].canonical_entity_id.encode())
    occurrence_order = sorted(range(len(nodes)), key=lambda i: nodes[i].node_id.encode())
    node_groups = {key: i for i, key in enumerate(sorted(first_canonical, key=str.encode))}
    node_records = []
    for index, node in enumerate(nodes):
        node_records.append(struct.pack("<4Q", index, first_canonical[node.canonical_entity_id],
                                        node_groups[node.canonical_entity_id], 0) + b"".join(node_hashes[index]))

    edge_hashes, keys, support_keys, endpoints = [], [], [], []
    for index, edge in enumerate(edges):
        if edge.from_node_id not in occurrence:
            return error(6, index)
        source = occurrence[edge.from_node_id]
        if edge.to_node_id not in occurrence:
            return error(7, index)
        target = occurrence[edge.to_node_id]
        detail = stable_error(edge.edge_id)
        if detail:
            return error(8, index, detail)
        if edge.memory_revision < 0:
            return error(9, index)
        if edge.memory_revision == 0:
            return error(10, index)
        relation, fact, valid = edge_digests(edge)
        edge_hashes.append((relation, fact, valid))
        endpoints.append((source, target))
        keys.append((nodes[source].canonical_entity_id.encode(), relation,
                     nodes[target].canonical_entity_id.encode()))
        support_keys.append((edge.edge_id.encode(), edge.memory_revision, fact, valid,
                             edge.valid_from, (0, 0) if edge.valid_to is None else (1, edge.valid_to)))
    edge_order = sorted(range(len(edges)), key=lambda i: (keys[i], support_keys[i]))
    edge_groups = {key: i for i, key in enumerate(sorted(set(keys)))}
    grouped_parts = {key: [] for key in edge_groups}
    for index in edge_order:
        grouped_parts[keys[index]].append(edge_hashes[index][2])
    grouped_validity = {
        key: framed(b"hepta:cognitive:kg-edge-validity-set:v1", *parts)
        for key, parts in grouped_parts.items()
    }
    edge_records = []
    for index in range(len(edges)):
        source, target = endpoints[index]
        edge_records.append(struct.pack("<4Q", index, source, target, edge_groups[keys[index]])
                            + b"".join(edge_hashes[index]) + grouped_validity[keys[index]])
    return {"header": (1, 0, 0, 0, len(nodes), len(edges), len(node_groups), len(edge_groups)),
            "records": b"".join(node_records + edge_records),
            "node_order": node_order, "edge_order": edge_order,
            "occurrence_order": occurrence_order}


def corpus():
    """Small VM corpus; complete large domains are separate native controls."""
    yield "empty", [], []
    yield "node_only", [Node()], []
    yield "basic", node_pair(), [Edge()]
    yield "reverse_groups", list(reversed(node_pair())), [Edge()]
    yield "shared_canonical", [Node(), replace(Node(), node_id="occ:c")], []
    yield "last_occurrence", [*node_pair(), replace(Node(), canonical_entity_id="entity:c")], [Edge()]
    yield "edge_duplicates_retained", node_pair(), [Edge(), Edge()]
    yield "support_sort_all_fields", node_pair(), [
        Edge(edge_id="edge:b", memory_revision=2), Edge(edge_id="edge:a", memory_revision=2),
        Edge(edge_id="edge:a", source_revision=-1), Edge(edge_id="edge:a", source_revision=1),
        Edge(edge_id="edge:a", valid_from=-1), Edge(edge_id="edge:a", valid_to=MIN_I64),
    ]
    yield "unicode_payload", [replace(Node(), entity_type="类型", label="🙂\0完整"), node_pair()[1]], [Edge(relation="关系\0")]
    yield "signed_extremes", [replace(Node(), valid_from=MIN_I64, valid_to=(1 << 63) - 1,
                                    source_revision=MIN_I64), node_pair()[1]], [Edge(source_revision=(1 << 63) - 1)]
    yield "none_and_some_min", node_pair(), [Edge(), Edge(valid_to=MIN_I64)]
    yield "late_window_rejection", [replace(Node(), valid_from=2, valid_to=1), node_pair()[1]], [Edge()]
    yield "unused_relation_id", node_pair(), [Edge(canonical_relation_id="\0任意")]
    yield "valid_128_byte_id", [replace(Node(), node_id="a" * 128)], []
    for field, prefix in (("canonical_entity_id", "canonical"), ("node_id", "occurrence")):
        for name, value in (("empty", ""), ("large", "a" * 129), ("nul", "bad\0?"), ("char", "bad?")):
            yield prefix + "_" + name, [replace(Node(), **{field: value})], []
    for name, revision in (("negative", -1), ("zero", 0)):
        yield "node_revision_" + name, [replace(Node(), memory_revision=revision)], []
        yield "edge_revision_" + name, node_pair(), [Edge(memory_revision=revision)]
    yield "kind_conflict", [Node(), replace(Node(), node_id="occ:c", entity_type="other")], []
    yield "label_conflict", [Node(), replace(Node(), node_id="occ:c", label="other")], []
    yield "revision_before_conflict", [Node(), replace(Node(), label="other", memory_revision=-1)], []
    yield "node_before_all_edges", [replace(Node(), node_id=""), node_pair()[1]], [Edge(from_node_id="missing")]
    yield "input_error_before_sorted_error", [Node(canonical_entity_id="z", node_id="?"), Node(canonical_entity_id="")], []
    yield "missing_from_first", node_pair(), [Edge(from_node_id="missing", to_node_id="also", edge_id="", memory_revision=-1)]
    yield "missing_to_first", node_pair(), [Edge(to_node_id="missing", edge_id="", memory_revision=-1)]
    for name, value in (("empty", ""), ("large", "a" * 129), ("nul", "bad\0?"), ("char", "bad?")):
        yield "edge_id_" + name, node_pair(), [Edge(edge_id=value, memory_revision=-1)]


def assert_successful_buffers(expected, output, work):
    assert tuple(struct.unpack_from("<8Q", output)) == expected["header"]
    if expected["header"][1] != 0:
        return
    nodes, edges = expected["header"][4:6]
    records_end = 640 + 160 * (nodes + edges)
    assert bytes(work[640:records_end]) == expected["records"], "complete derived records differ"
    assert list(struct.unpack_from("<" + "Q" * nodes, work, records_end)) == expected["node_order"]
    assert list(struct.unpack_from("<" + "Q" * edges, work, records_end + 8 * nodes)) == expected["edge_order"]
    assert list(struct.unpack_from("<" + "Q" * nodes, work, records_end + 16 * (nodes + edges))) == expected["occurrence_order"]
