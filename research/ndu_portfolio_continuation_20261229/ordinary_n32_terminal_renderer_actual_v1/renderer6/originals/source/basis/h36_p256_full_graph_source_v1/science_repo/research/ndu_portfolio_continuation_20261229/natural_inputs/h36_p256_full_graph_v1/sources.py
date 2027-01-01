"""Version this implementation and verify the exact inherited family closure."""
from pathlib import Path
from h36_p256_fixed_family_v1 import source_basis as basis
from h36_p256_fixed_family_v1.common import begin
from h36_p256_fixed_family_v1.selection import digest, encode, need, sha

SOURCE_FILES = ("__init__.py", "admission.py", "contract.py", "meter.py",
                "numeric.py", "policy.py", "producer.py", "records.py", "sources.py")
FAMILY_GENERATION = "dbcb42e46f6e1e75eec89462f569a5c889fa6190f5245c8ba259849ebb179567"


def verify(expected, m):
    from h36_is_quality_replay_v1.quality_basis import _read
    digest(expected)
    passes = m.p.setdefault("new_source_passes", [])
    need(len(passes) < 2, "TWO_SOURCE_PASSES")
    record = dict(files=[], basis_trace={}, raw=None, basis_raw=None, returned=False)
    passes.append(record)
    m.step("source_bytes", len(SOURCE_FILES)*65536, lambda: None)
    for name in SOURCE_FILES:
        def read():
            raw = _read(Path(__file__).with_name(name))
            row = dict(path=name, bytes=len(raw), sha256=sha(raw))
            record["files"].append(row)
            return row
        m.step("source_file", 4, read)
    begin(m.work, record["basis_trace"], (FAMILY_GENERATION,))
    record["basis_raw"] = basis.verify_sources(
        FAMILY_GENERATION, m.work, record["basis_trace"])
    need(sum(row["bytes"] for row in record["files"]) <= 1048576,
         "FINITE_NEW_SOURCE_BYTES")
    raw = encode(dict(schema="hepta.h36-is-full-graph-source.v1",
        files=record["files"], family_source_generation=FAMILY_GENERATION), 65536)
    record["raw"] = raw
    need(sha(raw) == expected, "EXACT_FULL_GRAPH_SOURCE_GENERATION")
    m.work.check()
    record["returned"] = True
    return raw, record["basis_raw"]
