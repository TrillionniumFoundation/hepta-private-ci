"""Reassemble and verify the complete original archive; never overwrite output."""
import hashlib
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
manifest = json.loads((root / "MANIFEST.json").read_text())
target = Path(sys.argv[1]) if len(sys.argv) == 2 else Path("ndu_full_evidence.tar.xz")
if len(sys.argv) > 2:
    raise SystemExit("Usage: REASSEMBLE.py [new-output-path]")
parts, offset = [], 0
for item in manifest["parts"]:
    name = Path(item["path"])
    if name.is_absolute() or ".." in name.parts or item["offset"] != offset:
        raise ValueError("part path or order")
    raw = (root / name).read_bytes()
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("part identity")
    parts.append(raw)
    offset += len(raw)
raw = b"".join(parts)
expected = manifest["source_archive"]
if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
    raise ValueError("original archive identity")
with target.open("xb") as handle:
    handle.write(raw)
    handle.flush()
    os.fsync(handle.fileno())
if hashlib.sha256(target.read_bytes()).hexdigest() != expected["sha256"]:
    raise ValueError("output readback")
print(json.dumps({"path": str(target), "bytes": len(raw), "sha256": expected["sha256"]}))
