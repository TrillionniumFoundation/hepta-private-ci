"""Create a deterministic text-evidence capsule; does not execute bundled code."""
from pathlib import Path
import gzip
import hashlib
import io
import json
import stat
import tarfile

root = Path(__file__).resolve().parent
manifest_path = root / "PACKAGE_MANIFEST.json"
archive_path = root.parent / "joint-dc6-research-review-v1.tar.gz"
assert not manifest_path.exists() and not archive_path.exists()
records = []
for p in sorted(root.rglob("*")):
    if p.is_dir():
        continue
    assert not p.is_symlink() and stat.S_ISREG(p.stat().st_mode), str(p)
    data = p.read_bytes()
    records.append({"path": p.relative_to(root).as_posix(), "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(), "mode": 0o644})
manifest = {
    "schema": "joint_dc6_research_review_capsule_v1",
    "fixed_ref": "dc6deeb06c42da6d304a80c97817fe3ef43f577a",
    "prefix": "joint-dc6-research-review-v1",
    "entry_count_excluding_manifest": len(records),
    "manifest_excludes_itself": True,
    "scientific_execution_by_this_review": False,
    "files": records,
}
with manifest_path.open("x", encoding="utf-8") as out:
    json.dump(manifest, out, ensure_ascii=False, sort_keys=True, indent=2)
    out.write("\n")
payload = io.BytesIO()
with tarfile.open(fileobj=payload, mode="w", format=tarfile.PAX_FORMAT) as tar:
    paths = [r["path"] for r in records] + ["PACKAGE_MANIFEST.json"]
    for relative in sorted(paths):
        data = (root / relative).read_bytes()
        item = tarfile.TarInfo(manifest["prefix"] + "/" + relative)
        item.size = len(data)
        item.mode = 0o644
        item.mtime = 0
        item.uid = item.gid = 0
        item.uname = item.gname = ""
        tar.addfile(item, io.BytesIO(data))
compressed = gzip.compress(payload.getvalue(), mtime=0)
with archive_path.open("xb") as out:
    out.write(compressed)
result = {
    "archive": str(archive_path), "bytes": len(compressed),
    "sha256": hashlib.sha256(compressed).hexdigest(),
    "members": len(paths),
    "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
}
print(json.dumps(result))
