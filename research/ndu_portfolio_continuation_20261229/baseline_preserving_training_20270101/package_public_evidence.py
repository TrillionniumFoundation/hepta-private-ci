"""Deterministic public ZIP with exact scientific bytes and external provenance."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile
import zlib


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def archive_bytes(members):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(members.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def package(public_directory, destination):
    reviewed = json.loads((public_directory / "PUBLIC_EVIDENCE_MANIFEST.json").read_bytes())
    members = {}
    for row in reviewed["original_files"]:
        if row["disposition"] == "byte_identical_public_copy":
            name = row["published_file"]
            raw = (public_directory / name).read_bytes()
            if identity(raw) != {key: row[key] for key in ("bytes", "sha256")}:
                raise ValueError("reviewed public original changed")
            members[name] = raw
    projection_name = "ENVIRONMENT.PUBLIC.json"
    projection = (public_directory / projection_name).read_bytes()
    if identity(projection) != reviewed["environment_projection_identity"]:
        raise ValueError("reviewed explicit environment projection changed")
    members[projection_name] = projection
    if len(members) != 31 or any(Path(name).name != name or name.endswith(".pt") for name in members):
        raise ValueError("exact 31 flat approved public members required")
    if {p.name for p in public_directory.iterdir() if p.is_file()} != set(members) | {"PUBLIC_EVIDENCE_MANIFEST.json"}:
        raise ValueError("unexpected file in reviewed public directory")
    raw = archive_bytes(members)
    if raw != archive_bytes(members):
        raise RuntimeError("deterministic archive replay mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None or archive.namelist() != sorted(members):
            raise RuntimeError("archive CRC/order mismatch")
        if any(archive.read(name) != member for name, member in members.items()):
            raise RuntimeError("archive changed approved scientific bytes")
    archive_name = "ACTUAL_PUBLIC_EVIDENCE.zip"
    manifest = dict(reviewed)
    manifest.update(schema="hepta.structured-retention-public-archive." + reviewed["schema"].rsplit(".", 1)[-1],
        archive=dict(name=archive_name, **identity(raw), member_count=len(members),
            compression="deflate", compression_level=9, zlib_runtime=zlib.ZLIB_RUNTIME_VERSION,
            fixed_zip_timestamp=[1980, 1, 1, 0, 0, 0], unix_mode="100644", sorted_member_order=True,
            crc_and_every_member_bytes_verified=True, repeated_build_identical=True),
        archive_members=[dict(name=name, **identity(data)) for name, data in sorted(members.items())],
        source_freeze_sha256=hashlib.sha256((destination / "SOURCE_FREEZE.json").read_bytes()).hexdigest(),
        unpack_directory="actual", raw_directory_not_published_to_git=True,
        unpack_instruction="python -m zipfile -e ACTUAL_PUBLIC_EVIDENCE.zip actual",
        environment_projection_is_not_the_private_original=True)
    with (destination / archive_name).open("xb") as stream:
        stream.write(raw)
    with (destination / "PUBLIC_EVIDENCE_MANIFEST.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return manifest["archive"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-directory", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.public_directory, args.destination), indent=2))
