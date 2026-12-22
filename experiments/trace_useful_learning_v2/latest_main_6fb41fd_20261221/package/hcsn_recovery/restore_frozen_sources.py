#!/usr/bin/env python3
"""Materialize the byte-pinned historical v3/v4 source closure in a NEW directory.

This program never imports experiment modules, starts a worker, compiles, or trains.
The frozen protocols are copied unchanged and their 12 source pins are checked
before the first destination write and again on the copied tree.
"""
from pathlib import Path
import argparse
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parent
PATHS = (
    "codex-rs/hepta-neuron/src/hcsn_qvi.rs",
    "tools/hcsn/inverse_force_20261221/inverse_force.rs",
    "tools/hcsn/inverse_force_20261221/force_collocation.rs",
    "tools/hcsn/inverse_force_20261221/force_solver.py",
    "tools/hcsn/qvi_sensitivity_20261221/training_common.rs",
    "tools/hcsn/reachable_inverse_20261221/reachability.rs",
    "tools/hcsn/reachable_inverse_20261221/reachable_targets.py",
    "tools/hcsn/reachable_inverse_20261221/run_reachable_inverse.py",
    "tools/hcsn/reachable_inverse_20261221/PROTOCOL.json",
    "tools/hcsn/feedback_edit_20261221/feedback_parent.py",
    "tools/hcsn/feedback_edit_20261221/run_feedback_edit.py",
    "tools/hcsn/feedback_edit_20261221/PROTOCOL.json",
)
PROTOCOLS = (
    (
        "tools/hcsn/reachable_inverse_20261221/PROTOCOL.json",
        "4857f5eff1b94f56aa75a0d725d380a5450b32f9d883ffdadbdafc8fdf8ec4f2",
        "v2_sources", 5,
    ),
    (
        "tools/hcsn/feedback_edit_20261221/PROTOCOL.json",
        "cca9b1638d145d24ce8662fb6303526a1f61a60967dc3de1b40c3d64b04b53bd",
        "sealed_sources", 7,
    ),
)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
def verify_pins(contents):
    checked = []
    for name, protocol_hash, field, count in PROTOCOLS:
        if digest(contents[name]) != protocol_hash:
            raise ValueError("frozen protocol identity mismatch: " + name)
        document = json.loads(contents[name])
        pins = document[field]
        if not isinstance(pins, dict) or len(pins) != count:
            raise ValueError("unexpected frozen pin set: " + name)
        for path, expected in pins.items():
            if path not in contents:
                raise ValueError("source absent from closure: " + path)
            observed = digest(contents[path])
            if observed != expected:
                raise ValueError("sealed source identity mismatch: " + path)
            checked.append({
                "protocol": name, "path": path, "sha256": observed, "matches": True,
            })
    if len(checked) != 12:
        raise ValueError("expected exactly 12 checked source pins")
    return checked
def load_payload():
    manifest_path = ROOT / "SOURCE_CLOSURE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_bytes())
    rows = manifest["files"]
    if len(rows) != len(PATHS) or {x["path"] for x in rows} != set(PATHS):
        raise ValueError("unexpected source closure paths")
    by_path = {x["path"]: x for x in rows}
    contents = {}
    for path in PATHS:
        source = ROOT / "payload" / path
        if source.is_symlink() or not source.is_file():
            raise ValueError("source must be a regular file: " + path)
        data = source.read_bytes()
        row = by_path[path]
        if len(data) != row["bytes"] or digest(data) != row["sha256"] or git_blob(data) != row["git_blob"]:
            raise ValueError("closure source identity mismatch: " + path)
        contents[path] = data
    pins = verify_pins(contents)
    return contents, pins, digest(manifest_path.read_bytes())
def main():
    if not __debug__:
        raise RuntimeError("optimized Python is not an accepted recovery verification mode")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Absolute new directory; existing paths are refused")
    args = parser.parse_args()
    output = args.output
    if not output.is_absolute():
        raise ValueError("--output must be absolute")
    if output.exists() or output.is_symlink():
        raise ValueError("output already exists; source trees are never overwritten")
    if not output.parent.is_dir():
        raise ValueError("output parent must already exist")
    contents, preflight_pins, manifest_hash = load_payload()
    # All identities and all 12 pins have been checked before the first mutation.
    output.mkdir(exist_ok=False)
    for path in PATHS:
        target = output / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(contents[path])
    copied = {path: (output / path).read_bytes() for path in PATHS}
    if any(copied[path] != contents[path] for path in PATHS):
        raise RuntimeError("copied source bytes differ")
    postflight_pins = verify_pins(copied)
    receipt = {
        "schema": "hepta.hcsn.frozen-source.restore-receipt.v1",
        "source_closure_manifest_sha256": manifest_hash,
        "restore_program_sha256": digest(Path(__file__).read_bytes()),
        "new_output_directory": str(output),
        "source_files": len(PATHS),
        "prewrite_pins_checked": len(preflight_pins),
        "postwrite_pins_checked": len(postflight_pins),
        "source_bytes_identical": True,
        "frozen_protocols_unchanged": True,
        "existing_checkout_modified": False,
        "model_solver_compiler_runs": 0,
        "pin_rows": postflight_pins,
        "scope": "Source-byte reproduction preconditions only; no new native execution or task-quality qualification.",
    }
    with (output / "RESTORE_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt, indent=2))
if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print(type(error).__name__ + ": " + str(error), file=sys.stderr)
        sys.exit(2)
