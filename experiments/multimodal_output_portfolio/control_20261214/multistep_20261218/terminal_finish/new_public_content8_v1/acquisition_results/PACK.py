"""Preserve actual acquired image bytes; no imports or neural forward."""
import hashlib
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-public8-cba1d351-20261218-v1")
def sha(data):
    return hashlib.sha256(data).hexdigest()
def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

mdata = (ROOT / "MANIFEST.frozen.json").read_bytes()
adata = (ROOT / "ACQUISITION.json").read_bytes()
source = (ROOT / "ACQUIRE.executed.py").read_bytes()
if git_blob(mdata) != "cba1d351c7dc6433596f774ea05888108f94700f":
    raise ValueError("Manifest differs")
if git_blob(source) != "f30a7d67d6ee2a5428fa099e21c073d5aba7a950":
    raise ValueError("Acquisition source differs")
if sha(adata) != "7981086b9a348b6a50550554e9eef495c0a4132c4cff1092a4269c19eb53e79a":
    raise ValueError("Acquisition original receipt differs")
m, a = json.loads(mdata), json.loads(adata)
if not a["complete"] or a["errors"] or a["request_count"] != 8 or a["old_content_byte_collisions"] != 0:
    raise ValueError("Successful fixed acquisition required")
names = ["ACQUIRE.executed.py", "MANIFEST.frozen.json", "ACQUISITION.json"] + ["images/" + r["name"] for r in m["images"]]
if {str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()} != set(names):
    raise ValueError("Unexpected namespace file")
payload, members = {}, {}
for name in sorted(names):
    p = ROOT / name
    if not stat.S_ISREG(p.lstat().st_mode):
        raise ValueError("Only original regular files")
    data = p.read_bytes()
    payload[name] = data
    members[name] = {"bytes": len(data), "sha256": sha(data)}
for image, row in zip(m["images"], a["rows"], strict=True):
    member = members["images/" + image["name"]]
    if row["name"] != image["name"] or row["state"] != "validated" or member["sha256"] != image["sha256"] or member["bytes"] != row["bytes"]:
        raise ValueError("Image binding mismatch")
if sum(members["images/" + r["name"]]["bytes"] for r in m["images"]) != 3162916:
    raise ValueError("Actual original image size mismatch")
archive = ROOT / "ORIGINAL_ASSETS.zip"
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as z:
    for name, data in payload.items():
        info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        info.create_system = 3
        z.writestr(info, data)
with zipfile.ZipFile(archive) as z:
    if z.testzip() is not None or set(z.namelist()) != set(payload):
        raise ValueError("Archive CRC/member mismatch")
    for name, data in payload.items():
        if z.read(name) != data or (ROOT / name).read_bytes() != data:
            raise ValueError("Original bytes changed")
archive_data = archive.read_bytes()
report = {"schema": "public8-original-asset-archive-v1", "files": members, "members": len(members),
          "archive": str(archive), "archive_bytes": len(archive_data),
          "archive_sha256": sha(archive_data), "archive_git_blob": git_blob(archive_data),
          "all_raw_members_unchanged": True, "all_member_crc_and_bytes_verified": True,
          "model_or_metric_reexecution": False}
with (ROOT / "ORIGINAL_ASSETS_MANIFEST.json").open("x") as stream:
    stream.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
print(json.dumps(report, sort_keys=True))
