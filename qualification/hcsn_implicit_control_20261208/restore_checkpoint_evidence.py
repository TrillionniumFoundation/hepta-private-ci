"""Restore immutable numeric evidence without replacing different files."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / "CHECKPOINT_MANIFEST.json").read_text())
restored = 0
for name, expected in manifest["bundles"].items():
    raw = (ROOT / name).read_bytes()
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise RuntimeError("Evidence bundle identity mismatch: " + name)
    staged = []
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        members = archive.getmembers()
        if len(members) != expected["files"]:
            raise RuntimeError("Unexpected evidence member count: " + name)
        seen = set()
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.is_absolute() or ".." in path.parts
                    or member.name in seen or member.name not in manifest["files"]):
                raise RuntimeError("Unsafe or unexpected evidence member: " + member.name)
            seen.add(member.name)
            entry = manifest["files"][member.name]
            if entry["storage"] != name:
                raise RuntimeError("Evidence bundle/path mismatch: " + member.name)
            data = archive.extractfile(member).read()
            if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise RuntimeError("Evidence member identity mismatch: " + member.name)
            target = ROOT / member.name
            if target.exists() and (not target.is_file() or target.read_bytes() != data):
                raise RuntimeError("Refusing to overwrite different content: " + str(target))
            staged.append((target, data))
    for target, data in staged:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            restored += 1
for name, expected in manifest["files"].items():
    path = ROOT / name
    raw = path.read_bytes()
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise RuntimeError("Checkpoint file identity mismatch: " + name)
print(json.dumps(dict(restored=restored, verified_files=len(manifest["files"]),
    verified_bundles=len(manifest["bundles"]), scope=manifest["scope"])))
