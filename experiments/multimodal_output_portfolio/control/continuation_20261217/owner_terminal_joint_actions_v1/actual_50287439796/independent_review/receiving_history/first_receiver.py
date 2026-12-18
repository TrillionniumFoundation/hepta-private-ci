import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import urllib.request
import zipfile

root = Path(__file__).resolve().parent
request = json.loads((root / "DOWNLOAD.private.json").read_text())
with urllib.request.urlopen(request["download_url"], timeout=30) as response:
    raw = response.read(request["expected_bytes"] + 1)
if len(raw) != request["expected_bytes"] or hashlib.sha256(raw).hexdigest() != request["expected_sha256"]:
    raise ValueError("artifact identity mismatch")
with (root / "original_artifact.zip").open("xb") as output:
    output.write(raw)
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    members = archive.infolist()
    if len(members) > 256 or sum(member.file_size for member in members) > 67108864:
        raise ValueError("archive exceeded receiving bounds")
    names = set()
    for member in members:
        path = PurePosixPath(member.filename)
        if path.is_absolute() or ".." in path.parts or member.filename in names:
            raise ValueError("unsafe or duplicate member")
        if ((member.external_attr >> 16) & 0o170000) == 0o120000:
            raise ValueError("symlink member")
        names.add(member.filename)
    bad = archive.testzip()
    if bad is not None:
        raise ValueError("CRC failure: " + bad)
    manifest = [{"name": member.filename, "bytes": member.file_size, "compressed": member.compress_size} for member in members]
with (root / "ZIP_MEMBERS.json").open("x") as output:
    output.write(json.dumps(manifest, indent=2) + "\n")
print(json.dumps({"zip_bytes": len(raw), "zip_sha256": hashlib.sha256(raw).hexdigest(), "members": manifest}))
