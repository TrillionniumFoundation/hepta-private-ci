"""Lossless P256 words with shared fields checked before using references."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_full_graph_v1.contract import Node, NodeValue
from h36_weight_terminal_v1.common import S, need, digest

MAX_NODES = 2478
MAX_ACTIONS = 10259
NUMERIC_CAP = 4 << 20
FEE_CAP = 1 << 20


def checked_pair(value, low=-8*S, high=8*S):
    need(type(value) is f.Interval
         and type(value.lo) is int and type(value.hi) is int
         and value.lo.bit_length() <= 264 and value.hi.bit_length() <= 264
         and low <= value.lo <= value.hi <= high, "SIGNED_ORIGINAL_PAIR")
    return value


def pair_bytes(value):
    checked_pair(value)
    return value.lo.to_bytes(33, "big", signed=True)+value.hi.to_bytes(33, "big", signed=True)


def put(pending, data):
    offset = pending["valid_bytes"]
    need(type(data) is bytes and offset+len(data) <= pending["expected_bytes"],
         "EXACT_WORD_OFFSET")
    pending["buffer"][offset:offset+len(data)] = data
    pending["valid_bytes"] = offset+len(data)


def fee_words(family, m):
    nodes = family.nodes
    need(type(nodes) is tuple and len(nodes) == MAX_NODES, "FULL_SHARED_FEE_NODES")
    pairs = []
    m.p["shared_fee_prefix"] = pairs
    def measure():
        for index, node in enumerate(nodes):
            need(type(node) is Node and node.index == index, "ORDERED_SHARED_FEE_NODE")
            pairs.append(checked_pair(node.wait_fee, 0, f.RATE.lo))
            need(type(node.edges) is tuple and len(node.edges) <= 4, "FINITE_SHARED_EDGES")
            for edge in node.edges:
                pairs.append(checked_pair(edge.fee, 0, f.RATE.lo))
        need(len(pairs) == 10322, "ALL_SHARED_FEE_PAIRS")
        return 66*len(pairs)
    size = m.step("point_binding", 32*10322+256, measure)
    pending = dict(kind="shared_fee_words", expected_bytes=size, valid_bytes=0,
                   buffer=None, raw=None, current=None)
    m.p["compact_pending"] = pending
    def encode():
        pending["buffer"] = bytearray(size)
        for index, value in enumerate(pairs):
            pending["current"] = index
            put(pending, pair_bytes(value))
        need(pending["valid_bytes"] == size <= FEE_CAP, "COMPLETE_SHARED_FEE_WORDS")
        raw = bytes(pending["buffer"])
        pending["raw"] = raw
        return raw
    return m.step("record_encode", 2*size, encode)


def numeric_layout(nodes, values, common, m):
    need(type(nodes) is type(values) is type(common) is tuple
         and 0 < len(nodes) == len(values) == len(common) <= MAX_NODES,
         "COMPLETE_MATCHED_WORD_AXES")
    m.p["compact_validated_prefix"] = []
    def measure():
        size, action_count = 0, 0
        for index, (node, value, base) in enumerate(zip(nodes, values, common)):
            need(type(node) is type(base) is Node and type(value) is NodeValue
                 and node.index == base.index == value.index == index
                 and (node.layer, node.progress, node.wait_ticks, node.wait_fee, node.edges)
                    == (base.layer, base.progress, base.wait_ticks, base.wait_fee, base.edges),
                 "EXACT_SHARED_NODE_FIELDS")
            checked_pair(node.terminal, -4*S, 0)
            checked_pair(value.value, -4*S, 0)
            need(type(value.actions) is tuple
                 and len(value.actions) == (len(base.edges)+1 if base.layer < 36 else 0),
                 "COMPLETE_ACTION_AXIS")
            action_count += len(value.actions)
            need(action_count <= MAX_ACTIONS, "FINITE_WORD_ACTIONS")
            need((not value.actions and value.selected is None)
                 or (bool(value.actions) and type(value.selected) is int
                     and 0 <= value.selected < len(value.actions)), "EXACT_SELECTED_TAG")
            need(type(value.policy_raw) is bytes and 0 < len(value.policy_raw) <= 512
                 and value.policy_raw.isascii(), "COMPLETE_POLICY_RAW")
            digest(value.policy_version)
            for offset, action in enumerate(value.actions):
                if offset < len(base.edges):
                    edge = base.edges[offset]
                    need((action.label, action.child, action.fee_ticks, action.fee,
                          action.child_version, action.wait_slots) ==
                         (edge.action, edge.child, edge.fee_ticks, edge.fee,
                          values[edge.child].policy_version, 0),
                         "EXACT_SAME_POINT_CHILD_REFERENCE")
                else:
                    need((action.label, action.child, action.fee_ticks, action.fee,
                          action.child_version, action.wait_slots) ==
                         ("TAIL", None, base.wait_ticks, base.wait_fee, None, 36-base.layer),
                         "EXACT_TAIL_SHARED_REFERENCE")
                for pair in (action.raw_lower, action.raw_upper, action.value):
                    checked_pair(pair)
            size += 167+len(value.policy_raw)+198*len(value.actions)
            m.p["compact_validated_prefix"].append((index, len(value.actions), size))
        need(0 < size <= NUMERIC_CAP, "BOUNDED_COMPLETE_NUMERIC_WORDS")
        return size
    return m.step("point_binding", 64*(len(nodes)+MAX_ACTIONS)+256, measure)


def numeric_words(nodes, values, common, m):
    size = numeric_layout(nodes, values, common, m)
    pending = dict(kind="numeric_words", expected_bytes=size, valid_bytes=0,
                   buffer=None, raw=None, current=None)
    m.p["compact_pending"] = pending
    def encode():
        pending["buffer"] = bytearray(size)
        for node, value in zip(nodes, values):
            pending["current"] = (node.index, "node")
            put(pending, pair_bytes(value.value))
            put(pending, pair_bytes(node.terminal))
            put(pending, bytes((255 if value.selected is None else value.selected,)))
            put(pending, bytes.fromhex(value.policy_version))
            put(pending, len(value.policy_raw).to_bytes(2, "big"))
            put(pending, value.policy_raw)
            for offset, action in enumerate(value.actions):
                pending["current"] = (node.index, offset)
                for pair in (action.raw_lower, action.raw_upper, action.value):
                    put(pending, pair_bytes(pair))
        need(pending["valid_bytes"] == size, "ALL_NUMERIC_FIELDS_WRITTEN")
        raw = bytes(pending["buffer"])
        pending["raw"] = raw
        return raw
    return m.step("record_encode", 2*size, encode)
