"""Recover retained evidence from a verified archive or bounded transport parts."""

import argparse
import ctypes
import hashlib
import json
import lzma
import os
from pathlib import Path
import sys
import tarfile
import tempfile


def identity(path):
    checksum, length = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
            length += len(block)
    return {"bytes": length, "sha256": checksum.hexdigest()}


def pack(specification, index):
    specification, index = Path(specification), Path(index)
    roots = json.loads(specification.read_bytes())
    if index.exists():
        raise ValueError("evidence index already exists")
    index.parent.mkdir(parents=True, exist_ok=True)
    files, inventory = [], {}
    for name, source in sorted(roots.items()):
        source = Path(source)
        if Path(name).is_absolute() or ".." in Path(name).parts or source.is_symlink():
            raise ValueError("invalid archive root")
        paths = [source] if source.is_file() else sorted(source.rglob("*"))
        if any(path.is_symlink() for path in paths):
            raise ValueError("symlinked evidence")
        for path in paths:
            if not path.is_file():
                continue
            relative = (
                name if source.is_file() else str(Path(name) / path.relative_to(source))
            )
            if relative in inventory:
                raise ValueError("duplicate evidence path")
            inventory[relative] = identity(path)
            files.append((relative, path))
    with tempfile.TemporaryDirectory() as temporary:
        archive = Path(temporary) / "v6-evidence.tar.xz"
        filters = [
            {"id": lzma.FILTER_LZMA2, "preset": 6, "dict_size": 64 * 1024 * 1024}
        ]
        with (
            lzma.open(archive, "wb", filters=filters) as compressed,
            tarfile.open(fileobj=compressed, mode="w|") as output,
        ):
            for name, path in files:
                info = output.gettarinfo(path, arcname=name)
                info.uid = info.gid = info.mtime = 0
                info.uname = info.gname = ""
                info.mode = 0o644
                with path.open("rb") as payload:
                    output.addfile(info, payload)
        archive_identity, parts = identity(archive), []
        with archive.open("rb") as stream:
            number = 0
            while block := stream.read(500_000):
                name = f"v6-evidence.tar.xz.part{number:03}"
                path = index.parent / name
                with path.open("xb") as output:
                    output.write(block)
                parts.append({"path": name, **identity(path)})
                number += 1
    result = {
        "schema": "hepta.memory.v6.evidence-archive.v1",
        "archive": archive_identity,
        "parts": parts,
        "files": inventory,
        "file_count": len(inventory),
        "uncompressed_file_bytes": sum(item["bytes"] for item in inventory.values()),
        "format": "concatenated ordered parts, then standard tar.xz",
        "scope": "Retained formal and development records; pinned public encoder weights are downloaded separately. Historical temporary development artifacts explicitly marked missing remain unavailable.",
    }
    index.write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                key: result[key]
                for key in ("archive", "file_count", "uncompressed_file_bytes")
            }
        )
    )


def copy_verified(source, target, expected, label):
    checksum, length = hashlib.sha256(), 0
    for block in iter(lambda: source.read(1024 * 1024), b""):
        length += len(block)
        if length > expected["bytes"]:
            raise ValueError(f"{label} integrity failure")
        checksum.update(block)
        target.write(block)
    if {"bytes": length, "sha256": checksum.hexdigest()} != expected:
        raise ValueError(f"{label} integrity failure")


def publish_directory(staged, output):
    """Publish once without replacing even an empty concurrent destination."""
    if os.name == "nt":
        staged.rename(output)  # Windows rename refuses an existing destination.
        return
    library = ctypes.CDLL(None, use_errno=True)
    source, destination = os.fsencode(staged), os.fsencode(output)
    if b"\0" in source or b"\0" in destination:
        raise ValueError("invalid publication path")
    if sys.platform.startswith("linux") and hasattr(library, "renameat2"):
        rename = library.renameat2
        rename.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename.restype = ctypes.c_int
        result = rename(
            -100, source, -100, destination, 1
        )  # AT_FDCWD, RENAME_NOREPLACE
    elif sys.platform == "darwin" and hasattr(library, "renamex_np"):
        rename = library.renamex_np
        rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        result = rename(source, destination, 4)  # RENAME_EXCL
    else:
        raise OSError("exclusive atomic directory publication is unavailable")
    if result:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(output))


