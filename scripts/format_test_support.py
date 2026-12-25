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
