"""Verify exact public profile bytes without importing or executing that profile."""
import argparse
import hashlib
import json
from pathlib import Path
import stat

EXPECTED_CAPSULE_SHA256 = "81f28bde0839116b0bd51e16e8490ef23e7f296a67c28647acda319475608f0e"
EXPECTED_PROFILE_SHA256 = "29979a1f0d4d8ec2541268bb3d4c567b816b67da38e2f5cdd52f9554e20e8eb9"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(capsule_path, root):
    raw = capsule_path.read_bytes()
    if len(raw) > 1024 * 1024 or sha(raw) != EXPECTED_CAPSULE_SHA256:
        raise ValueError("fixed complete source capsule differs")
    value = json.loads(raw)
    if value["schema"] != "hepta.composite-research-store.retry-fsync-profile.v1" or value["count"] != 30:
        raise ValueError("profile capsule schema/count")
    root = root.resolve(strict=True)
    expected = {}
    for row in value["files"]:
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() in expected:
            raise ValueError("confined unique source path")
        path = root / relative
        if not path.parent.resolve().is_relative_to(root):
            raise ValueError("source parent escape")
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size != row["bytes"]:
            raise ValueError("bounded regular source")
        content = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
        if content != row["content"].encode() or sha(content) != row["sha256"] or blob != row["git_blob"]:
            raise ValueError("source byte identity mismatch")
        expected[relative.as_posix()] = sha(content)
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    if actual != set(expected):
        raise ValueError("extra or missing profile source")
    protocol_raw = (root / "frozen_v1/STORE_PROTOCOL.json").read_bytes()
    if sha(protocol_raw) != EXPECTED_PROFILE_SHA256:
        raise ValueError("actual frozen profile identity")
    protocol = json.loads(protocol_raw)
    for group in ("sources", "frozen_inputs"):
        for relative, digest in protocol[group].items():
            if expected.get(relative) != digest:
                raise ValueError("default frozen identity differs from actual source")
    for relative, digest in protocol["bundle_source_pins"].items():
        if expected.get(relative) != digest:
            raise ValueError("bundle source pin mismatch")
    return dict(files=len(expected), profile_sha256=EXPECTED_PROFILE_SHA256,
                capsule_sha256=sha(raw), source_sha256=expected,
                models_executed=0, python_profile_imported=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capsule", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.capsule, args.root), sort_keys=True))


if __name__ == "__main__":
    main()