def unpack(index, output, archive=None, *, parts_directory=None):
    index, output = Path(index), Path(output).absolute()
    parts_directory = index.parent if parts_directory is None else Path(parts_directory)
    manifest = json.loads(index.read_bytes())
    if (
        manifest["schema"] != "hepta.memory.v6.evidence-archive.v1"
        or output.exists()
        or output.is_symlink()
    ):
        raise ValueError("invalid archive schema or output already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=output.parent, prefix=f".{output.name}.restore-"
    ) as temporary:
        assembled_archive = Path(temporary) / "evidence.tar.xz"
        with assembled_archive.open("xb") as assembled:
            if archive is not None:
                path = Path(archive)
                if path.is_symlink():
                    raise ValueError("symlinked archive input")
                with path.open("rb") as source:
                    copy_verified(
                        source, assembled, manifest["archive"], "complete archive"
                    )
            else:
                for part in manifest["parts"]:
                    if Path(part["path"]).name != part["path"]:
                        raise ValueError("invalid transport part path")
                    path = parts_directory / part["path"]
                    if path.is_symlink():
                        raise ValueError("symlinked transport part")
                    with path.open("rb") as source:
                        copy_verified(
                            source,
                            assembled,
                            {key: part[key] for key in ("bytes", "sha256")},
                            "transport part",
                        )
        if identity(assembled_archive) != manifest["archive"]:
            raise ValueError("complete archive integrity failure")
        staged_output = Path(temporary) / "verified"
        staged_output.mkdir()
        observed = set()
        with tarfile.open(assembled_archive, "r|xz") as source:
            for member in source:
                name = Path(member.name)
                if (
                    not member.isfile()
                    or name.is_absolute()
                    or name.drive
                    or ".." in name.parts
                    or member.name not in manifest["files"]
                    or member.name in observed
                ):
                    raise ValueError("unexpected or unsafe archive member")
                if member.size != manifest["files"][member.name]["bytes"]:
                    raise ValueError("archive member length differs")
                path = staged_output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.extractfile(member) as payload, path.open("xb") as target:
                    copy_verified(
                        payload,
                        target,
                        manifest["files"][member.name],
                        "archive member",
                    )
                if identity(path) != manifest["files"][member.name]:
                    raise ValueError("extracted file identity differs")
                observed.add(member.name)
        if observed != set(manifest["files"]):
            raise ValueError("archive omitted evidence")
        publish_directory(staged_output, output)
    print(
        json.dumps(
            {
                "verified_files": len(observed),
                "archive_sha256": manifest["archive"]["sha256"],
                "output": str(output),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    packing = subparsers.add_parser("pack")
    packing.add_argument("--specification", required=True, type=Path)
    packing.add_argument("--index", required=True, type=Path)
    extracting = subparsers.add_parser("unpack")
    extracting.add_argument("--index", required=True, type=Path)
    extracting.add_argument("--output", required=True, type=Path)
    extracting.add_argument(
        "--parts-directory",
        type=Path,
        help="Directory containing the indexed parts (default: beside the index); no downloads.",
    )
    extracting.add_argument(
        "--archive",
        type=Path,
        help="Complete local tar.xz file; if supplied, transport parts are not read.",
    )
    arguments = parser.parse_args()
    if arguments.command == "pack":
        pack(arguments.specification, arguments.index)
    else:
        unpack(
            arguments.index,
            arguments.output,
            archive=arguments.archive,
            parts_directory=arguments.parts_directory,
        )
