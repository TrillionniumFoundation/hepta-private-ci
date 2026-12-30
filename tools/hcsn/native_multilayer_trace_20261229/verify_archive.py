"""Read-only validation and extraction of the original collected trace archive."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile


def verify_archive(path, output, expected_sha256):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("original archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive paths")
        if sum(item.file_size for item in archive.infolist()) > 33554432:
            raise ValueError("archive exceeds resource artifact budget")
        for name in names:
            p = PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or p.as_posix() != name:
                raise ValueError("invalid archive member")
        manifest = json.loads(archive.read("OUTPUT_MANIFEST.json"))
        if set(names) != set(manifest) | {"OUTPUT_MANIFEST.json"}:
            raise ValueError("archive and member manifest differ")
        for name, record in manifest.items():
            data = archive.read(name)
            if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise ValueError("manifest mismatch: " + name)
        output.mkdir(parents=True, exist_ok=False)
        for name in names:
            target = output / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(archive.read(name))
    trace = manifest.get("capture/TRACE.json")
    return dict(schema="hepta.hcsn.original-trace-archive-verification.v1",
                archive_bytes=len(raw), archive_sha256=expected_sha256,
                members=len(names), manifested_members=len(manifest),
                all_member_bytes_verified=True, trace=trace,
                scientific_execution=False, interval_verification_performed=False)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    args = parser.parse_args()
    print(json.dumps(verify_archive(args.archive, args.output, args.sha256),
                     sort_keys=True, indent=2))
