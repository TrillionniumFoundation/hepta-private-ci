"""Partition the unchanged 720-case workload into two supported immutable batches."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "WORKLOAD.json"
if not SOURCE.exists():
    SOURCE = ROOT.parent / "source" / "WORKLOAD.json"
EXPECTED = "03802f7b2f96b317266c96fb1e776128ed7a45de404c2e046c44a731ae5f67f1"
raw = SOURCE.read_bytes()
assert hashlib.sha256(raw).hexdigest() == EXPECTED
original = json.loads(raw)
assert len(original["cases"]) == 720
parts, joined = {}, []
for index, start in enumerate((0, 360)):
    part = dict(original, cases=original["cases"][start:start+360])
    assert len(part["cases"]) == 360 <= 512
    text = json.dumps(part, sort_keys=True, separators=(",", ":")) + "\n"
    assert len(text) <= 65536
    path = ROOT / ("WORKLOAD_PART_" + str(index) + ".json")
    with path.open("x") as stream:
        stream.write(text)
    encoded = text.encode()
    joined.extend(part["cases"])
    parts[path.name] = {"bytes": len(encoded), "sha256": hashlib.sha256(encoded).hexdigest(),
                        "original_start_inclusive": start, "original_stop_exclusive": start+360,
                        "cases": len(part["cases"])}
assert joined == original["cases"]
result = {"schema": "hepta.ndu.hia-value-selector.partition.v1",
          "original_sha256": EXPECTED, "ordered_complete_equality": True,
          "total_cases": 720, "parts": parts,
          "per_context_budget": {"max_candidates": 1, "max_model_tokens": 0,
                                 "max_memory_bytes": "268435456",
                                 "max_native_wall_ms": 7500, "max_total_wall_ms": 90000},
          "contexts": 2, "same_program": True, "native_invocations": 0}
with (ROOT / "PARTITION.json").open("x") as stream:
    stream.write(json.dumps(result, sort_keys=True, indent=2)+"\n")
print(json.dumps(result, sort_keys=True))
