"""Restore an ordinary evidence file from verified local inputs, without fetching."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess


class RetainedFileError(ValueError):
    """A supplied file or retained Git object differs from its pinned identity."""


def relative_path(value: str) -> PurePosixPath:
    if not isinstance(value, str):
        raise RetainedFileError("expected a repository-relative qualification path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or not path.parts
        or path.parts[0] != "qualification"
        or ".." in path.parts
        or "\\" in value
        or ":" in value
        or path.as_posix() != value
    ):
        raise RetainedFileError("expected a canonical qualification path")
    return path


def regular_bytes(path: Path, limit: int) -> bytes:
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise RetainedFileError(f"expected a regular file: {path}")
    with path.open("rb") as source:
        opened = os.fstat(source.fileno())
        if not stat.S_ISREG(opened.st_mode) or (
            opened.st_dev,
            opened.st_ino,
        ) != (before.st_dev, before.st_ino):
            raise RetainedFileError(f"file identity changed while opening: {path}")
        data = source.read(limit + 1)
    if len(data) > limit:
        raise RetainedFileError(f"file exceeds its expected byte length: {path}")
    return data


class RetainedFile:
    """Bind one complete file to its original tree path and full byte identity."""

    def __init__(self, root: Path, pin_path: str):
        self.root = root
        inventory_input = (
            pin_path == ".github/scripts/rust_consolidation_inventory.retained.json"
        )
        pin_path = (
            PurePosixPath(pin_path) if inventory_input else relative_path(pin_path)
        )
        pin = json.loads(regular_bytes(root / pin_path, 65536))
        fields = {"schema", "source_commit", "path", "mode", "oid", "bytes", "sha256"}
        if not isinstance(pin, dict) or set(pin) != fields:
            raise RetainedFileError("incomplete or unknown retained file fields")
        if pin["schema"] != "ordinary-evidence-file-local-git-v1":
            raise RetainedFileError("unsupported retained file schema")
        if inventory_input:
            if (
                pin["path"]
                != ".github/scripts/rust_consolidation_inventory_inputs.json.gz"
            ):
                raise RetainedFileError("the inventory pin must name its fixed input")
            self.path = PurePosixPath(pin["path"])
        else:
            self.path = relative_path(pin["path"])
        expected_name = (
            "rust_consolidation_inventory.retained.json"
            if inventory_input
            else "retained_file.json"
        )
        if pin_path.name != expected_name or pin_path.parent != self.path.parent:
            raise RetainedFileError("the retained pin must accompany its original file")
        if pin["mode"] != "100644" or type(pin["bytes"]) is not int or pin["bytes"] < 0:
            raise RetainedFileError("invalid retained file mode or byte length")
        for field, width in (("source_commit", 40), ("oid", 40), ("sha256", 64)):
            value = pin[field]
            if (
                not isinstance(value, str)
                or re.fullmatch(f"[0-9a-f]{{{width}}}", value) is None
            ):
                raise RetainedFileError(f"invalid complete {field} identity")
        self.pin = pin

    def verify(self, data: bytes) -> bytes:
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        if (
            len(data) != self.pin["bytes"]
            or hashlib.sha256(data).hexdigest() != self.pin["sha256"]
            or hashlib.sha1(blob).hexdigest() != self.pin["oid"]
        ):
            raise RetainedFileError(f"retained file content mismatch: {self.path}")
        return data

    def read_git(self, repository: Path) -> bytes:
        environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        environment.update(
            GIT_NO_LAZY_FETCH="1",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_OPTIONAL_LOCKS="0",
            GIT_TERMINAL_PROMPT="0",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
        )

        def git(*args: str) -> bytes:
            try:
                result = subprocess.run(
                    [
                        "git",
                        "--no-lazy-fetch",
                        "--no-replace-objects",
                        "--literal-pathspecs",
                        "-C",
                        str(repository),
                        *args,
                    ],
                    env=environment,
                    capture_output=True,
                    check=False,
                )
            except OSError as error:
                raise RetainedFileError(
                    "local Git is unavailable; supply --artifact-file with the original bytes"
                ) from error
            if result.returncode:
                detail = result.stderr.decode("utf-8", errors="replace").strip()
                raise RetainedFileError(
                    "retained local Git input unavailable; no fetch was attempted. "
                    "Supply --source-repository with complete local history or "
                    f"--artifact-file with the original bytes. Git: {detail}"
                )
            return result.stdout

        commit = self.pin["source_commit"]
        oid = self.pin["oid"]
        if git("cat-file", "-t", commit).strip() != b"commit":
            raise RetainedFileError("retained source is not a commit")
        record = git("ls-tree", "-z", commit, "--", self.path.as_posix())
        if record != f"100644 blob {oid}\t{self.path}".encode() + b"\0":
            raise RetainedFileError("retained tree path, mode or object mismatch")
        if git("cat-file", "-s", oid).strip() != str(self.pin["bytes"]).encode():
            raise RetainedFileError("retained object byte length mismatch")
        return self.verify(git("cat-file", "blob", oid))

    def read(self, source_repository: Path | None, artifact_file: Path | None) -> bytes:
        # Only absence permits another source. Existing damaged files never fall back.
        current = self.root / self.path
        try:
            data = regular_bytes(current, self.pin["bytes"])
        except FileNotFoundError:
            if artifact_file is not None:
                data = regular_bytes(artifact_file, self.pin["bytes"])
            else:
                return self.read_git(source_repository or self.root)
        return self.verify(data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pin", required=True, help="repository-relative retained_file.json"
    )
    parser.add_argument("--output", required=True, type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--source-repository", type=Path, help="complete local Git repository"
    )
    source.add_argument(
        "--artifact-file",
        type=Path,
        help="the complete original file, for source ZIPs or shallow clones",
    )
    args = parser.parse_args()
    try:
        retained = RetainedFile(Path(__file__).resolve().parents[1], args.pin)
        data = retained.read(args.source_repository, args.artifact_file)
        # Creation follows all identity checks; an existing output is never replaced.
        with args.output.open("xb") as output:
            output.write(data)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot restore retained evidence: {error}\n")
    print(retained.pin["sha256"], args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
