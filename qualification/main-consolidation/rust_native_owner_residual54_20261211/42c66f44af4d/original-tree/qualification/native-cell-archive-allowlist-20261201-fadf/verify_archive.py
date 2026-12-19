"""Verify the intentional original archive; does not execute or score models."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile

RELATIVE = "qualification/dense-retention-20261130/EXECUTION_RUN_46531793726.zip"
ZIP_SHA256 = "f7e3b4c315494d1b601f3be1421254055df4550f9430198d9f8ffc82d5bc6c39"
ZIP_BLOB = "49129c2ec496f4b800d63b7f61794ce6f36c42ed"
MANIFEST_SHA256 = "f46df34aa5258b097e70b7194d86921fa8210b01a37d388e68b7aa3ef71d9326"

def verify(root):
    path = root / RELATIVE
    raw = path.read_bytes()
    assert len(raw) == 602017
    assert hashlib.sha256(raw).hexdigest() == ZIP_SHA256
    assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == ZIP_BLOB
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == 318
        assert all(not name.startswith("/") and ".." not in Path(name).parts for name in names)
        manifest_raw = archive.read("MANIFEST.json")
        assert hashlib.sha256(manifest_raw).hexdigest() == MANIFEST_SHA256
        manifest = json.loads(manifest_raw)
        assert len(manifest) == 317 and set(names) == set(manifest) | {"MANIFEST.json"}
        for name, expected in manifest.items():
            content = archive.read(name)
            assert len(content) == expected["bytes"], name
            assert hashlib.sha256(content).hexdigest() == expected["sha256"], name
    return {
        "path": RELATIVE, "bytes": len(raw), "sha256": ZIP_SHA256,
        "git_blob": ZIP_BLOB, "manifest_sha256": MANIFEST_SHA256,
        "members": 318, "manifest_entries": 317, "all_manifest_entries_verified": True,
        "new_model_execution": False, "model_selection_or_score_recalculation": False,
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.repository), indent=2, sort_keys=True))
