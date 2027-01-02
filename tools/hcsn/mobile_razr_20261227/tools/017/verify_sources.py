#!/usr/bin/env python3
"""Verify the source-only publication inventory without external build inputs."""
import hashlib
import json
from pathlib import Path


def main():
    mobile = Path(__file__).resolve().parents[2]
    manifest = json.loads((mobile / "PUBLIC_SOURCE_MANIFEST.json").read_text())
    seen = set()
    for item in manifest["source_records"]:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts or str(relative) in seen:
            raise ValueError("invalid inventory path")
        seen.add(str(relative))
        path = mobile / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular source file required: " + str(relative))
        raw = path.read_bytes()
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("source changed: " + str(relative))
    actual = {p.relative_to(mobile).as_posix() for p in mobile.rglob("*") if p.is_file()
              and "__pycache__" not in p.parts
              and p.name not in ("PUBLIC_SOURCE_MANIFEST.json", "PUBLICATION_VALIDATION.json")}
    if actual != seen:
        raise ValueError("unlisted or missing publication file")
    print(json.dumps({"passed": True, "files": len(seen), "phone_calls": 0,
                      "full_source_build": False}))


if __name__ == "__main__":
    main()
