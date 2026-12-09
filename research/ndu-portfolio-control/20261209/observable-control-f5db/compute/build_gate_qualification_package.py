"""Preserve an exact frozen qualification source; never run scientific code."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--execution-command", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest_bytes = (args.source / "SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(manifest_bytes).hexdigest() == args.expected_manifest_sha256
    manifest = json.loads(manifest_bytes)
    assert type(manifest["files"]) is dict
    expected_names = set(manifest["files"]) | {"SOURCE_MANIFEST.json"}
    actual = {path.relative_to(args.source).as_posix(): path for path in args.source.rglob("*") if path.is_file()}
    assert set(actual) == expected_names
    files = {}
    for name, path in sorted(actual.items()):
        assert not path.is_symlink()
        data = path.read_bytes()
        if name != "SOURCE_MANIFEST.json":
            assert hashlib.sha256(data).hexdigest() == manifest["files"][name]
        files[name] = data
    command_bytes = args.execution_command.read_bytes()
    command = json.loads(command_bytes)
    assert command["source_manifest_sha256"] == args.expected_manifest_sha256
    assert command["alpha_reserved"] is False and command["main_gate_cases"] == 0
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:xz", preset=6) as archive:
        for name, data in files.items():
            member = tarfile.TarInfo(name)
            member.mode, member.mtime, member.size = 0o600, 0, len(data)
            archive.addfile(member, io.BytesIO(data))
    payload = stream.getvalue()
    result = {"schema": "hepta.noncapital-eight-root.frozen-source-package.v1",
              "source_manifest_sha256": args.expected_manifest_sha256,
              "source_files_including_manifest": len(files),
              "original_source_bytes": sum(len(data) for data in files.values()),
              "source_archive_bytes": len(payload), "source_archive_sha256": hashlib.sha256(payload).hexdigest(),
              "execution_command_sha256": hashlib.sha256(command_bytes).hexdigest(),
              "source_bytes_modified": False, "model_weights_or_private_inputs_included": False,
              "scientific_calls": 0, "alpha_reserved": False, "main_gate_cases": 0}
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in {"FROZEN_SOURCE.tar.xz": payload, "SOURCE_MANIFEST.json": manifest_bytes,
                       "EXECUTION_COMMAND.json": command_bytes,
                       "PACKAGE.json": (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()}.items():
        with (args.output / name).open("xb") as handle:
            handle.write(data)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
