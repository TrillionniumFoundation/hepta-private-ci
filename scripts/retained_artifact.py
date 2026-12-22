"""Read retained evidence parts from an explicitly pinned local Git commit."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess


class RetainedArchiveError(ValueError):
    """The retained local objects do not match the archive's original inputs."""


class RetainedGitArchive:
    """Read missing parts without fetching, replacing objects, or moving refs."""

    def __init__(self, repository: Path, manifest_path: str, manifest: dict, pin: dict):
        self.repository = Path(repository)
        self.environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith("GIT_")
        }
        self.environment.update(
            GIT_NO_LAZY_FETCH="1",
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_OPTIONAL_LOCKS="0",
            GIT_TERMINAL_PROMPT="0",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
        )
        self.manifest_path = PurePosixPath(manifest_path)
        if not isinstance(pin, dict):
            raise RetainedArchiveError("missing retained Git archive identity")
        formats = {
            "ordinary-evidence-local-git-v1": ("archive_parts.json", "name", None),
            "chain1037-ci-evidence-local-git-v1": (
                "MANIFEST.json",
                "path",
                "chain1037-official-ci-evidence-v1",
            ),
        }
        if pin.get("schema") not in formats:
            raise RetainedArchiveError("missing retained Git archive identity")
        filename, part_name, manifest_schema = formats[pin["schema"]]
        if (
            self.manifest_path.is_absolute()
            or ".." in self.manifest_path.parts
            or self.manifest_path.name != filename
        ):
            raise RetainedArchiveError("invalid retained manifest path")
        self.commit = self._oid(pin["source_commit"])
        if self._git("cat-file", "-t", self.commit).strip() != b"commit":
            raise RetainedArchiveError("retained source is not a local commit")
        original = pin["manifest_blob"]
        original_bytes = self._blob(
            self.manifest_path.as_posix(),
            original["oid"],
            original["bytes"],
            original["sha256"],
        )
        expected = json.loads(original_bytes)
        if manifest_schema is not None and expected.get("schema") != manifest_schema:
            raise RetainedArchiveError("retained archive manifest schema mismatch")
        canonical = {"sort_keys": True, "separators": (",", ":")}
        if json.dumps(manifest, **canonical) != json.dumps(expected, **canonical):
            raise RetainedArchiveError(
                "archive manifest differs from its retained original"
            )
        self.parts = {part[part_name]: part for part in expected["parts"]}
        if len(self.parts) != len(expected["parts"]):
            raise RetainedArchiveError("duplicate retained archive part")
        self.part_oids = pin["parts"]
        if set(self.part_oids) != set(self.parts):
            raise RetainedArchiveError("retained part object set is incomplete")
        for name, oid in self.part_oids.items():
            if (
                PurePosixPath(name).name != name
                or "\\" in name
                or name in ("", ".", "..")
            ):
                raise RetainedArchiveError("invalid retained part name")
            self._oid(oid)
            if manifest_schema is not None and self.parts[name]["git_blob"] != oid:
                raise RetainedArchiveError("retained part and manifest object differ")

    @staticmethod
    def _oid(value: str) -> str:
        if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{40}", value) is None:
            raise RetainedArchiveError("expected a complete Git object identity")
        return value

    def _git(self, *args: str) -> bytes:
        command = [
            "git",
            "--no-lazy-fetch",
            "--no-replace-objects",
            "--literal-pathspecs",
            "-C",
            str(self.repository),
            *args,
        ]
        try:
            result = subprocess.run(
                command, env=self.environment, capture_output=True, check=False
            )
        except OSError as error:
            raise RetainedArchiveError(
                "local Git is unavailable; supply --parts-dir with the original parts"
            ) from error
        if result.returncode:
            detail = result.stderr.decode("utf-8", errors="replace").strip()
            raise RetainedArchiveError(
                "retained local Git object unavailable; no fetch was attempted. "
                "Supply --source-repository with a complete local repository or "
                f"--parts-dir with the original parts. Git: {detail}"
            )
        return result.stdout

    def _blob(self, path: str, oid: str, size: int, sha256: str) -> bytes:
        oid = self._oid(oid)
        if type(size) is not int or size < 0:
            raise RetainedArchiveError("invalid retained object size")
        record = self._git("ls-tree", "-z", self.commit, "--", path)
        expected = f"100644 blob {oid}\t{path}".encode() + b"\0"
        if record != expected:
            raise RetainedArchiveError(f"retained tree path or object mismatch: {path}")
        if self._git("cat-file", "-s", oid).strip() != str(size).encode():
            raise RetainedArchiveError(f"retained object size mismatch: {path}")
        data = self._git("cat-file", "blob", oid)
        if len(data) != size or hashlib.sha256(data).hexdigest() != sha256:
            raise RetainedArchiveError(f"retained object content mismatch: {path}")
        return data

    def read_part(self, name: str) -> bytes:
        if name not in self.parts:
            raise RetainedArchiveError(
                "part is absent from the original archive manifest"
            )
        part = self.parts[name]
        path = (self.manifest_path.parent / name).as_posix()
        return self._blob(path, self.part_oids[name], part["bytes"], part["sha256"])
