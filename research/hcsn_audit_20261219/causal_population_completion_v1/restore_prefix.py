"""Restore the exact original successful prefix from its already published archive."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

ROOT = Path(__file__).resolve().parent
MANIFEST_SHA256 = "0ea43e9012e197c5f974ea4d1ece62e8a5e130be53efb5f0c17151482961e735"


def restore(archive_path):
    raw = (ROOT / "ORIGINAL_PREFIX_MEMBERS.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Prefix manifest identity differs")
    manifest = json.loads(raw)
    data = archive_path.read_bytes()
    if (len(data) != manifest["original_archive_bytes"]
            or hashlib.sha256(data).hexdigest() != manifest["original_archive_sha256"]):
        raise ValueError("Original archive identity differs")
    written, existing = [], []
    with tarfile.open(archive_path, "r:gz") as archive:
        for row in manifest["files"]:
            relative = Path(row["file"])
            if relative.parts != ("recovered_prefix", relative.name):
                raise ValueError("Unexpected prefix path")
            target = ROOT / relative
            target.parent.mkdir(exist_ok=True)
            if target.parent.is_symlink() or target.is_symlink():
                raise ValueError("Symlink target is not a restored original")
            member = archive.getmember("results_original_v1/" + relative.name)
            if not member.isfile():
                raise ValueError("Original member is not a regular file")
            payload = archive.extractfile(member).read()
            if len(payload) != row["bytes"] or hashlib.sha256(payload).hexdigest() != row["sha256"]:
                raise ValueError("Original member identity differs")
            if target.exists():
                if not target.is_file() or target.read_bytes() != payload:
                    raise ValueError("Existing target differs; no overwrite")
                existing.append(row["file"])
            else:
                with target.open("xb") as handle:
                    handle.write(payload)
                written.append(row["file"])
    return {"written": written, "existing_identical": existing,
            "producer_imports": 0, "producer_calls": 0,
            "original_qualification_passed": manifest["original_qualification_passed"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(restore(args.archive), indent=2))
