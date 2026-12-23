"""Verify and join exact byte parts of the complete original experiment ZIP."""
import argparse
import hashlib
import json
from pathlib import Path


def reassemble(directory, output):
    manifest = json.loads((directory / "ARCHIVE_PARTS.json").read_text())
    chunks, offset = [], 0
    for part in manifest["parts"]:
        if Path(part["name"]).name != part["name"] or part["offset"] != offset:
            raise ValueError("Invalid part name or offset")
        raw = (directory / part["name"]).read_bytes()
        if len(raw) != part["bytes"] or hashlib.sha256(raw).hexdigest() != part["sha256"]:
            raise ValueError("Archive part identity differs: " + part["name"])
        chunks.append(raw)
        offset += len(raw)
    archive = b"".join(chunks)
    if len(archive) != manifest["archive_bytes"] or hashlib.sha256(archive).hexdigest() != manifest["archive_sha256"]:
        raise ValueError("Complete archive identity differs")
    if output.exists():
        if output.read_bytes() != archive:
            raise FileExistsError("An existing different file will not be overwritten")
    else:
        with output.open("xb") as stream:
            stream.write(archive)
    return dict(verified=True, bytes=len(archive), sha256=manifest["archive_sha256"], output=str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    print(json.dumps(reassemble(root, args.output or root / "benchmark_results.zip")))
