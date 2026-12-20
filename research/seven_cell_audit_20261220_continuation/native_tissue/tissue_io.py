"""Exclusive artifacts, externally pinned frozen inputs and native build copies."""

import hashlib
import json
import shutil
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=True)
        stream.write("\n")


def pinned(path, digest):
    require(type(digest) is str and len(digest) == 64, "external SHA256 pin")
    require(sha(path) == digest, "external pin mismatch: " + str(path))
    return json.loads(Path(path).read_bytes())


def verify_source(manifest_path, pin):
    manifest = pinned(manifest_path, pin)
    source = Path(manifest["source_root"]).resolve()
    require(manifest["schema"] == "hepta.native-tissue-source.v1", "source schema")
    for entry in manifest["files"]:
        path = (source / entry["path"]).resolve()
        require(source in path.parents and path.is_file(), "source closure path")
        require(
            path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"],
            "frozen source differs: " + entry["path"],
        )
    return manifest


def copy_build(build, pin, destination, expected_library):
    build = Path(build).resolve()
    report = pinned(build / "BUILD_RESULT.json", pin)
    require(
        report["status"] == "PASS" and report["library_sha256"] == expected_library,
        "qualified native build",
    )
    name = report["library"]
    require(
        Path(name).name == name and sha(build / name) == expected_library,
        "native library identity",
    )
    destination.mkdir()
    for name in ("BUILD_RESULT.json", "temporal_be_q24.hepta", report["library"]):
        shutil.copyfile(build / name, destination / name)
        require(sha(build / name) == sha(destination / name), "build copy identity")
    return dict(
        build_result_sha256=pin,
        library_sha256=expected_library,
        generated_sha256=sha(destination / "temporal_be_q24.hepta"),
    )


def file_manifest(directory):
    root = Path(directory).resolve()
    return [
        {
            "path": str(path.relative_to(root)),
            "bytes": path.stat().st_size,
            "sha256": sha(path),
        }
        for path in sorted(root.rglob("*"))
        if path.is_file()
    ]
