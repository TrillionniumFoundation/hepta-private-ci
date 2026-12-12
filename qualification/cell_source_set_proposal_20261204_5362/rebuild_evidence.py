"""Reconstruct the byte-identical native evidence archive outside the checkout."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parent
manifest = json.loads((root / "archive_parts.json").read_text())
chunks = []
for part in manifest["parts"]:
    data = (root / part["name"]).read_bytes()
    if len(data) != part["bytes"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
        raise SystemExit("Evidence part identity mismatch: " + part["name"])
    chunks.append(data)
data = b"".join(chunks)
if len(data) != manifest["bytes"] or hashlib.sha256(data).hexdigest() != manifest["sha256"]:
    raise SystemExit("Reconstructed archive identity mismatch")
with args.output.open("xb") as stream:
    stream.write(data)
print(manifest["sha256"], args.output)
