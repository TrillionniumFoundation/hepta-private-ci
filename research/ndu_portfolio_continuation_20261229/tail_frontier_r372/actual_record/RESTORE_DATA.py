"""Restore exact archived UTF-8 data into a fresh directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
data = json.loads((Path(__file__).resolve().parent / "ORIGINAL_DATA_BUNDLE.json").read_bytes())
validated, seen = [], set()
for item in data["files"]:
    name = Path(item["filename"])
    if name.is_absolute() or ".." in name.parts or not name.parts or str(name) in seen:
        raise ValueError("unsafe or repeated artifact path")
    seen.add(str(name))
    raw = item["full_text"].encode("utf-8")
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("archived byte identity")
    validated.append((name, raw))
output = Path(args.output).absolute()
output.mkdir(mode=0o700, exist_ok=False)
for name, raw in validated:
    target = output / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("partial archive restore")
        handle.flush()
        os.fsync(handle.fileno())
    if target.read_bytes() != raw:
        raise OSError("restored byte identity")
print(json.dumps({"restored_files": len(validated), "output": str(output)}, sort_keys=True))
