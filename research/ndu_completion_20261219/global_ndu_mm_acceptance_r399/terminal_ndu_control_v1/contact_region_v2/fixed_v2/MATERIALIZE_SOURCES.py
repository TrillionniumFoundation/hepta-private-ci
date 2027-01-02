#!/usr/bin/env python3
"""Materialize exact reviewed sources only; never import or run a solver."""
import argparse
import hashlib
import json
import os
from pathlib import Path

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("destination", type=Path)
    args = ap.parse_args()
    here = Path(__file__).resolve().parent
    old = here.parent.parent / "fixed_seven_v1"
    manifest_raw = (here / "SOURCE_INPUTS.json").read_bytes()
    expected_manifest = {
        "bytes": 1787,
        "sha256": "4809f0a6683bd224106a1e816b7172f2fc94933e756dfc1530e705a73f58dee1",
    }
    if pin(manifest_raw) != expected_manifest:
        raise ValueError("source manifest mismatch")
    manifest = json.loads(manifest_raw)
    locations = {
        "RUN_OWNER.py": here,
        "finite_terminal_control.py": old,
        "finite_terminal_reference.py": old,
        "contact_region_helpers.py": here.parent,
        "contact_region_control.py": here.parent,
        "qualify_contact_regions.py": here,
        "PREPARE_SOURCE_ONLY.py": here,
        "DECODE_RESULT.py": old,
        "CONTACT_INPUTS.json": here,
    }
    if set(manifest["files"]) != set(locations):
        raise ValueError("source file set mismatch")
    checked = {}
    for name, parent in locations.items():
        raw = (parent / name).read_bytes()
        if pin(raw) != manifest["files"][name]:
            raise ValueError("source mismatch: " + name)
        checked[name] = raw
    checked["SOURCE_INPUTS.json"] = manifest_raw
    args.destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    receipts = []
    for name, raw in checked.items():
        path = args.destination / name
        with path.open("xb") as output:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        if path.read_bytes() != raw:
            raise ValueError("destination readback mismatch: " + name)
        receipts.append({"name": name, **pin(raw)})
    print(json.dumps({
        "status": "SOURCE_MATERIALIZED_ONLY",
        "candidate_calls": 0,
        "files": receipts,
    }, sort_keys=True))

if __name__ == "__main__":
    main()
