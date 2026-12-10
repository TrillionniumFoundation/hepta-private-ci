"""Restore SHA-bound audit data to its original relative layout; execute nothing."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new, absent output directory")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / "followup-20261209/CURATION.json").read_text())
    if args.output.exists() or args.output.is_symlink():
        raise SystemExit("Output must be a new absent directory")
    checked = []
    seen = set()
    for item in manifest["files"]:
        source = Path(item["source"])
        destination = Path(item["destination"])
        if source.is_absolute() or destination.is_absolute() or ".." in source.parts or ".." in destination.parts:
            raise ValueError("Manifest path escapes its root")
        if source in seen:
            raise ValueError("Duplicate original path")
        seen.add(source)
        retained = root / destination
        if retained.is_symlink() or not retained.is_file() or not retained.resolve().is_relative_to(root):
            raise ValueError("Invalid retained file")
        data = retained.read_bytes()
        if len(data) != item["stored_bytes"] or hashlib.sha256(data).hexdigest() != item["stored_sha256"]:
            raise ValueError("Stored bytes differ: " + str(destination))
        original = gzip.decompress(data) if item["encoding"] == "gzip" else data
        if len(original) != item["original_bytes"] or hashlib.sha256(original).hexdigest() != item["original_sha256"]:
            raise ValueError("Original bytes differ: " + str(source))
        checked.append((source, original))
    args.output.mkdir(parents=True, exist_ok=False)
    for source, original in checked:
        target = args.output / source
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as handle:
            handle.write(original)
    print(json.dumps({"restored_files": len(checked), "executed_source_files": 0}))


if __name__ == "__main__":
    main()
