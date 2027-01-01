"""Bounded full originals in memory; persistence remains the caller's duty."""
from h36_p256_fixed_family_v1.selection import encode, sha, need
from finite_census_interval_v2 import interval_fixed as f

MAX_NODE_BYTES = 6144
CHUNK_NODES = 80
MAX_CHUNK_BYTES = 524288
MAX_ORIGINAL_BYTES = 32*1024*1024
MAX_ORIGINAL_FILES = 50


def retain(p, name, raw, maximum):
    p["pending_original"] = (name, raw)
    need(type(raw) is bytes and 0 < len(raw) <= maximum, "ORIGINAL_ITEM_CAP")
    need(len(p["originals"]) < MAX_ORIGINAL_FILES
         and all(key != name for key, _ in p["originals"]), "ORIGINAL_NAME_OR_COUNT")
    need(p["original_bytes"] + len(raw) <= MAX_ORIGINAL_BYTES, "ORIGINAL_TOTAL")
    p["originals"].append((name, raw))
    p["original_bytes"] += len(raw)
    p["pending_original"] = None


def pair(value):
    return [value.lo, value.hi]


def node_bytes(node, value):
    actions = [[a.label, a.child, a.fee_ticks, *pair(a.fee),
        *pair(a.raw_lower), *pair(a.raw_upper), *pair(a.value),
        a.child_version, a.wait_slots] for a in value.actions]
    return encode(dict(node=node.index, layer=node.layer, progress=node.progress,
        denominator_bits=f.BITS,
        terminal_ticks=node.terminal_ticks, wait_ticks=node.wait_ticks,
        terminal=pair(node.terminal), wait_fee=pair(node.wait_fee), actions=actions,
        bound=pair(value.value), selected=value.selected,
        policy_version=value.policy_version), MAX_NODE_BYTES)


def numeric_originals(nodes, values, m):
    p, raws = m.p, []
    p["node_raws"] = raws
    for node, value in zip(nodes, values):
        def one():
            raw = node_bytes(node, value)
            raws.append(raw)
            return raw
        m.step("node_bytes", MAX_NODE_BYTES, one)
    for start in range(0, len(raws), CHUNK_NODES):
        def chunk():
            raw = (b'{"offset":' + str(start).encode("ascii") + b',"rows":['
                + b",".join(raws[start:start+CHUNK_NODES])
                + b'],"schema":"hepta.h36-is-full-graph-node-chunk.v1",'
                + b'"scope_digest":"' + p["scope_digest"].encode("ascii") + b'"}')
            retain(p, "nodes_" + format(start//CHUNK_NODES, "02d") + ".json",
                   raw, MAX_CHUNK_BYTES)
            return raw
        m.step("chunk_bytes", MAX_CHUNK_BYTES, chunk)
    t = p["tables"]
    def table_record():
        return encode(dict(schema="hepta.h36-is-full-graph-tables.v1",
            denominator_bits=f.BITS,
            a_minus=pair(t.a_minus), a_plus=pair(t.a_plus),
            q_minus=pair(t.q_minus), q_plus=pair(t.q_plus),
            minus=[[n, *pair(power), *pair(total)]
                   for n, (power, total) in enumerate(t.minus)],
            plus=[[n, *pair(power), *pair(total)]
                  for n, (power, total) in enumerate(t.plus)],
            scope_digest=p["scope_digest"]), 65536)
    raw = m.step("table_bytes", 65536, table_record)
    retain(p, "tables.json", raw, 65536)


def manifest(m):
    p = m.p
    def rows():
        result = [dict(name=name, bytes=len(raw), sha256=sha(raw))
                  for name, raw in p["originals"]]
        p["original_manifest"] = result
        return result
    return m.step("original_hashes", MAX_ORIGINAL_BYTES, rows)
