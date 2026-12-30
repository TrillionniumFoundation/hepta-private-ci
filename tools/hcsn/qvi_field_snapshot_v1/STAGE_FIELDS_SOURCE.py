#!/usr/bin/env python3
"""Create-only source staging. Does not compile or execute a collector or model."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib

BEFORE_BYTES = 18313
BEFORE_SHA = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"
AFTER_BYTES = 18380
AFTER_SHA = "cd487fb910f2009c1354a077506d4f61406049715e2ac7e74da4cfed6fd68286"
APPEND = b'\n#[path = "certificate_snapshot.rs"]\npub mod certificate_snapshot;\n'
ADDED = {
    "certificate_snapshot.rs": (1249, "d87865931578f94ae390a874fa7620fba6737030a9ab13901fff3a5d96088883"),
    "collect_fields.rs": (5312, "d0d441e088f885c809b4f56bdc09cb7ac5e439b6bb2c91e83a53ff052aa5bd90"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path, size, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular non-symlink source: " + str(path))
    raw = path.read_bytes()
    if len(raw) != size or sha(raw) != digest:
        raise ValueError("source pin failed: " + str(path))
    return raw


def create(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError("full staging byte readback mismatch")
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-input", required=True, type=pathlib.Path)
    parser.add_argument("--package-root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent)
    parser.add_argument("--stage", required=True, type=pathlib.Path)
    args = parser.parse_args()
    before = read_pinned(args.native_input, BEFORE_BYTES, BEFORE_SHA)
    after = before + APPEND
    if len(after) != AFTER_BYTES or sha(after) != AFTER_SHA:
        raise ValueError("exact additive native hook mismatch")
    sources = {name: read_pinned(args.package_root / name, size, digest)
               for name, (size, digest) in ADDED.items()}
    args.stage.mkdir(parents=True, exist_ok=False)
    members = [create(args.stage / "hcsn_qvi.before.rs", before),
               create(args.stage / "hcsn_qvi.rs", after)]
    members += [create(args.stage / name, raw) for name, raw in sources.items()]
    if args.native_input.read_bytes() != before:
        raise ValueError("original native source changed while staging")
    receipt = {
        "schema": "hepta.qvi.field-snapshot.source-stage.v1",
        "status": "SOURCE_STAGED_NOT_COMPILED_NOT_EXECUTED",
        "original_native_unchanged": True, "original_forward_prefix_equal": after[:len(before)] == before,
        "appended_bytes": len(APPEND), "source_files": members,
        "compile_or_model_execution": False, "provider_calls": 0, "ordinary_ref_writes": 0,
        "required_next_step": "Root-reviewed normal build with actual compiler/target/binary identity, then normal collection",
        "source_build_provenance_is_not_proved_by_snapshot_self_declarations": True,
    }
    raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    create(args.stage / "SOURCE_STAGE.json", raw)
    print(json.dumps({"status": receipt["status"], "files": len(members),
                      "receipt_bytes": len(raw), "receipt_sha256": sha(raw)}))


if __name__ == "__main__":
    main()
