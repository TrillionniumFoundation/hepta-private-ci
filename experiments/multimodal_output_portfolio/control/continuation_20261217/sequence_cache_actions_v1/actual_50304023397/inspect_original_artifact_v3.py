"""Inspect the already received archive, including its five workflow records."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

root = Path("/dev/shm/hepta-ndu-cache-50304023397")
raw = (root / "original_artifact.zip").read_bytes()
def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

if len(raw) != 971966 or hashlib.sha256(raw).hexdigest() != "6ad30b2799308dd0b1c26cce1cfd0cf09eaacabeb0cb5bd2548f6ab775b4d99e":
    raise ValueError("platform artifact identity")
outer = {"setup/rustup.stderr", "setup/rustup.stdout", "workflow_metadata.sha256", "workflow_context.json", "workflow_steps.json"}
inventory = {}
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    entries = archive.infolist()
    if len(entries) != 187 or sum(item.file_size for item in entries) != 3667037:
        raise ValueError("observed complete archive shape")
    for item in entries:
        path = PurePosixPath(item.filename)
        if item.is_dir() or path.is_absolute() or ".." in path.parts or str(path) != item.filename or item.filename in inventory:
            raise ValueError("member path")
        if item.flag_bits & 1 or ((item.external_attr >> 16) & 0o170000) == 0o120000 or item.file_size > 8 * 1024**2:
            raise ValueError("member type or bounds")
        if not item.filename.startswith("gate/") and item.filename not in outer:
            raise ValueError("unobserved outer member")
        data = archive.read(item)
        if len(data) != item.file_size:
            raise ValueError("complete member length")
        inventory[item.filename] = identity(data)
        target = root / "complete_originals" / item.filename
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            if target.read_bytes() != data:
                raise ValueError("existing original differs")
        else:
            with target.open("xb") as stream:
                stream.write(data)
manifest = json.loads((root / "complete_originals/gate/artifact_manifest.json").read_bytes())
if {name[5:] for name in inventory if name.startswith("gate/")} != set(manifest["files"]) | {"artifact_manifest.json"}:
    raise ValueError("complete gate manifest membership")
for name, expected in manifest["files"].items():
    if identity((root / "complete_originals/gate" / name).read_bytes()) != expected:
        raise ValueError("original gate member identity")
for line in (root / "complete_originals/workflow_metadata.sha256").read_text().splitlines():
    expected, name = line.split(maxsplit=1)
    name = name.lstrip("*")
    expected_prefix = "/home/runner/work/_temp/ndu-sequence-cache-engineering/"
    if not name.startswith(expected_prefix):
        raise ValueError("workflow checksum origin")
    name = name[len(expected_prefix):]
    if name not in outer or inventory[name]["sha256"] != expected:
        raise ValueError("workflow metadata hash")
receipt = json.loads((root / "complete_originals/gate/execution_receipt.json").read_bytes())
report = {"schema": "hepta.cache.original-artifact-inspection.v3", "artifact_id": 17237429060, "run_id": 50304023397, "artifact": identity(raw), "members": inventory, "member_count": len(inventory), "raw_member_bytes": 3667037, "all_crc_and_declared_hashes_match": True, "gate_members": 182, "outer_members": 5, "science_reexecuted": False, "original_receipt": inventory["gate/execution_receipt.json"], "actual_error": receipt["error"], "actual_test_phase": receipt["phases"]["just_test"], "source_commit": receipt["source_commit"], "source_tree": receipt["source_tree"], "gate_passed": receipt["gate_passed"], "earlier_receive_failures": ["remote reader assumed root receipt", "local reader assumed all files under gate prefix", "first local URL expired before download", "workflow hashes initially assumed relative paths; exact recorded origin now matched"]}
with (root / "ROOT_RECEPTION_V3.json").open("x") as stream:
    stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
print(json.dumps({"members": len(inventory), "all_crc_and_hashes_match": True, "gate_passed": report["gate_passed"], "actual_error": report["actual_error"], "source_commit": report["source_commit"]}))
