"""Exact inherited active-source closure and the explicit new table scope."""
import json
from pathlib import Path
from h36_p256_fixed_family_v1.selection import need, digest, encode, sha
from h36_p256_full_graph_v1 import sources as initial, admission
from .grid import INITIAL_GRAPH_GENERATION
from .contract import PUBLIC_N

INITIAL_PACKET = "f81fa6baca4288e7707be115bb09089b935d0cda"
SOURCE_FILES = ("__init__.py", "contract.py", "grid.py", "h1_nodes.py",
    "meter.py", "numeric.py", "policy_records.py", "producer.py",
    "query.py", "records.py", "sources.py")


def verify(expected, m):
    from h36_is_quality_replay_v1.quality_basis import _read
    digest(expected)
    passes = m.p.setdefault("table_source_passes", [])
    need(len(passes) < 2, "TWO_TABLE_SOURCE_PASSES")
    record = dict(files=[], raw=None, initial_raw=None, basis_raw=None, returned=False)
    passes.append(record)
    m.step("source_bytes", len(SOURCE_FILES)*65536, lambda: None)
    for name in SOURCE_FILES:
        def read():
            raw = _read(Path(__file__).with_name(name))
            row = dict(path=name, bytes=len(raw), sha256=sha(raw))
            record["files"].append(row)
            return row
        m.step("source_file", 4, read)
    old_raw, basis_raw = initial.verify(INITIAL_GRAPH_GENERATION, m)
    record["initial_raw"], record["basis_raw"] = old_raw, basis_raw
    need(sum(row["bytes"] for row in record["files"]) <= 1048576,
         "FINITE_NEW_SOURCE_BYTES")
    raw = encode(dict(schema="hepta.h36-is-table-graph-source.v1",
        files=record["files"], initial_generation=INITIAL_GRAPH_GENERATION,
        initial_complete_packet=INITIAL_PACKET, public_grid_n=PUBLIC_N), 65536)
    record["raw"] = raw
    need(sha(raw) == expected, "EXACT_TABLE_SOURCE_GENERATION")
    m.work.check()
    record["returned"] = True
    return raw, old_raw, basis_raw


def scope(view, snapshot, quality, generation, grid, m):
    base = admission.scope(view, snapshot, quality, INITIAL_GRAPH_GENERATION, m)
    base_digest = m.p["scope_digest"]
    m.p["initial_scope_raw"], m.p["initial_scope_digest"] = base, base_digest
    def record():
        raw = encode(dict(schema="hepta.h36-is-table-graph-scope.v1",
            original_scope=json.loads(base), original_scope_digest=base_digest,
            initial_complete_packet=INITIAL_PACKET,
            initial_generation=INITIAL_GRAPH_GENERATION,
            source_generation=generation, table_digest=grid.digest,
            original_h1_calls_digest=grid.calls_digest, grid_n=grid.n,
            table_method="same nonlinear h inverse, full original h1 node intervals",
            numerical_table_fees_are_physical_owner_charges=False,
            query_encoding="signed big-endian 33-byte lo then 33-byte hi; P256",
            purpose="OFFLINE_REPLAY_SUPERVISION_ONLY",
            execution_permission="DENY_ALL"), 131072)
        m.p["scope_raw"], m.p["scope_digest"] = raw, sha(raw)
        return raw
    return m.step("table_scope", 2*131072, record)
