"""Materialize the exact retained Source16d Reader fixture in a private directory.

The frozen corpus describes historical documents. This helper preserves those
bytes and the registered evaluator; it does not qualify current documents.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat

MANIFEST = (
    "archive/branch-convergence-20261113/retained-16d1/sngr-reader-source-fixture.json"
)
MANIFEST_SHA256 = "05c6d4154f5865fd05cdd47de36b047a17591a2e53df1436cf19add6a535f0c3"
SOURCE_COMMIT = "16d1daa65192b152b232d3536f0a87d1fea7b11f"
READER_FILES = {
    "scripts/hepta_sngr_reader_eval.py": "6020be70f02d7651425e655ecec18914ee48afe93f15ed4bb42b97ca47b7e911",
    "scripts/hepta_sngr_reader_cases.json": "eb869c45c77db4e85bf9e6013aa62925c3981d804c1709d0b2bb4a6e9a1edc89",
}
MAX_BYTES = 4 * 1024 * 1024


class SourceFixtureError(ValueError):
    """The retained fixture cannot be materialized with its original identity."""


def _read_exact(root: Path, relative: str, digest: str) -> bytes:
    parts = Path(relative)
    if parts.is_absolute() or not parts.parts or ".." in parts.parts:
        raise SourceFixtureError("fixture path must remain relative")
    path = root
    for part in parts.parts:
        path = path / part
        if path.is_symlink():
            raise SourceFixtureError("fixture input is symlinked")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= MAX_BYTES:
            raise SourceFixtureError("fixture input is not a bounded regular file")
        data = stream.read(before.st_size + 1)
        after = os.fstat(stream.fileno())
    if len(data) != before.st_size or (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
    ) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise SourceFixtureError("fixture input changed during capture")
    if hashlib.sha256(data).hexdigest() != digest:
        raise SourceFixtureError("fixture input digest mismatch")
    return data


def materialize(repo: Path, output: Path) -> dict:
    repo = Path(repo).absolute()
    if repo.is_symlink() or not repo.is_dir():
        raise SourceFixtureError("repository root must be a regular directory")
    repo = repo.resolve(strict=True)
    output = Path(output).absolute()
    if output.resolve().is_relative_to(repo):
        raise SourceFixtureError("fixture output must be outside the repository")
    if output.exists() or output.is_symlink():
        raise SourceFixtureError("fixture output already exists")
    metadata = json.loads(_read_exact(repo, MANIFEST, MANIFEST_SHA256))
    if (
        metadata["schema"] != "hepta.sngr.reader-source-fixture.v1"
        or metadata["source_commit"] != SOURCE_COMMIT
        or metadata["reader_cases_sha256"]
        != READER_FILES["scripts/hepta_sngr_reader_cases.json"]
        or len(metadata["files"]) != 6
    ):
        raise SourceFixtureError("unexpected original fixture inventory")
    captured = {}
    for row in metadata["files"]:
        relative = row["original_path"]
        if (
            relative in captured
            or row["mode"] != "100644"
            or row["source_commit"] != SOURCE_COMMIT
            or row["retained_path"]
            != "archive/branch-convergence-20261113/retained-16d1/originals/" + relative
        ):
            raise SourceFixtureError("unexpected original source binding")
        data = _read_exact(repo, row["retained_path"], row["sha256"])
        blob = hashlib.sha1(
            b"blob " + str(len(data)).encode() + b"\0" + data
        ).hexdigest()
        if blob != row["source_blob"]:
            raise SourceFixtureError("original Git blob mismatch")
        captured[relative] = data
    for relative, digest in READER_FILES.items():
        if relative in captured:
            raise SourceFixtureError("duplicate Reader fixture path")
        captured[relative] = _read_exact(repo, relative, digest)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    inventory = []
    for relative, data in sorted(captured.items()):
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        target.chmod(0o644)
        inventory.append(
            {
                "path": relative,
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
            }
        )
    return {
        "schema": "hepta.sngr.materialized-original-source.v1",
        "source_commit": SOURCE_COMMIT,
        "historical_source_fixture": True,
        "current_document_qualification": False,
        "files": inventory,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = materialize(args.repo, args.output)
    except (OSError, SourceFixtureError, KeyError, json.JSONDecodeError) as error:
        parser.exit(1, f"Reader Source fixture unavailable: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
