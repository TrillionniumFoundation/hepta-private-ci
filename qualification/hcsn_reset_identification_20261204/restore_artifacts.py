"""Restore exact research artifacts split to satisfy the repository blob limit."""
import hashlib
import json
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parent


def local_path(name):
    path = (ROOT / name).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Artifact path escapes this package")
    return path


def checked_bytes(record):
    data = local_path(record["path"]).read_bytes()
    if len(data) != record["bytes"]:
        raise ValueError(f"Wrong byte count: {record['path']}")
    if hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Wrong SHA256: {record['path']}")
    return data


def main():
    manifest = json.loads((ROOT / "SPLIT_ARTIFACTS.json").read_text())
    if manifest["version"] != 1:
        raise ValueError("Unsupported split format")
    for record in manifest["artifacts"]:
        data = b"".join(checked_bytes(part) for part in record["parts"])
        if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Reassembled artifact does not match: {record['path']}")
        target = local_path(record["path"])
        if target.exists():
            checked_bytes(record)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
                temporary = Path(out.name)
                out.write(data)
            try:
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
        print(f"Verified {record['bytes']} bytes: {record['path']}")


if __name__ == "__main__":
    main()
