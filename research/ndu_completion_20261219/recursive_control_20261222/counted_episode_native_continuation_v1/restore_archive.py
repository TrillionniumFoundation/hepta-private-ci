#!/usr/bin/env python3
"""Restore verified original evidence bytes into a new directory."""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath

def safe_child(root, relative):
    item = PurePosixPath(relative)
    if item.is_absolute() or not item.parts or any(p in ("", ".", "..") for p in item.parts):
        raise ValueError("unsafe archive path")
    return root.joinpath(*item.parts)

def check(data, size, digest, label):
    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("archive mismatch: " + label)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory; must not exist")
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    manifest = json.loads((source / "ARCHIVE.json").read_text(encoding="utf-8"))
    if manifest["schema"] != "hepta.ndu.exact-base64-archive.v1":
        raise ValueError("unknown archive schema")
    restored = []
    names = set()
    for item in manifest["originals"]:
        if item["name"] in names:
            raise ValueError("duplicate original")
        names.add(item["name"])
        data = bytearray()
        for part in item["parts"]:
            encoded = safe_child(source, part["path"]).read_bytes()
            check(encoded, part["encoded_bytes"], part["encoded_sha256"], part["path"])
            if not encoded.endswith(b"\n") or encoded.count(b"\n") != 1:
                raise ValueError("unexpected base64 framing")
            decoded = base64.b64decode(encoded[:-1], validate=True)
            if len(data) != part["offset"]:
                raise ValueError("noncontiguous archive")
            check(decoded, part["bytes"], part["sha256"], part["path"])
            data.extend(decoded)
        check(data, item["bytes"], item["sha256"], item["name"])
        safe_child(args.output, item["name"])
        restored.append((item["name"], bytes(data)))
    args.output.mkdir(parents=False, exist_ok=False)
    for name, data in restored:
        destination = safe_child(args.output, name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as handle:
            handle.write(data)
    print(json.dumps({"originals": len(restored),
                      "bytes": sum(len(data) for _, data in restored),
                      "verified_before_output": True}, sort_keys=True))

if __name__ == "__main__":
    main()
