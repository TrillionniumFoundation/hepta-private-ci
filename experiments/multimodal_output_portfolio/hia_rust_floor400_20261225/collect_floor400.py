"""Preserve a completed or failed first run without executing any model again."""
import argparse
import json
from pathlib import Path
import zipfile
from floor400_io import json_bytes, sha, write_new


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--control-output", type=Path, required=True)
    parser.add_argument("--science-output", type=Path, required=True)
    parser.add_argument("--native-gate-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    payload = {}
    for prefix, root in (("source", options.source), ("inputs", options.package),
                         ("control", options.control_output), ("science", options.science_output)):
        if not root.is_dir():
            raise ValueError("required original directory is missing: " + prefix)
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise ValueError("symlink in retained original directory")
            if path.is_file():
                payload[prefix + "/" + str(path.relative_to(root))] = path.read_bytes()
    payload["native_gate.original.zip"] = options.native_gate_archive.read_bytes()
    manifest = {"schema": "hepta.rust-floor400.original-archive.v1", "manifest_self_excluded": True,
                "model_execution_by_collector": False, "originals_not_sanitized": True,
                "files": [{"path": name, "bytes": len(data), "sha256": sha(data)} for name, data in sorted(payload.items())]}
    with zipfile.ZipFile(options.output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
        archive.writestr("MANIFEST.json", json_bytes(manifest))
    with zipfile.ZipFile(options.output) as archive:
        if len(archive.namelist()) != len(payload)+1 or archive.testzip() is not None:
            raise ValueError("complete archive CRC or membership failed")
        for row in manifest["files"]:
            data = archive.read(row["path"])
            if len(data) != row["bytes"] or sha(data) != row["sha256"]:
                raise ValueError("original archive member identity differs")
    data = options.output.read_bytes()
    receipt = {"filename": options.output.name, "bytes": len(data), "sha256": sha(data),
               "payload_files": len(payload), "manifest_entries": len(payload), "zip_members": len(payload)+1,
               "all_member_sha_crc_verified": True, "private_host_paths_may_be_present": True,
               "git_publish_raw_archive": False, "scientific_execution": False}
    write_new(options.output.with_suffix(".ARCHIVE_CHECK.json"), json_bytes(receipt))
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
