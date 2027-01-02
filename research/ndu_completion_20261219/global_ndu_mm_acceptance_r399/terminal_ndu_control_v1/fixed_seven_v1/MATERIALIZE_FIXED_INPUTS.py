"""Materialize the byte-exact archived input without executing any candidate."""
import hashlib
import json
import os
from pathlib import Path

root = Path(__file__).resolve().parent
packet = (root / "FIXED_INPUTS.original.packet.json").read_bytes()
if len(packet) > 65536:
    raise ValueError("fixed input packet bound")
record = json.loads(packet)
if record["path"] != "source/FIXED_INPUTS.json":
    raise ValueError("fixed input path")
raw = record["content"].encode("utf-8")
if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
    raise ValueError("original input whole pin")
with (root / "FIXED_INPUTS.json").open("xb") as output:
    output.write(raw)
    output.flush()
    os.fsync(output.fileno())
print(json.dumps({"candidate_calls": 0, "bytes": len(raw),
                  "sha256": record["sha256"]}, sort_keys=True))
