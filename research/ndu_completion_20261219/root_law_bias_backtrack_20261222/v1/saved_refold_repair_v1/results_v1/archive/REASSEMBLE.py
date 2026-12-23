"""Reassemble immutable public raw parts; verify bytes, SHA256 and Git blob identities."""
import hashlib
import json
import os
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
manifest = json.loads((root / "MANIFEST.json").read_bytes())
target = Path(sys.argv[1]) if len(sys.argv) == 2 else root / "PUBLIC_RESULTS.tar.xz"
size, h = 0, hashlib.sha256()
with target.open("xb") as output:
    for index, row in enumerate(manifest["parts"]):
        assert row["index"] == index and row["offset"] == size
        raw = (root / row["path"]).read_bytes()
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        assert blob == row["git_blob_sha1"]
        output.write(raw)
        h.update(raw)
        size += len(raw)
    output.flush()
    os.fsync(output.fileno())
assert size == manifest["source"]["bytes"] and h.hexdigest() == manifest["source"]["sha256"]
print(json.dumps(dict(passed=True,bytes=size,sha256=h.hexdigest(),path=str(target))))
