"""Pack exact encoder artifacts without importing or evaluating their producer."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-encode-7581f7a7-81f0-v2")
EXPECTED_MANIFEST = "052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2"
OUT = ROOT / "ORIGINAL_ENCODER_RESULTS.zip"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(relative):
    path = ROOT / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError("Regular original artifact required")
    data = path.read_bytes()
    if len(data) > 16777216:
        raise ValueError("Finite individual artifact limit")
    return data
manifest_raw = read("results/artifact-manifest.json")
if sha(manifest_raw) != EXPECTED_MANIFEST:
    raise ValueError("Original encoder manifest changed")
manifest = json.loads(manifest_raw)
if manifest["complete"] is not True or len(manifest["files"]) != 19:
    raise ValueError("All nineteen actual original results required")
payloads = {"results/artifact-manifest.json": manifest_raw}
for row in manifest["files"]:
    rel = Path(row["path"])
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Strict relative result member")
    data = read("results/" + row["path"])
    if len(data) != row["bytes"] or sha(data) != row["sha256"]:
        raise ValueError("Original result identity changed")
    payloads["results/" + row["path"]] = data
for rel in ["LAUNCH.executed.py", "RUNTIME_LIMITS.json", "SOURCE_BINDING.json"]:
    payloads[rel] = read(rel)
binding = json.loads(payloads["SOURCE_BINDING.json"])
for name, expected in binding["source_git_blobs"].items():
    data = read("sources/" + name)
    if hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() != expected:
        raise ValueError("Executed source differs from its frozen original binding")
    payloads["sources/" + name] = data
if len(payloads) != 30 or sum(map(len, payloads.values())) > 16777216:
    raise ValueError("All original phase members within the bounded archive required")
with zipfile.ZipFile(OUT, "x", compression=zipfile.ZIP_STORED) as archive:
    for name, data in sorted(payloads.items()):
        entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, data)
with zipfile.ZipFile(OUT) as archive:
    if archive.testzip() is not None or set(archive.namelist()) != set(payloads):
        raise ValueError("Complete CRC/member coverage")
    for name, expected in payloads.items():
        if archive.read(name) != expected or read(name) != expected:
            raise ValueError("Original bytes changed during packaging")
raw = OUT.read_bytes()
report = {
    "schema": "new8-original-encoder-archive-v1", "archive": str(OUT),
    "archive_bytes": len(raw), "archive_sha256": sha(raw),
    "archive_git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    "members": len(payloads), "all_member_crc_and_bytes_verified": True,
    "all_original_members_unchanged": True, "array_interpretation": False,
    "model_or_quality_execution": False,
    "original_encoder_v1_history_remains_unknown": True,
    "files": {name: {"bytes": len(data), "sha256": sha(data)} for name, data in sorted(payloads.items())},
}
with (ROOT / "ORIGINAL_ENCODER_MANIFEST.json").open("x") as stream:
    json.dump(report, stream, indent=2, sort_keys=True)
    stream.write("\n")
print(json.dumps(report, sort_keys=True), flush=True)
