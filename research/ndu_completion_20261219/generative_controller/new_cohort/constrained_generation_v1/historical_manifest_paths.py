"""Read the one relocated historical manifest without rewriting frozen evidence."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

MAP_PATH = Path(__file__).with_name("HISTORICAL_PATH_RELOCATIONS.json")
SCHEMA = "hepta.ndu.historical-path-relocation.v1"


def read_bound(root, relative, size, digest):
    relative = PurePosixPath(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("historical path must remain repository-relative")
    root = Path(root).resolve()
    path = root.joinpath(*relative.parts)
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError("historical path escapes the selected repository")
    if not path.is_file() or path.stat().st_size != size:
        raise ValueError("historical payload size or file type differs")
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("historical payload identity differs")
    return raw


def load_relocation():
    mapping = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    if mapping["schema"] != SCHEMA:
        raise ValueError("unsupported historical relocation schema")
    if mapping["original_path"].casefold() == mapping["storage_path"].casefold():
        raise ValueError("relocation must remove the filename case collision")
    return mapping


def read_frozen_entry(repo_root, entry):
    """Resolve only this exact historical entry; other frozen entries stay unchanged."""
    mapping = load_relocation()
    expected = (mapping["original_path"], mapping["bytes"], mapping["sha256"])
    actual = (entry["path"], entry["bytes"], entry["sha256"])
    if actual != expected:
        raise ValueError("entry is not the exact relocated historical manifest")
    return read_bound(
        repo_root, mapping["storage_path"], mapping["bytes"], mapping["sha256"]
    )


def verify(repo_root):
    mapping = load_relocation()
    peer = mapping["unchanged_peer"]
    read_bound(repo_root, peer["path"], peer["bytes"], peer["sha256"])
    references = []
    for reference in mapping["historical_references"]:
        raw = read_bound(
            repo_root, reference["path"], reference["bytes"], reference["sha256"]
        )
        entries = [
            row for row in json.loads(raw)["files"]
            if row["path"] == mapping["original_path"]
        ]
        if len(entries) != 1:
            raise ValueError("historical freeze must contain exactly one mapped entry")
        read_frozen_entry(repo_root, entries[0])
        references.append(reference["path"])
    return {
        "schema": "hepta.ndu.historical-relocation-check.v1",
        "passed": True,
        "references": references,
        "payload_sha256": mapping["sha256"],
        "scope": "one relocated entry and its three unchanged freeze references",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.repo_root), sort_keys=True))


if __name__ == "__main__":
    main()
