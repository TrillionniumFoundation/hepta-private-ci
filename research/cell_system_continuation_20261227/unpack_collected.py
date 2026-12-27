"""Verify collected artifact identity before bounded extraction for replay."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    for task in ("t1", "t2"):
        root = args.root / task
        name = "hepta_" + task + "_artifacts.tar.gz"
        receipt = json.loads((root / "CLOUD_RECEIPT.json").read_text())
        expected = receipt["artifact_manifest"][name]
        data = (root / name).read_bytes()
        if len(data) != expected["size"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
            raise ValueError("Collected artifact identity mismatch: " + task)
        output = root / "extracted"
        with tarfile.open(root / name) as archive:
            members = archive.getmembers()
            if len(members) > 512 or sum(member.size for member in members) > 16 * 1024 * 1024:
                raise ValueError("Archive exceeds this experiment's extraction limits")
            seen = set()
            for member in members:
                path = PurePosixPath(member.name)
                if path.is_absolute() or ".." in path.parts or member.name in seen:
                    raise ValueError("Invalid or duplicate archive path")
                if not (member.isdir() or member.isfile()):
                    raise ValueError("Only regular files and directories are accepted")
                seen.add(member.name)
            output.mkdir(exist_ok=False)
            for member in members:
                target = output / str(PurePosixPath(member.name))
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("xb") as stream:
                        stream.write(archive.extractfile(member).read())
        print(json.dumps({"experiment": task, "members": len(members), "sha256": expected["sha256"]}))

if __name__ == "__main__":
    main()
