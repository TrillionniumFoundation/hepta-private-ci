"""Lossless transport segmentation of one completed original archive; no model."""
import hashlib
import json
import os
from pathlib import Path
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-generate-7581f7a7-81f0-v1")
ARCHIVE = ROOT / "ORIGINAL_GENERATION_RESULTS.zip"
DEST = ROOT / "transport_segments_v1"
SIZE = 17598687
SHA = "81e7ed4d802a1199674d2740d5e68a70babcc5b152183cb8d2abec124734b680"
GIT = "56b4c1bfa1e2d4594b0e7904c78ef8cb514188fc"
VERSION = "2050:976319:17598687:1797600002451685215:1797600002451685215"
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def version(path):
    st = path.stat(follow_symlinks=False)
    return ":".join(str(x) for x in (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
if ARCHIVE.is_symlink() or ARCHIVE.stat().st_nlink != 1 or version(ARCHIVE) != VERSION:
    raise ValueError("Exact original regular archive version required")
raw = ARCHIVE.read_bytes()
if len(raw) != SIZE or sha(raw) != SHA or hashlib.sha1(b"blob " + str(SIZE).encode() + b"\0" + raw).hexdigest() != GIT:
    raise ValueError("Exact original archive bytes required")
DEST.mkdir(mode=0o700, exist_ok=False)
rows = []
for index, offset in enumerate(range(0, SIZE, 65535)):
    data = raw[offset:offset + 65535]
    name = str(index).zfill(3) + ".bin"
    path = DEST / name
    with path.open("xb") as handle:
        handle.write(data)
    os.chmod(path, 0o600)
    if path.stat().st_nlink != 1 or path.read_bytes() != data:
        raise ValueError("New segment must exactly equal the original byte range")
    rows.append({"index": index, "offset": offset, "bytes": len(data), "name": name,
                 "sha256": sha(data), "version": version(path)})
if len(rows) != 269 or sum(row["bytes"] for row in rows) != SIZE:
    raise ValueError("All original ranges must be covered once")
if version(ARCHIVE) != VERSION or ARCHIVE.read_bytes() != raw:
    raise ValueError("Original archive changed during segmentation")
manifest = {"schema": "new8-lossless-transport-segments-v1", "archive": str(ARCHIVE),
            "archive_bytes": SIZE, "archive_sha256": SHA, "archive_git_blob": GIT,
            "archive_version": VERSION, "segment_root": str(DEST), "segments": rows,
            "model_or_quality_execution": False, "array_interpretation": False,
            "original_archive_unchanged": True, "binary_read_limit_per_call_unchanged": 65535}
manifest_raw = (json.dumps(manifest, separators=(",", ":"), allow_nan=False) + "\n").encode()
if len(manifest_raw) > 65535:
    raise ValueError("Bounded complete manifest")
manifest_path = DEST / "MANIFEST.json"
with manifest_path.open("xb") as handle:
    handle.write(manifest_raw)
os.chmod(manifest_path, 0o600)
print(json.dumps({"complete": True, "segment_count": len(rows),
    "manifest_path": str(manifest_path), "manifest_bytes": len(manifest_raw),
    "manifest_sha256": sha(manifest_raw), "manifest_version": version(manifest_path),
    "archive_sha256": SHA, "archive_unchanged": True,
    "model_or_quality_execution": False, "array_interpretation": False}), flush=True)
