"""Restore a pinned historical file tree from local bytes, without fetching or execution."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess

from restore_retained_file import RetainedFileError, regular_bytes, relative_path


# This historical acceptance snapshot has two byte-identical paths to one retained
# source blob. Keep this exception exact; other Rust source paths are not inputs.
CONTRACT_CLOCK_WINDOW = "codex-rs/hepta-contracts/acceptance/2026-10-23-clock-window"


def tree_path(value: str) -> PurePosixPath:
    if value in (
        CONTRACT_CLOCK_WINDOW,
        CONTRACT_CLOCK_WINDOW + "/retained_tree.json",
    ):
        return PurePosixPath(value)
    return relative_path(value)


def member_path(value: str) -> PurePosixPath:
    if not isinstance(value, str):
        raise RetainedFileError("expected a relative snapshot member path")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in value
        or ":" in value
        or any(ord(char) < 32 for char in value)
        or path.as_posix() != value
    ):
        raise RetainedFileError("expected a canonical snapshot member path")
    return path


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise RetainedFileError(f"duplicate manifest field: {key}")
        result[key] = value
    return result


def full_identity(value, width):
    return isinstance(value, str) and re.fullmatch(f"[0-9a-f]{{{width}}}", value)


class RetainedTree:
    """Preserve a complete declared subtree, including executable file modes."""

    def __init__(self, root: Path, pin_path: str):
        self.root = root
        pin_path = tree_path(pin_path)
        raw = regular_bytes(root / pin_path, 512000)
        pin = json.loads(raw, object_pairs_hook=unique_object)
        fields = {
            "schema",
            "source_commit",
            "path",
            "excluded_source_paths",
            "file_count",
            "total_bytes",
            "files",
        }
        if not isinstance(pin, dict) or set(pin) != fields:
            raise RetainedFileError("incomplete or unknown retained tree fields")
        if pin["schema"] != "retained-tree-local-git-v1":
            raise RetainedFileError("unsupported retained tree schema")
        self.prefix = tree_path(pin["path"])
        if pin_path.name != "retained_tree.json" or pin_path.parent != self.prefix:
            raise RetainedFileError("the retained manifest must accompany its tree")
        if not full_identity(pin["source_commit"], 40):
            raise RetainedFileError("invalid complete source commit identity")
        if (
            type(pin["file_count"]) is not int
            or pin["file_count"] <= 0
            or type(pin["total_bytes"]) is not int
            or pin["total_bytes"] < 0
            or not isinstance(pin["files"], list)
            or len(pin["files"]) != pin["file_count"]
            or not isinstance(pin["excluded_source_paths"], list)
        ):
            raise RetainedFileError("invalid retained tree counts")
        excluded = [
            member_path(value).as_posix() for value in pin["excluded_source_paths"]
        ]
        if excluded != sorted(set(excluded)):
            raise RetainedFileError("excluded source paths must be sorted and unique")
        self.files = {}
        for row in pin["files"]:
            if not isinstance(row, dict) or set(row) != {
                "path",
                "mode",
                "oid",
                "bytes",
                "sha256",
            }:
                raise RetainedFileError("incomplete or unknown snapshot member fields")
            name = member_path(row["path"]).as_posix()
            if name in self.files or name in excluded:
                raise RetainedFileError("duplicate or excluded snapshot member")
            if (
                row["mode"] not in ("100644", "100755")
                or type(row["bytes"]) is not int
                or row["bytes"] < 0
                or not full_identity(row["oid"], 40)
                or not full_identity(row["sha256"], 64)
            ):
                raise RetainedFileError("invalid snapshot member identity")
            self.files[name] = row
        if list(self.files) != sorted(self.files):
            raise RetainedFileError("snapshot members must be sorted")
        paths = set(self.files) | set(excluded)
        for name in paths:
            if any(
                parent.as_posix() in paths for parent in PurePosixPath(name).parents
            ):
                raise RetainedFileError("snapshot file conflicts with a parent path")
        if sum(row["bytes"] for row in self.files.values()) != pin["total_bytes"]:
            raise RetainedFileError("retained tree total byte count mismatch")
        self.pin = pin
        self.manifest_sha256 = hashlib.sha256(raw).hexdigest()

    def verify(self, name: str, data: bytes) -> bytes:
        row = self.files[name]
        blob = b"blob " + str(len(data)).encode() + b"\0" + data
        if (
            len(data) != row["bytes"]
            or hashlib.sha256(data).hexdigest() != row["sha256"]
            or hashlib.sha1(blob).hexdigest() != row["oid"]
        ):
            raise RetainedFileError(f"snapshot member content mismatch: {name}")
        return data

    def read_git(self, repository: Path, missing: list[str]) -> dict[str, bytes]:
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

        def git(*args, data=None):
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
                    input=data,
                    env=environment,
                    capture_output=True,
                    check=False,
                )
            except OSError as error:
                raise RetainedFileError(
                    "local Git is unavailable; supply --stored-root"
                ) from error
            if result.returncode:
                detail = result.stderr.decode("utf-8", errors="replace").strip()
                raise RetainedFileError(
                    "retained local Git input unavailable; no fetch was attempted. "
                    "Supply --source-repository with complete local history or "
                    f"--stored-root with original repository-relative files. Git: {detail}"
                )
            return result.stdout

        commit = self.pin["source_commit"]
        if git("cat-file", "-t", commit).strip() != b"commit":
            raise RetainedFileError("retained source is not a commit")
        raw = git(
            "ls-tree", "-rz", "--full-tree", commit, "--", self.prefix.as_posix() + "/"
        )
        tree = {}
        for record in raw.split(b"\0"):
            if not record:
                continue
            try:
                header, path = record.split(b"\t", 1)
                mode, kind, oid = header.decode("ascii").split()
                name = (
                    PurePosixPath(path.decode("utf-8"))
                    .relative_to(self.prefix)
                    .as_posix()
                )
            except (UnicodeError, ValueError) as error:
                raise RetainedFileError("invalid retained Git tree record") from error
            if name in tree or kind != "blob":
                raise RetainedFileError("duplicate or non-file retained tree entry")
            tree[name] = (mode, oid)
        if set(tree) != set(self.files) | set(self.pin["excluded_source_paths"]):
            raise RetainedFileError("retained source tree membership mismatch")
        for name, row in self.files.items():
            if tree[name] != (row["mode"], row["oid"]):
                raise RetainedFileError(
                    f"retained tree mode or object mismatch: {name}"
                )
        oids = sorted({self.files[name]["oid"] for name in missing})
        raw = git(
            "cat-file", "--batch", data="".join(oid + "\n" for oid in oids).encode()
        )
        blobs = {}
        position = 0
        for expected in oids:
            try:
                end = raw.index(b"\n", position)
                oid, kind, length = raw[position:end].decode("ascii").split()
                size = int(length)
            except (ValueError, UnicodeError) as error:
                raise RetainedFileError(
                    "a retained local Git blob is missing"
                ) from error
            if oid != expected or kind != "blob" or size < 0:
                raise RetainedFileError("retained Git blob header mismatch")
            start = end + 1
            data = raw[start : start + size]
            if len(data) != size or raw[start + size : start + size + 1] != b"\n":
                raise RetainedFileError("incomplete retained Git blob")
            blobs[oid] = data
            position = start + size + 1
        if position != len(raw):
            raise RetainedFileError("unexpected trailing retained Git output")
        return {
            name: self.verify(name, blobs[self.files[name]["oid"]]) for name in missing
        }

    def read(self, source_repository: Path | None, stored_root: Path | None):
        payloads = {}
        origins = {"current_files": 0, "stored_files": 0, "git_files": 0}
        missing = []
        for name, row in self.files.items():
            try:
                data = regular_bytes(self.root / self.prefix / name, row["bytes"])
            except FileNotFoundError:
                if stored_root is None:
                    missing.append(name)
                    continue
                data = regular_bytes(stored_root / self.prefix / name, row["bytes"])
                origins["stored_files"] += 1
            else:
                origins["current_files"] += 1
            # Existing bad bytes or non-regular files never fall back to another source.
            payloads[name] = self.verify(name, data)
        if missing:
            payloads.update(self.read_git(source_repository or self.root, missing))
            origins["git_files"] = len(missing)
        return payloads, origins

    def restore(
        self, output: Path, source_repository: Path | None, stored_root: Path | None
    ):
        if output.exists() or output.is_symlink():
            raise RetainedFileError("the output path already exists")
        payloads, origins = self.read(source_repository, stored_root)
        # Every input is checked before creating any output. Later I/O failure can leave
        # this newly created partial tree; existing destinations are never overwritten.
        output.mkdir()
        for name, row in self.files.items():
            path = output / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as target:
                target.write(payloads[name])
            path.chmod(0o755 if row["mode"] == "100755" else 0o644)
            self.verify(name, regular_bytes(path, row["bytes"]))
            if os.name == "posix" and bool(path.stat().st_mode & 0o111) != (
                row["mode"] == "100755"
            ):
                raise RetainedFileError(f"restored executable mode mismatch: {name}")
        return {
            "source_commit": self.pin["source_commit"],
            "path": self.pin["path"],
            "manifest_sha256": self.manifest_sha256,
            "files": len(self.files),
            "bytes": self.pin["total_bytes"],
            "origins": origins,
            "output": str(output),
            "payload_extractions": 0,
            "payload_executions": 0,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pin", required=True, help="repository-relative retained_tree.json"
    )
    parser.add_argument(
        "--output", required=True, type=Path, help="new snapshot directory"
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--source-repository", type=Path, help="complete local Git repository"
    )
    source.add_argument(
        "--stored-root",
        type=Path,
        help="directory of original repository-relative files",
    )
    args = parser.parse_args()
    try:
        retained = RetainedTree(Path(__file__).resolve().parents[1], args.pin)
        result = retained.restore(args.output, args.source_repository, args.stored_root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot restore retained tree: {error}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
