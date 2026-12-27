"""Restore byte-identical scientific artifacts from bounded Git blobs."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def within(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("relative artifact path required")
    path = (root / relative).resolve()
    path.relative_to(root)
    return path


def restore(check_only=False):
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "EVIDENCE_STORAGE.json").read_bytes())
    if manifest["schema"] != "hepta.ndu.evidence-storage.v1":
        raise ValueError("unsupported storage schema")
    seen = set()
    for entry in manifest["entries"]:
        target = within(root, entry["logical_path"])
        if target in seen:
            raise ValueError("duplicate logical artifact")
        seen.add(target)
        size = entry["original_bytes"]
        if type(size) is not int or not 0 <= size <= 512 * 1024 * 1024:
            raise ValueError("unsupported restored size")
        chunks = []
        for part in entry["parts"]:
            raw = within(root, part["path"]).read_bytes()
            if len(raw) != part["bytes"] or len(raw) > 512000 or sha(raw) != part["sha256"]:
                raise ValueError("stored part identity mismatch")
            chunks.append(raw)
        stored = b"".join(chunks)
        if len(stored) != entry["stored_bytes"] or sha(stored) != entry["stored_sha256"]:
            raise ValueError("assembled identity mismatch")
        if entry["codec"] == "gzip":
            with gzip.GzipFile(fileobj=io.BytesIO(stored)) as stream:
                original = stream.read(size + 1)
        elif entry["codec"] == "identity":
            original = stored
        else:
            raise ValueError("unsupported codec")
        if len(original) != size or sha(original) != entry["original_sha256"]:
            raise ValueError("original scientific bytes mismatch")
        if target.exists():
            current = target.read_bytes()
            if len(current) != size or sha(current) != entry["original_sha256"]:
                raise ValueError("existing file differs; refusing overwrite")
            status = "verified existing"
        elif check_only:
            status = "verified stored bytes"
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(original)
            status = "restored"
        print(f"{status}: {entry['logical_path']} ({size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    restore(parser.parse_args().check_only)
