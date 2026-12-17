"""Materialize the reviewed single-file wrapper; no scientific/source imports."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import re

PINS = {
    "base_manifest": [
        "references/original_base_manifest.json",
        2155,
        "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
    ],
    "frozen_legacy_wrapper": [
        "frozen_legacy_wrapper.py",
        16229,
        "6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866"
    ],
    "inventory": [
        "references/frozen_inventory.json",
        26093,
        "fa3a594f21f21681ca3c93823dafb5a8bb37e1842801619951912f362296ff9c"
    ],
    "priority_common": [
        "priority_common.py",
        10494,
        "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e"
    ],
    "priority_phase": [
        "priority_phase.py",
        5614,
        "20baba3f3f348a419fc113b807783d2afa8e0548584d8139b6d3b52800144d71"
    ],
    "priority_writer": [
        "priority_writer.py",
        13175,
        "d0486a1e847da35e97f0100418b4df15e06ccd8d45a2d6b7c873432c1d08d46a"
    ],
    "provider_export_mirror": [
        "provider_export_mirror.py",
        9889,
        "222a86b7b484dc2e65304ba04f15893f759e19392c9cf10889e849b421c7f185"
    ],
    "template": [
        "cloud_priority_wrapper_template.py",
        11672,
        "dfeb21502554de2239d016250cd079e6c14a54e42e003588877e3d16bcdcbf03"
    ]
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--transport-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", args.transport_id):
        raise ValueError("invalid transport identity")
    if args.transport_id in ("ndu-generator-step-projection-20261215-v1",
                             "ndu-generator-step-projection-20261216-attempt2"):
        raise ValueError("new wrapper may not reuse original scientific/transport identity")
    bundle, template = {}, None
    for name, (path, size, expected) in sorted(PINS.items()):
        raw = (args.source_root/path).read_bytes()
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("source pin mismatch: "+name)
        if name not in ("inventory", "base_manifest"):
            ast.parse(raw, filename=path)
        if name == "template":
            template = raw.decode()
        else:
            bundle[name] = {"bytes": len(raw), "data": base64.b64encode(raw).decode(), "sha256": expected}
    if template.count("\nBUNDLE = None\n") != 1 or template.count("\nTRANSPORT_ID = None\n") != 1:
        raise ValueError("template substitution markers")
    rendered = template.replace("\nBUNDLE = None\n", "\nBUNDLE = "+json.dumps(bundle, sort_keys=True, separators=(",", ":"))+"\n")
    rendered = rendered.replace("\nTRANSPORT_ID = None\n", "\nTRANSPORT_ID = "+json.dumps(args.transport_id)+"\n")
    raw = rendered.encode()
    ast.parse(raw, filename="cloud_priority_wrapper.py")
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "transport_id": args.transport_id, "embedded_inputs": len(bundle),
                      "scientific_execution": False, "provider_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
