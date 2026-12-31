"""Verify/recover logical volumes; private extraction requires explicit choice."""
import argparse
import json
from pathlib import Path
from transport_io import document, file_identity
from volume_stream import VolumeReader, verify_members


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--group", choices=("public", "private"), default="public")
    parser.add_argument("--output", required=True)
    parser.add_argument("--preserve-incomplete-stream", action="store_true")
    args = parser.parse_args()
    source = Path(args.manifest)
    if file_identity(source)["sha256"] != args.manifest_sha256:
        raise ValueError("exact delivered manifest")
    manifest = json.loads(source.read_bytes())
    if manifest["schema"] != "hepta.direct-stem-compatibility-artifact-manifest.v1":
        raise ValueError("artifact manifest schema")
    row = manifest["archives"][args.group]
    expected = row["logical_archive_identity"]
    if expected != row["delivery"]["logical_original"]:
        raise ValueError("logical byte identity crosslink")
    count = 4 if args.group == "public" else 24
    reader = VolumeReader(source.parent, "training_"+args.group, count,
                          row["delivery"]["volumes"], expected)
    output = Path(args.output)
    output.mkdir(mode=0o700, exist_ok=False)
    valid = False
    try:
        if row["archive_complete"]:
            verify_members(reader, row["members"], output/"members")
            valid = True
        elif args.preserve_incomplete_stream:
            import os
            reader.seek(0)
            with (output/"INCOMPLETE_LOGICAL_STREAM.bin").open("xb") as stream:
                for block in iter(lambda: reader.read(1024*1024), b""):
                    if stream.write(block) != len(block):
                        raise OSError("short exact stream write")
                stream.flush()
                os.fsync(stream.fileno())
        else:
            raise ValueError("incomplete archive; request explicit raw-prefix preservation")
    finally:
        reader.close()
    document(output/"RECOVERY.json", dict(schema="hepta.direct-stem-recovery.v1",
        group=args.group, logical_identity=expected, logical_identity_verified=True,
        archive_complete=row["archive_complete"], member_verification_completed=valid,
        private_group_explicitly_selected=args.group=="private",
        tensor_deserialization=False, scientific_success_inferred=False))


if __name__ == "__main__":
    main()
