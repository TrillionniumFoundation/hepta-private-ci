"""Verify the delivered source tree and optionally unpack the pinned BP evidence.

No model imports, inference, training, or remote requests are performed.
The Git commit binds SOURCE_MANIFEST.json, which intentionally omits itself.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import tarfile
import zipfile


ARCHIVES = {
    "BP_ORIGINAL_JSON_v2.tar.xz": "v2",
    "BP_PREDICTIONS.zip": "predictions",
    "BP_SEALED_INPUT.zip": "sealed_input",
}


def relative_path(name):
    path = PurePosixPath(name)
    if not name or "\\" in name or path.is_absolute() or any(
        part in ("", ".", "..") for part in name.split("/")
    ):
        raise ValueError("Unsafe relative path: " + name)
    return path


def verify(root):
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
    expected = set()
    total = 0
    for entry in manifest["files"]:
        name = entry["relative_path"]
        path = root.joinpath(*relative_path(name).parts)
        if name in expected or path.is_symlink() or not path.is_file():
            raise ValueError("Duplicate, missing, or symlinked member: " + name)
        expected.add(name)
        data = path.read_bytes()
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("Identity mismatch: " + name)
        total += len(data)
    actual = {
        path.relative_to(root).as_posix()
        for path in root.rglob("*") if path.is_file() or path.is_symlink()
    } - {"SOURCE_MANIFEST.json"}
    if actual != expected:
        raise ValueError("Tree/manifest difference: " + repr(sorted(actual ^ expected)))
    return {"verified_files": len(expected), "verified_bytes": total}


def extract_bp(root, destination):
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Extraction requires a new destination: " + str(destination))
    if destination.resolve().is_relative_to(root.resolve()):
        raise ValueError("Extract outside the immutable delivery directory")
    plans = []
    for archive_name, subdir in ARCHIVES.items():
        archive = root / "bp_comparison" / "archives" / archive_name
        if archive_name.endswith(".tar.xz"):
            with tarfile.open(archive, mode="r:xz") as source:
                names = set()
                total = 0
                members = []
                for item in source.getmembers():
                    relative_path(item.name)
                    if item.name in names or not item.isfile() or item.issparse():
                        raise ValueError("Duplicate or non-regular TAR member: " + item.name)
                    names.add(item.name)
                    total += item.size
                    if total > 64 * 1024 * 1024:
                        raise ValueError("TAR exceeds the evidence size limit")
                    members.append(item.name)
                plans.append((archive, subdir, members, total, True))
            continue
        with zipfile.ZipFile(archive) as source:
            names = set()
            total = 0
            members = []
            for item in source.infolist():
                name = item.filename.rstrip("/") if item.is_dir() else item.filename
                relative_path(name)
                if name in names or stat.S_ISLNK(item.external_attr >> 16):
                    raise ValueError("Duplicate or symlinked ZIP member: " + name)
                names.add(name)
                total += item.file_size
                if total > 64 * 1024 * 1024:
                    raise ValueError("ZIP exceeds the evidence size limit")
                if not item.is_dir():
                    members.append(item.filename)
            if source.testzip() is not None:
                raise ValueError("ZIP CRC mismatch: " + archive_name)
            plans.append((archive, subdir, members, total, False))
    destination.mkdir(parents=True, exist_ok=False)
    result = []
    for archive, subdir, members, total, is_tar in plans:
        source = tarfile.open(archive, mode="r:xz") if is_tar else zipfile.ZipFile(archive)
        with source:
            for name in members:
                output = destination / subdir / name
                output.parent.mkdir(parents=True, exist_ok=True)
                input_file = source.extractfile(name) if is_tar else source.open(name)
                if input_file is None:
                    raise ValueError("Missing regular archive member: " + name)
                with input_file, output.open("xb") as output_file:
                    shutil.copyfileobj(input_file, output_file)
        result.append({"archive": archive.name, "directory": subdir,
                       "files": len(members), "uncompressed_bytes": total})
    return {"destination": str(destination), "archives": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract-bp", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    result = verify(root)
    if args.extract_bp is not None:
        result["bp_extraction"] = extract_bp(root, args.extract_bp)
    result["model_calls"] = 0
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
