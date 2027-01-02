"""Copy only pinned public upstream bytes needed by the frozen experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def main():
    module = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=module.parents[2])
    parser.add_argument("--destination", type=Path, default=module/"source/hepta-private-ci")
    args = parser.parse_args()
    manifest = json.loads((module/"UPSTREAM_IDENTITY.json").read_text())
    source, destination = args.repository.resolve(), args.destination.resolve()
    pending = []
    for spec in manifest["files"]:
        path = spec["path"]
        existing = source/path
        raw = existing.read_bytes() if existing.is_file() else b""
        if blob(raw) != spec["sha"]:
            result = subprocess.run(["git", "-C", str(source), "show",
                                     manifest["source_commit"]+":"+path], capture_output=True)
            if result.returncode:
                raise ValueError("pinned public source is unavailable locally: "+path)
            raw = result.stdout
        if blob(raw) != spec["sha"] or hashlib.sha256(raw).hexdigest() != spec["sha256"]:
            raise ValueError("pinned source identity mismatch: "+path)
        target = destination/path
        if target.exists() and target.read_bytes() != raw:
            raise ValueError("refusing to overwrite different destination bytes: "+str(target))
        pending.append((target, raw))
    written = 0
    for target, raw in pending:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(raw)
            written += 1
    print(json.dumps({"source_commit": manifest["source_commit"], "files_verified": len(pending),
                      "files_created": written, "destination": str(destination)}))


if __name__ == "__main__":
    main()
