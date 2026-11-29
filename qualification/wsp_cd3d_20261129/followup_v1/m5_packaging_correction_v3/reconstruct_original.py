#!/usr/bin/env python3
"""Reconstruct one recorded original byte stream without executing its contents."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

def require(ok, message):
    if not ok:
        raise ValueError(message)

def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--repository-root", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.repository_root).resolve(strict=True)
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    require(manifest["schema"] == "hepta.wsp.packaging-correction.v3", "manifest schema")
    matches = [g for g in manifest["groups"] if g["name"] == args.group]
    require(len(matches) == 1, "one exact named group")
    group = matches[0]
    require(group["whole_reconstructed_bytes"] <= 4 * 1024 * 1024, "original byte bound")
    result = bytearray()
    for part in group["parts"]:
        relative = Path(part["path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "confined part path")
        path = (root / relative).resolve(strict=True)
        require(path.is_relative_to(root), "part escaped repository")
        raw = path.read_bytes()
        require(len(raw) == part["bytes"] <= 512000, "stored byte size")
        require(hashlib.sha256(raw).hexdigest() == part["sha256"], "stored SHA256")
        require(part["decoded_offset"] == len(result), "ordered contiguous byte range")
        if part["encoding"] == "identity-utf8":
            decoded = raw
        else:
            require(part["encoding"] == "base64", "part encoding")
            require(raw.endswith(b"\n") and b"\n" not in raw[:-1] and b"\r" not in raw, "one canonical base64 line")
            decoded = base64.b64decode(raw[:-1], validate=True)
        require(len(decoded) == part["decoded_bytes"], "decoded byte size")
        require(hashlib.sha256(decoded).hexdigest() == part["decoded_sha256"], "decoded SHA256")
        result.extend(decoded)
    require(len(result) == group["whole_reconstructed_bytes"], "whole byte size")
    require(hashlib.sha256(result).hexdigest() == group["whole_reconstructed_sha256"], "whole SHA256")
    target = Path(args.output)
    with target.open("xb") as out:
        out.write(result)
    print(json.dumps({"group": args.group, "bytes": len(result), "sha256": hashlib.sha256(result).hexdigest(), "output": str(target)}))

if __name__ == "__main__":
    main()
