"""Restore the content-addressed evidence archive into a new directory."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(args.archive) as z:
        manifest = json.loads(z.read("MANIFEST.json"))
        for row in manifest["files"]:
            path = PurePosixPath(row["path"])
            if path.is_absolute() or ".." in path.parts or not path.parts:
                raise ValueError("unsafe manifest path")
            data = z.read("blobs/" + row["sha256"])
            if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("artifact identity differs: " + row["path"])
            target = args.destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
    print(json.dumps({"restored_files": len(manifest["files"]), "hashes_checked": True}))


if __name__ == "__main__":
    main()
