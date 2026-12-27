"""Build a deterministic local archive without starting any experiment."""

import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
SCIENCE = HERE.parent
FREEZE_SHA = "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f"
ARCHIVE_NAME = "full_parameter_bundle_v1.zip"
TRANSFER_ROOT = Path("/tmp/pft_53fa14228509_full_parameter_deployment_v1")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source_entries(science=SCIENCE, supervisor=HERE / "supervise_full_parameter.py"):
    raw = (science / "SOURCE_FREEZE.json").read_bytes()
    if digest(raw) != FREEZE_SHA:
        raise ValueError("registered source manifest differs")
    manifest = json.loads(raw)
    if manifest["schema"] != "pft.full-parameter-inverse.source-freeze.v1" or len(manifest["files"]) != 11:
        raise ValueError("registered eleven-file source set required")
    entries = {"full_parameter_inverse/SOURCE_FREEZE.json": raw}
    for name, expected in manifest["files"].items():
        path = (science / name).resolve()
        content = path.read_bytes()
        if digest(content) != expected:
            raise ValueError("registered source changed: " + name)
        target = path.relative_to(science.parent).as_posix()
        if target in entries or not target.startswith(("full_parameter_inverse/", "calibration_forward/")):
            raise ValueError("invalid archive path")
        entries[target] = content
    entries["supervise_full_parameter.py"] = supervisor.read_bytes()
    return entries


def archive_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 19, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw = buffer.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sorted(archive.namelist()) != sorted(entries):
            raise ValueError("archive file-set mismatch")
        for name, content in entries.items():
            if archive.read(name) != content:
                raise ValueError("archive readback differs: " + name)
    return raw


def main():
    entries = source_entries()
    raw = archive_bytes(entries)
    TRANSFER_ROOT.mkdir(mode=0o700, exist_ok=False)
    target = TRANSFER_ROOT / ARCHIVE_NAME
    with target.open("xb") as stream:
        stream.write(raw)
    manifest = {"schema": "pft.full-parameter-inverse.deployment-bundle.v1",
        "scientific_source_freeze_sha256": FREEZE_SHA,
        "scientific_original_file_count": 11, "scientific_manifest_count": 1,
        "separate_supervisor_count": 1, "archive": {"name": target.name, "bytes": len(raw), "sha256": digest(raw)},
        "files": {name: {"bytes": len(value), "sha256": digest(value)} for name, value in sorted(entries.items())},
        "remote_bundle_directory": "/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/full_parameter_bundle_v1",
        "remote_output_directory": "/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219/full_parameter_inverse_run_v1",
        "deployed": False, "scientific_experiment_executed": False}
    with (HERE / "DEPLOYMENT_MANIFEST.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
        stream.write("\n")
    with (TRANSFER_ROOT / "TRANSFER_PAYLOAD.json").open("x") as stream:
        json.dump({"manifest": manifest, "archive_base64": base64.b64encode(raw).decode("ascii")},
                  stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
