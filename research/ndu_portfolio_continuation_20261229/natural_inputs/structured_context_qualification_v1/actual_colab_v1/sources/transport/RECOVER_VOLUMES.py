"""Verify fixed volumes and optionally restore individual bounded members.

No full logical ZIP is written to disk. Private groups remain private; no Tensor
is deserialized and no model, root solver, or training routine is imported.
"""
import argparse
import json
import os
from pathlib import Path
from volume_stream import FILE_CAP, VolumeReader, file_identity, verify_members


def recover(artifacts, manifest_path, expected_sha256, group, output=None):
    artifacts, manifest_path = Path(artifacts), Path(manifest_path)
    if file_identity(manifest_path)["sha256"] != expected_sha256:
        raise ValueError("exact artifact manifest identity")
    manifest = json.loads(manifest_path.read_bytes())
    if (manifest["schema"] != "hepta.structured-context-artifact-manifest.v1"
            or manifest["whole_scientific_tree_quiescent_before_io"] is not True
            or manifest["original_full_zip_materialized"] is not False
            or manifest["original_member_files_retained"] is not True):
        raise ValueError("reviewed streaming artifact contract")
    count = 4 if group == "public" else 24 if group == "private" else None
    if count is None:
        raise ValueError("explicit archive group")
    row = manifest["archives"][group]
    delivery = row["delivery"]
    expected = manifest["logical_archive_identities"][group]
    if (expected != row["logical_archive_identity"] or expected != delivery["logical_original"]
            or delivery["fixed_volume_count"] != count
            or row["is_private"] != (group == "private")
            or row["file"] != "training_" + group + "_results.zip"):
        raise ValueError("logical archive identity binding")
    reader = VolumeReader(artifacts, "training_" + group, count, delivery["volumes"], expected)
    destination = None
    if output is not None:
        destination = Path(output)
        destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    complete = row["archive_complete"] is True
    error = None
    verified = False
    try:
        if complete:
            verified = verify_members(reader, row["members"], destination)
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:1024])
    finally:
        reader.close()
    report = dict(schema="hepta.structured-context-streaming-recovery.v1",
        passed=complete and verified, group=group, is_private=group == "private",
        exact_accepted_stream_identity=expected, accepted_stream_prefix_verified=True,
        producer_archive_complete=complete, member_crc_and_sha_verified=verified,
        members_extracted=bool(destination is not None and verified),
        partial_recovery_files_retained=destination is not None and error is not None,
        original_full_zip_materialized=False, tensors_deserialized=False,
        scientific_calls=0, error=error)
    if destination is not None:
        raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
        if len(raw) > FILE_CAP:
            raise ValueError("bounded recovery receipt")
        with (destination / "RECOVERY_RECEIPT.json").open("xb") as stream:
            os.chmod(stream.name, 0o600)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps(report, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--group", required=True, choices=("public", "private"))
    parser.add_argument("--output", help="new directory for bounded individual members, never a full ZIP")
    arguments = parser.parse_args()
    raise SystemExit(recover(arguments.artifacts, arguments.manifest,
        arguments.manifest_sha256, arguments.group, arguments.output))
