"""Resolve declared Cargo owners for Rust sources outside package directories."""

from dataclasses import dataclass
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess


@dataclass(frozen=True)
class ExternalRustOwner:
    manifest: Path
    config: Path


def checked_file(root: Path, base: Path, value: str, label: str) -> Path:
    """Resolve manifest-relative files without crossing symlinks or the root."""
    if (
        not isinstance(value, str)
        or not value
        or "\\" in value
        or "\0" in value
        or Path(value).is_absolute()
        or PureWindowsPath(value).drive
    ):
        raise ValueError(f"{label} must be a relative POSIX path")
    current = base
    for part in Path(value).parts:
        if part == "..":
            current = current.parent
        elif part != ".":
            current = current / part
        if not current.is_relative_to(root):
            raise ValueError(f"{label} escapes repository")
        if current.is_symlink():
            raise ValueError(f"{label} crosses a symlink")
    if not current.is_file():
        raise ValueError(f"{label} must be an existing regular file")
    return current


class ExternalRustOwners:
    """Read package metadata once per batch; later batches reread local edits."""

    def __init__(self, root: Path, toml_parser):
        self.root = root.resolve()
        self.toml_parser = toml_parser
        self.owners = None

    def get(self, source: Path) -> ExternalRustOwner | None:
        if self.owners is None:
            self.owners = self.read()
        owner = self.owners.get(source.resolve())
        if owner is not None:
            checked_file(
                self.root,
                self.root,
                source.relative_to(self.root).as_posix(),
                "selected external Rust source",
            )
        return owner

    def metadata(self, manifest: Path):
        raw = manifest.read_text(encoding="utf-8")
        if self.toml_parser is not None:
            try:
                document = self.toml_parser.loads(raw)
            except self.toml_parser.TOMLDecodeError:
                # Intentionally invalid Cargo fixtures are not owner declarations.
                if "hepta-format" in raw:
                    raise ValueError(f"invalid formatter owner manifest: {manifest}")
                return None
            package = document.get("package", {})
            if not isinstance(package, dict):
                return None
            metadata = package.get("metadata", {})
            return metadata.get("hepta-format") if isinstance(metadata, dict) else None
        # Python 3.10 already uses Cargo for edition metadata. Escaped TOML keys
        # can spell metadata, so they also require Cargo's parser here.
        if "metadata" not in raw and "\\" not in raw:
            return None
        document = json.loads(
            subprocess.check_output(
                [
                    "cargo",
                    "metadata",
                    "--no-deps",
                    "--format-version=1",
                    "--manifest-path",
                    str(manifest),
                ],
                cwd=self.root,
                text=True,
            )
        )
        package = next(
            (
                row
                for row in document["packages"]
                if Path(row["manifest_path"]) == manifest
            ),
            None,
        )
        return package.get("metadata", {}).get("hepta-format") if package else None

    def read(self) -> dict[Path, ExternalRustOwner]:
        # Standalone files outside a checkout keep their existing formatting rule.
        if not (self.root / ".git").exists():
            return {}
        inventory = subprocess.check_output(
            [
                "git",
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--",
                "Cargo.toml",
                "**/Cargo.toml",
            ],
            cwd=self.root,
        )
        owners = {}
        for name in sorted(set(os.fsdecode(inventory).split("\0")) - {""}):
            path = self.root / name
            if not path.exists() and not path.is_symlink():
                continue
            manifest = checked_file(self.root, self.root, name, "Cargo manifest")
            metadata = self.metadata(manifest)
            if metadata is None:
                continue
            if type(metadata) is not dict or set(metadata) != {"external-sources"}:
                raise ValueError(f"invalid external Rust owner metadata: {manifest}")
            rows = metadata["external-sources"]
            if not isinstance(rows, list) or not rows:
                raise ValueError(
                    f"external Rust sources must be a nonempty list: {manifest}"
                )
            for row in rows:
                if type(row) is not dict or set(row) != {"path", "config"}:
                    raise ValueError(f"invalid external Rust source entry: {manifest}")
                source = checked_file(
                    self.root, manifest.parent, row["path"], "external Rust source"
                )
                config = checked_file(
                    self.root, manifest.parent, row["config"], "external rustfmt config"
                )
                if source.suffix != ".rs":
                    raise ValueError(f"external Rust source must end in .rs: {source}")
                if any(
                    (parent / "Cargo.toml").is_file()
                    for parent in source.parents
                    if parent.is_relative_to(self.root)
                ):
                    raise ValueError(
                        f"external Rust source already has a physical Cargo owner: {source}"
                    )
                if source in owners:
                    raise ValueError(f"conflicting external Rust owners: {source}")
                owners[source] = ExternalRustOwner(manifest, config)
        return owners
