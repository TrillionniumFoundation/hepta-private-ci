"""Materialize already verified immutable inputs for isolated formatter tests."""

from pathlib import Path
import runpy


def read_formatter_fixture_bytes(formatter, relative, archive_members):
    source = formatter.REPO_ROOT / relative
    if source.exists() or source.is_symlink():
        return source.read_bytes()
    if relative in formatter.ORIGINAL_EVIDENCE_ARCHIVE_MEMBERS:
        return archive_members[relative]
    if relative == formatter.SEALED_READER_RUST:
        digest, size = formatter.ORIGINAL_EVIDENCE_FILES[relative]
        storage = runpy.run_path(
            str(formatter.REPO_ROOT / formatter.RAW_EVIDENCE_RESTORER)
        )
        return storage["read_verified"](formatter.REPO_ROOT, relative, size, digest)
    raise FileNotFoundError(source)


def copy_formatter_archive_fixture(formatter, root):
    # Both retained bytes and any expanded logical copy remain guarded.
    relative, _, _ = formatter.ORIGINAL_EVIDENCE_ARCHIVE
    target = Path(root) / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((formatter.REPO_ROOT / relative).read_bytes())

    retained = runpy.run_path(
        str(formatter.REPO_ROOT / "scripts/hepta_retained_rust.py")
    )
    index_path = retained["COMPANION_STORAGE_INDEX"]
    import json

    inventory = json.loads((formatter.REPO_ROOT / index_path).read_text())
    relatives = [
        "scripts/hepta_retained_rust.py",
        "scripts/format_provenance/retained_rust.json",
        formatter.RAW_EVIDENCE_RESTORER,
        index_path,
        *(entry["stored_path"] for entry in inventory["files"]),
    ]
    for relative in relatives:
        destination = Path(root) / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((formatter.REPO_ROOT / relative).read_bytes())
    preformat = retained["PREFORMAT"]
    destination = Path(root) / preformat
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(
        read_formatter_fixture_bytes(
            formatter, preformat, formatter._read_original_evidence_archive()
        )
    )
