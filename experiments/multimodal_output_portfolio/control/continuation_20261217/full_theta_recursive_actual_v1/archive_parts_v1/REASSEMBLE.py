"""Reassemble the complete original scientific archive; performs no model run."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
manifest = json.loads((root / "MANIFEST.json").read_text())
out = root / manifest["archive"]
digest = hashlib.sha256()
size = 0
with out.open("xb") as target:
    for index, row in enumerate(manifest["parts"]):
        assert row["name"] == f"part-{index:03d}.bin"
        data = (root / row["name"]).read_bytes()
        assert len(data) == row["bytes"]
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        target.write(data)
        digest.update(data)
        size += len(data)
assert size == manifest["archive_bytes"]
assert digest.hexdigest() == manifest["archive_sha256"]
print(json.dumps({"archive": str(out), "bytes": size, "sha256": digest.hexdigest(),
                  "original_files": manifest["original_files"],
                  "model_execution": False}, sort_keys=True))
