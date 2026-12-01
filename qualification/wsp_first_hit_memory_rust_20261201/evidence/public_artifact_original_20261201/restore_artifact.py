"""Reconstruct the original public CI ZIP from authenticated Git-backed chunks.
Usage: python3 -B restore_artifact.py NEW_OUTPUT.zip
This only restores bytes; it never executes an artifact member.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sys

def main():
    if len(sys.argv) != 2:
        raise ValueError("one create-only output path required")
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "ARTIFACT.json").read_bytes())
    if (manifest["schema"] != "hepta-original-public-artifact-chunks-v1"
            or manifest["status"] != "COMPLETE"
            or not manifest["decoded_whole_SHA_verified"]
            or manifest["original"]["bytes"] != 1225004
            or manifest["original"]["sha256"] != "64dde605c4871e0c1105df74983cd178cbb4d2322873402eadd3ea64bbfac100"
            or len(manifest["chunks"]) != 19):
        raise ValueError("fixed original artifact manifest")
    result = bytearray()
    for item in manifest["chunks"]:
        if not re.fullmatch(r"chunks/[0-9]{7}\.b64", item["path"]):
            raise ValueError("canonical chunk member")
        encoded = (root / item["path"]).read_bytes()
        if len(encoded) != item["base64_text_bytes"] or not encoded.endswith(b"\n"):
            raise ValueError("complete encoded member")
        raw = base64.b64decode(encoded[:-1], validate=True)
        if (item["offset"] != len(result) or len(raw) != item["bytes"]
                or hashlib.sha256(raw).hexdigest() != item["sha256"]):
            raise ValueError("gap-free chunk identity")
        result.extend(raw)
        if len(result) > 1225004:
            raise ValueError("original total size bound")
    if len(result) != 1225004 or hashlib.sha256(result).hexdigest() != manifest["original"]["sha256"]:
        raise ValueError("original whole ZIP SHA")
    os.umask(0o077)
    with Path(sys.argv[1]).open("xb") as stream:
        stream.write(result)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(status="RESTORED_BYTES_ONLY", bytes=len(result),
        sha256=manifest["original"]["sha256"], executable_members_run=0), sort_keys=True))

if __name__ == "__main__":
    main()
