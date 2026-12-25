#!/usr/bin/env python3
"""Restore the two frozen HCSN R19 evidence archives from their external bundle."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import zipfile

BUNDLE_BYTES = 5_466_784
BUNDLE_SHA256 = "3c7952d20af036a23cb3ce60345b975b659875a0da591bef4009b42951841e98"
BUNDLE_NAME = "Hepta_Private_CI_HCSN_R19_Original_Evidence_Externalization_20261217.zip"
LIBRARY_FILE_ID = (
    "libfile_fde3_f-7b4895ebd3408191a00cd67b1e685fd8_"
    "8da960a3c0b48191a74898256d846263"
)
RESTORER_SHA256 = "19c2d6e5bbad29881c0c39eb6b8b74d0824d76e066795743d811d2770bcb452a"
COMPONENTS = {
    "unknown-generator-r19": {
        "path": "experiments/hcsn_unknown_generator_r19_20261101",
        "manifest_sha256": "3cfaffc544355d524dc67d1ecf4935b949b4f7e325fae28ed7658c4587404f5b",
        "archive_member": "archives/unknown-generator-r19-evidence-original.tar.gz",
        "files": 175,
        "parts": 3,
    },
    "planner-r19": {
        "path": "tools/hcsn/planner_r19_20261101",
        "manifest_sha256": "516fef3bac0be4025f5333f828025e4fde71a2e465676d413d533fc9148c801b",
        "archive_member": "archives/planner-r19-evidence-original.tar.gz",
        "files": 105,
        "parts": 10,
    },
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_source(path: Path, expected_sha256: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"original recovery source is not a regular file: {path}")
    data = path.read_bytes()
    if digest(data) != expected_sha256:
        raise ValueError(f"original recovery source identity changed: {path}")
    return data


def restore(archive_path: Path, component: str, destination: Path) -> dict:
    """Validate the full bundle, reconstruct temporary parts, then use the original restorer."""
    spec = COMPONENTS[component]
    source = Path(__file__).resolve().parents[2] / spec["path"]
    manifest_bytes = checked_source(
        source / "EVIDENCE_TRANSPORT.json", spec["manifest_sha256"]
    )
    restorer_bytes = checked_source(source / "restore_evidence.py", RESTORER_SHA256)
    manifest = json.loads(manifest_bytes)
    if manifest["component"] != spec["path"]:
        raise ValueError("component identity changed")
    if len(manifest["files"]) != spec["files"] or len(manifest["parts"]) != spec["parts"]:
        raise ValueError("original recovery membership changed")

    with archive_path.open("rb") as stream:
        bundle = stream.read(BUNDLE_BYTES + 1)
    if len(bundle) != BUNDLE_BYTES or digest(bundle) != BUNDLE_SHA256:
        raise ValueError(f"expected the exact archived bundle: {BUNDLE_NAME}")
    with zipfile.ZipFile(io.BytesIO(bundle)) as zipped:
        names = zipped.namelist()
        if len(names) != 14 or len(set(names)) != 14:
            raise ValueError("external bundle membership changed")
        member = zipped.getinfo(spec["archive_member"])
        if (
            member.is_dir()
            or stat.S_IFMT(member.external_attr >> 16) != stat.S_IFREG
            or member.file_size != manifest["archive"]["gzip_bytes"]
        ):
            raise ValueError("compressed archive member profile changed")
        compressed = zipped.read(member)
        for name, original in (
            ("EVIDENCE_TRANSPORT.json", manifest_bytes),
            ("restore_evidence.py", restorer_bytes),
        ):
            if zipped.read("original-source/" + spec["path"] + "/" + name) != original:
                raise ValueError("external and repository recovery sources differ")
    if (
        len(compressed) != manifest["archive"]["gzip_bytes"]
        or digest(compressed) != manifest["archive"]["gzip_sha256"]
    ):
        raise ValueError("compressed archive identity changed")

    # The original, SHA-bound code remains the authority for tar validation,
    # destination checks, existing-file behavior and umask-respecting file modes.
    namespace = {
        "__name__": "_hcsn_original_evidence_restore",
        "__file__": str(source / "restore_evidence.py"),
    }
    exec(compile(restorer_bytes, namespace["__file__"], "exec"), namespace)
    with tempfile.TemporaryDirectory(prefix="hepta-hcsn-r19-") as temporary:
        staged = Path(temporary)
        (staged / "EVIDENCE_TRANSPORT.json").write_bytes(manifest_bytes)
        offset = 0
        for part in manifest["parts"]:
            relative = namespace["relative"](part["path"])
            if len(relative.parts) != 2 or relative.parts[0] != "transport":
                raise ValueError("part path profile changed")
            data = compressed[offset : offset + part["size"]]
            if len(data) != part["size"] or digest(data) != part["sha256"]:
                raise ValueError("original transport part identity changed")
            path = staged / relative
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            offset += len(data)
        if offset != len(compressed):
            raise ValueError("original part lengths do not cover the archive")
        result = namespace["restore"](staged, destination)
    return {
        **result,
        "component": spec["path"],
        "destination": str(destination),
        "external_bundle_sha256": BUNDLE_SHA256,
        "original_transport_parts": spec["parts"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help=BUNDLE_NAME)
    parser.add_argument("--component", required=True, choices=sorted(COMPONENTS))
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(restore(args.archive, args.component, args.destination), sort_keys=True))


if __name__ == "__main__":
    main()
