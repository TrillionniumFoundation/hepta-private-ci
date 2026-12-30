"""Transport the complete immutable workload through bounded inline artifacts."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
original = (root / "workload.json").read_bytes()
full = json.loads(original)
parts = []
for ordinal, (start, stop) in enumerate([(0, 37), (37, 74)]):
    part = {**full, "cases": full["cases"][start:stop]}
    raw = (json.dumps(part, sort_keys=True, separators=(",", ":")) + "\n").encode()
    assert len(raw) <= 65536
    name = f"workload_part_{ordinal}.json"
    (root / name).write_bytes(raw)
    parts.append({"file": name, "start": start, "stop": stop, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)})
reassembled = []
for part in parts:
    reassembled.extend(json.loads((root / part["file"]).read_bytes())["cases"])
assert reassembled == full["cases"]
assert len(reassembled) == 74
receipt = {"schema": "hepta.hia.q24-workload-transport.v1", "whole_workload_sha256": hashlib.sha256(original).hexdigest(), "original_cases_unchanged": True, "case_count": 74, "parts": parts, "reason": "The 68518-byte JSON exceeds the 65536-character inline artifact transport. Two bounded artifacts retain every case and every expected buffer digest in original order.", "performance_reporting": "Report each complete workload separately; do not invent an aggregate speedup from shard medians."}
(root / "WORKLOAD_TRANSPORT.json").write_text(json.dumps(receipt, sort_keys=True, separators=(",", ":")) + "\n")
print(json.dumps(receipt, sort_keys=True))
