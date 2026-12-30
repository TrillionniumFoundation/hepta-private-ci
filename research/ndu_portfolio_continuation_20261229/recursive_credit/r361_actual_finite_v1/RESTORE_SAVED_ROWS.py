"""Restore the original saved rows from their byte-identical ordered pieces."""
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parent
index = json.loads((root / "ROWS_INDEX.json").read_text())
parts = []
for record in index["pieces"]:
    data = (root / record["path"]).read_bytes()
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("saved piece identity: " + record["path"])
    parts.append(data)
whole = b"".join(parts)
expected = index["original"]
if len(whole) != expected["bytes"] or hashlib.sha256(whole).hexdigest() != expected["sha256"]:
    raise ValueError("complete original rows identity")
target = root / "ROWS.jsonl"
if target.exists():
    if target.read_bytes() != whole:
        raise ValueError("existing saved rows differ")
else:
    with target.open("xb") as stream:
        stream.write(whole)
print(json.dumps({"rows": expected["rows"], "bytes": len(whole),
    "sha256": expected["sha256"], "new_science": 0}))
