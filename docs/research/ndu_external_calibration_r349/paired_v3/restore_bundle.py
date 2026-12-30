"""Restore one retained V3 package into an absent directory; execute no candidate."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

EXPECTED = {
    "source": (383415, "ebc97ad00b1d8d8cf925502fad338ef280bbcc793ed6342841a148a2914afc3f"),
    "actual": (405673, "9bfa19b4d992ad7c7f4dc9ad9e7c3766b400868ad5b35f3636f0b0a33c9b85c5"),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=EXPECTED)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    raw = args.bundle.read_bytes()
    identity = (len(raw), hashlib.sha256(raw).hexdigest())
    if identity != EXPECTED[args.kind]:
        raise ValueError("complete original bundle identity mismatch")
    package = json.loads(raw.decode("utf-8"))
    prepared = []
    seen = set()
    for member in package["files"]:
        name = member["filename"]
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
            raise ValueError("unsafe member path")
        if not relative.parts or name in seen or str(relative) != name:
            raise ValueError("noncanonical or duplicate member path")
        seen.add(name)
        content = member["content"].encode("utf-8")
        if len(content) != member["bytes"] or hashlib.sha256(content).hexdigest() != member["sha256"]:
            raise ValueError("complete member identity mismatch: " + name)
        prepared.append((relative.parts, content))
    args.destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    for parts, content in prepared:
        target = args.destination.joinpath(*parts)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if target.read_bytes() != content:
            raise ValueError("whole restored member mismatch")
    print(json.dumps({"kind": args.kind, "members": len(prepared),
                      "candidate_executed": False, "destination": str(args.destination)}))


if __name__ == "__main__":
    main()
