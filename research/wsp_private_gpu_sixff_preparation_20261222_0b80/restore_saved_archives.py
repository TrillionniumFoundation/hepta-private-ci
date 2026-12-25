"""Reassemble and verify saved evidence only; never imports a scientific target."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
INDEX = json.loads((ROOT / "ARCHIVE_PARTS.json").read_text())
for archive in INDEX["archives"]:
    blocks = []
    for part in archive["parts"]:
        name = part["filename"]
        assert Path(name).name == name
        raw = (ROOT / "archives" / name).read_bytes()
        assert len(raw) == part["bytes"]
        assert hashlib.sha256(raw).hexdigest() == part["sha256"]
        blocks.append(raw)
    raw = b"".join(blocks)
    assert len(raw) == archive["bytes"]
    assert hashlib.sha256(raw).hexdigest() == archive["sha256"]
    target = ROOT / archive["filename"]
    if target.exists():
        assert target.read_bytes() == raw
    else:
        with target.open("xb") as handle:
            handle.write(raw)
    with zipfile.ZipFile(target) as handle:
        manifest = json.loads(handle.read("MANIFEST.json"))
        for item in manifest["files"]:
            obj = handle.read("objects/" + item["sha256"])
            assert len(obj) == item["bytes"]
            assert hashlib.sha256(obj).hexdigest() == item["sha256"]
    print(archive["filename"], archive["sha256"], len(manifest["files"]))
