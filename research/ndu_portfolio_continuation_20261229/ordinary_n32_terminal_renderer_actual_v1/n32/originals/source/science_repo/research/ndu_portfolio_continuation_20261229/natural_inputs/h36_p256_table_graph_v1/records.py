"""Complete bounded originals; no persistence or owner storage mutation."""
from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.selection import need, encode, sha
from h36_p256_full_graph_v1 import records as original
from .contract import MAX_QUERIES, PAIR_BYTES, QUERY_BYTES, MAX_INDEX_BYTES

MAX_NODE_BYTES = 4608
CHUNK_NODES = 80
MAX_CHUNK_BYTES = 393216
MAX_ORIGINAL_FILES = 56
MAX_ORIGINAL_BYTES = 32*1024*1024


def retain(p, name, raw, maximum):
    p["pending_original"] = (name, raw)
    need(type(name) is str and name.isascii() and 0 < len(name) <= 64,
         "BOUNDED_ORIGINAL_NAME")
    need(type(raw) is bytes and 0 < len(raw) <= maximum, "ORIGINAL_ITEM_CAP")
    need(len(p["originals"]) < MAX_ORIGINAL_FILES
         and all(key != name for key, _ in p["originals"]), "ORIGINAL_NAME_OR_COUNT")
    need(p["original_bytes"]+len(raw) <= MAX_ORIGINAL_BYTES, "ORIGINAL_TOTAL")
    p["originals"].append((name, raw))
    p["original_bytes"] += len(raw)
    p["pending_original"] = None


def numeric_originals(nodes, values, m):
    p, raws = m.p, []
    p["node_raws"] = raws
    for node, value in zip(nodes, values):
        def one():
            raw = original.node_bytes(node, value)
            p["node_pending_raw"] = raw
            need(len(raw) <= MAX_NODE_BYTES, "PROVED_NODE_RAW_CAP")
            raws.append(raw)
            p["node_pending_raw"] = None
            return raw
        m.step("node_bytes", MAX_NODE_BYTES, one)
    for start in range(0, len(raws), CHUNK_NODES):
        count = min(CHUNK_NODES, len(raws)-start)
        parts = {}
        def measure():
            prefix = b'{"offset":'+str(start).encode("ascii")+b',"rows":['
            suffix = (b'],"schema":"hepta.h36-is-table-graph-node-chunk.v1",'
                + b'"scope_digest":"' + p["scope_digest"].encode("ascii") + b'"}')
            need(len(prefix)+len(suffix) <= 512, "BOUNDED_CHUNK_HEADER")
            size = len(prefix)+len(suffix)+count-1+sum(
                len(raw) for raw in raws[start:start+count])
            need(size <= MAX_CHUNK_BYTES, "KNOWN_CHUNK_SIZE")
            parts.update(prefix=prefix, suffix=suffix, size=size)
            return size
        size = m.step("chunk_size", 4*count+256, measure)
        def chunk():
            raw = parts["prefix"]+b",".join(raws[start:start+count])+parts["suffix"]
            need(len(raw) == size, "EXACT_CHUNK_SIZE")
            retain(p, "nodes_"+format(start//CHUNK_NODES, "02d")+".json",
                   raw, MAX_CHUNK_BYTES)
            return raw
        m.step("chunk_bytes", size, chunk)
    t = p["tables"]
    def table_record():
        return encode(dict(schema="hepta.h36-is-full-graph-tables.v1",
            denominator_bits=f.BITS, a_minus=original.pair(t.a_minus),
            a_plus=original.pair(t.a_plus), q_minus=original.pair(t.q_minus),
            q_plus=original.pair(t.q_plus),
            minus=[[n, *original.pair(power), *original.pair(total)]
                   for n, (power, total) in enumerate(t.minus)],
            plus=[[n, *original.pair(power), *original.pair(total)]
                  for n, (power, total) in enumerate(t.plus)],
            scope_digest=p["scope_digest"]), 65536)
    raw = m.step("table_bytes", 65536, table_record)
    retain(p, "affine_tables.json", raw, 65536)


def query_originals(m):
    p = m.p
    count = len(p["query_values"])
    need(0 < count <= MAX_QUERIES and p["query_attempts"] == p["query_returns"] == count
         and p["query_pending"]["outer_completed"], "COMPLETE_QUERY_RETURN_PREFIX")
    expected = PAIR_BYTES*count
    def binary():
        pairs = []
        p["query_encoding_prefix"] = pairs
        for value in p["query_values"]:
            need(type(value) is f.Interval
                 and -4*f.SCALE <= value.lo <= value.hi <= 0, "QUERY_PAIR_DOMAIN")
            pair = (value.lo.to_bytes(33, "big", signed=True)
                    +value.hi.to_bytes(33, "big", signed=True))
            pairs.append(pair)
        raw = b"".join(pairs)
        p["query_raw_pending"] = raw
        need(len(raw) == expected <= QUERY_BYTES, "EXACT_QUERY_RAW_LENGTH")
        retain(p, "query_bounds.bin", raw, QUERY_BYTES)
        p["query_raw_pending"] = None
        return raw
    m.step("query_bytes", 2*expected+4*count, binary)
    def index_record():
        rows, cursor = [], 0
        need(len(p["query_indices"]) <= 2479, "FINITE_QUERY_INDEX")
        for row in p["query_indices"]:
            need(row["complete"] and row["first"] == cursor
                 and row["stop"]-row["first"] == row["services"]+row["waits"],
                 "EXACT_COMPLETE_QUERY_AXIS")
            rows.append([row["kind"], row["node"], row["slot"], row["first"],
                         row["services"], row["waits"]])
            cursor = row["stop"]
        need(cursor == count, "ALL_QUERY_RETURNS_INDEXED")
        raw = encode(dict(schema="hepta.h36-is-table-query-index.v1",
            scope_digest=p["scope_digest"], table_digest=p["grid"].digest,
            denominator_bits=f.BITS, encoding="two signed big-endian 33-byte endpoints",
            bytes_per_pair=PAIR_BYTES, pair_count=count,
            columns=["kind", "node", "slot", "first", "services", "waits"],
            kind_0="reverse graph nodes", kind_1="current TAIL only",
            order="original services then WAIT backward from actual slot 35",
            rows=rows), MAX_INDEX_BYTES)
        retain(p, "query_index.json", raw, MAX_INDEX_BYTES)
        return raw
    m.step("index_bytes", MAX_INDEX_BYTES, index_record)


def manifest(m):
    p, pending = m.p, {}
    def measure():
        items = tuple(p["originals"])
        need(len(items) < MAX_ORIGINAL_FILES, "RESULT_SLOT_REMAINS")
        size = sum(len(raw) for _, raw in items)
        need(0 < size == p["original_bytes"] <= MAX_ORIGINAL_BYTES,
             "RETAINED_MANIFEST_SIZE")
        pending.update(items=items, bytes=size)
        p["manifest_inputs"] = pending
        return size
    size = m.step("manifest_size", 4096, measure)
    def rows():
        result = [dict(name=name, bytes=len(raw), sha256=sha(raw))
                  for name, raw in pending["items"]]
        p["original_manifest"] = result
        return result
    return m.step("original_hashes", size, rows)
