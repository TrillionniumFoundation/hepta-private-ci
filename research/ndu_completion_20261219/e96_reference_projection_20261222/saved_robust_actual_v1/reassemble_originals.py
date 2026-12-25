"""Reconstruct the 17 original mixed96 robust diagnostic files from exact published byte parts."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

def relative(name):
    p = PurePosixPath(name)
    if p.is_absolute() or p.as_posix() != name or ".." in p.parts:
        raise ValueError("noncanonical relative path")
    return p

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    base = Path(__file__).resolve().parent
    spec = json.loads((base / "ORIGINALS.json").read_bytes())
    if spec["original_files"] != 17 or spec["original_bytes"] != 13171229:
        raise ValueError("fixed original inventory")
    args.output.mkdir()
    for name, original in sorted(spec["files"].items()):
        target = args.output / relative(name)
        digest, count = hashlib.sha256(), 0
        with target.open("xb") as stream:
            for part in original["parts"]:
                path = base / relative(part["path"])
                if path.resolve(strict=True) != path or path.stat().st_size > 1048576:
                    raise ValueError("part identity or extent")
                raw = path.read_bytes()
                if len(raw) != part["bytes"] or hashlib.sha256(raw).hexdigest() != part["sha256"]:
                    raise ValueError("part SHA: " + part["path"])
                stream.write(raw)
                digest.update(raw)
                count += len(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if count != original["bytes"] or digest.hexdigest() != original["sha256"]:
            raise ValueError("original SHA: " + name)
    fd = os.open(args.output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"original_files": 17, "original_bytes": 13171229,
                      "all_original_sha_equal": True}, sort_keys=True))

if __name__ == "__main__":
    main()
