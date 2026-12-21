"""Construct a verified temporary view of original data and recovered metadata."""
import argparse
import hashlib
import json
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--raw", type=Path, required=True)
p.add_argument("--metadata", type=Path, required=True)
p.add_argument("--destination", type=Path, required=True)
a = p.parse_args()
a.raw, a.metadata, a.destination = a.raw.resolve(), a.metadata.resolve(), a.destination.resolve()
if a.destination in (a.raw, a.metadata) or a.raw in a.destination.parents or a.metadata in a.destination.parents:
    raise ValueError("Temporary view must be outside both preserved input directories")
index = json.loads((a.metadata / "MANIFEST.json").read_text())
sources = {}
for name, record in index["files"].items():
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Unsafe manifest path")
    possibilities = [base / rel for base in (a.raw, a.metadata) if (base / rel).is_file()]
    if len(possibilities) != 1:
        raise ValueError("Expected exactly one preserved source: " + name)
    source = possibilities[0]
    if source.stat().st_size != record["bytes"] or hashlib.sha256(source.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError("Source hash mismatch: " + name)
    sources[name] = source
for name in ("MANIFEST.json", "INDEPENDENT_CHECK.json"):
    sources[name] = a.metadata / name
    if not sources[name].is_file():
        raise FileNotFoundError(sources[name])
a.destination.mkdir(parents=True, exist_ok=False)
for name, source in sources.items():
    target = a.destination / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(source.resolve())
print(json.dumps({"status": "PASS", "files": len(sources), "view": str(a.destination),
                  "source_bytes_changed": False, "fits": 0, "native_calls": 0}))
