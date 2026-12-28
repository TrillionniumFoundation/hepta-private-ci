#!/usr/bin/env python3
"""Extract a pinned UTF-8 evidence envelope to a fresh directory; execute nothing."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys


def check(condition, message):
    if not condition:
        raise ValueError(message)


def pin(body, expected):
    check(len(body) == expected["bytes"], "byte length mismatch")
    check(hashlib.sha256(body).hexdigest() == expected["sha256"], "SHA256 mismatch")


def main():
    check(len(sys.argv) == 3, "usage: extract_utf8_envelope.py ENVELOPE.json NEW_DIRECTORY")
    envelope_path = Path(sys.argv[1])
    check(envelope_path.stat().st_size <= 128 * 1024 * 1024, "envelope size cap")
    envelope = json.loads(envelope_path.read_text(encoding="utf-8"))
    check(envelope["schema"] == "hepta.lossless-utf8-envelope.v1", "envelope schema")
    raw = envelope["content"].encode("utf-8")
    pin(raw, envelope)
    bundle = json.loads(raw)
    members = bundle.get("payloads") or bundle.get("members") or bundle.get("files")
    check(isinstance(members, list) and 1 <= len(members) <= 4096, "member list cap")
    decoded, names, total = [], set(), 0
    for member in members:
        name = member["name"]
        path = Path(name)
        check(isinstance(name, str) and name and not path.is_absolute(), "relative member")
        check("\\" not in name and all(p not in ("", ".", "..") for p in name.split("/")),
              "canonical member components")
        check(name not in names, "duplicate member")
        names.add(name)
        encoding = member.get("encoding", "utf-8")
        check(encoding in ("utf-8", "base64"), "member encoding")
        body = (member["content"].encode("utf-8") if encoding == "utf-8"
                else base64.b64decode(member["content"], validate=True))
        pin(body, member)
        total += len(body)
        check(total <= 128 * 1024 * 1024, "decoded byte cap")
        decoded.append((path, body))
    destination = Path(sys.argv[2]).absolute()
    check(destination.parent.resolve(strict=True) == destination.parent,
          "destination parent must be canonical")
    check(not destination.exists() and not destination.is_symlink(), "fresh destination required")
    os.umask(0o077)
    destination.mkdir(mode=0o700)
    for path, body in decoded:
        target = destination / path
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(body)
    print(json.dumps({"complete": True, "directory": str(destination),
                      "members": len(decoded), "bytes": total, "executed_members": 0}))


if __name__ == "__main__":
    main()
