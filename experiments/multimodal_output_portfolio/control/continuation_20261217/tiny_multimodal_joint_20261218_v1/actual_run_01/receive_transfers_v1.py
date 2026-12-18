import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parent
cfg = json.loads((ROOT / "TRANSFERS.json").read_text())
received = ROOT / "received"
received.mkdir(exist_ok=True)
result = {"schema": "hepta.tiny.exact-transfer-reception.v1", "files": [], "scientific_replays": 0}

def write_exact(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if not path.is_file() or path.is_symlink() or path.read_bytes() != raw:
            raise ValueError("existing output identity mismatch")
    else:
        with path.open("xb") as f:
            f.write(raw)

for e in cfg["entries"]:
    chunks, cursor, version = [], 0, e["chunks"][0]["payload"]["version"]
    for index, item in enumerate(e["chunks"]):
        p = item["payload"]
        if json.loads(item["original_tool_text"]) != p:
            raise ValueError("original transfer wrapper mismatch")
        raw = base64.b64decode(p["data_base64"], validate=True)
        if (p["offset"] != cursor or p["version"] != version or p["size"] != e["expected_bytes"]
                or p["next_offset"] != cursor + len(raw)
                or hashlib.sha256(raw).hexdigest() != p["chunk_sha256"]
                or p["eof"] != (p["next_offset"] == e["expected_bytes"])):
            raise ValueError("chunk continuity, version or hash")
        cursor += len(raw)
        chunks.append(raw)
    raw = b"".join(chunks)
    if len(raw) != e["expected_bytes"] or hashlib.sha256(raw).hexdigest() != e["expected_sha256"]:
        raise ValueError("complete file identity")
    path = PurePosixPath(e["name"])
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe output name")
    write_exact(received / e["name"], raw)
    result["files"].append({"name": e["name"], "bytes": len(raw), "sha256": e["expected_sha256"], "chunks": len(chunks)})

with zipfile.ZipFile(received / "tiny_multimodal_bundle.zip") as z:
    members, seen = z.infolist(), set()
    if len(members) > 32 or sum(p.file_size for p in members) > 1048576:
        raise ValueError("archive bounded inspection")
    for p in members:
        name = PurePosixPath(p.filename)
        if name.is_absolute() or ".." in name.parts or p.filename in seen or p.is_dir():
            raise ValueError("unsafe member")
        if ((p.external_attr >> 16) & 0o170000) == 0o120000:
            raise ValueError("symlink member")
        seen.add(p.filename)
    if z.testzip() is not None:
        raise ValueError("archive CRC")
    manifest_raw = z.read("artifact_manifest.json")
    manifest = json.loads(manifest_raw)
    if set(manifest) != seen - {"artifact_manifest.json"}:
        raise ValueError("complete manifest membership")
    for name, expected in manifest.items():
        raw = z.read(name)
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("original manifest identity")
        write_exact(ROOT / "originals" / name, raw)
    write_exact(ROOT / "originals/artifact_manifest.json", manifest_raw)
    result["zip_members"] = [{"name": p.filename, "bytes": p.file_size} for p in members]
    result["manifest_verified_files"] = len(manifest)

raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
write_exact(ROOT / "RECEIVING_V1.json", raw)
print(json.dumps(result, ensure_ascii=False))
s = json.loads((ROOT / "originals/summary.json").read_text())
print(json.dumps({"summary_keys": list(s), "summary": s}, ensure_ascii=False))
