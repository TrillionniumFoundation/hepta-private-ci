"""Validate the fixed reviewed Cargo.lock blob returned by the GitHub API."""

import argparse
import base64
import json
from pathlib import Path

import verify_hepta_lock_proposal as verifier


REVIEWED_LOCK = {
    "bytes": 420194,
    "gitBlob": "6fbb0f259f88561dcbd4d8800760a3eb4bb0ed77",
    "sha256": "40d958761bb6574b008a804ff4c025fbfa498ac16c7a276ea0545c8e52b0f3d4",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    response = json.loads(
        verifier.read_regular(args.response, 1024 * 1024),
        object_pairs_hook=verifier.pairs,
    )
    if not isinstance(response, dict) or (
        response.get("sha"),
        response.get("size"),
        response.get("encoding"),
    ) != (REVIEWED_LOCK["gitBlob"], REVIEWED_LOCK["bytes"], "base64"):
        raise ValueError("GitHub response does not identify the reviewed lock blob")
    encoded = response.get("content")
    if not isinstance(encoded, str):
        raise ValueError("GitHub response has no encoded blob content")
    body = base64.b64decode("".join(encoded.split()), validate=True)
    if verifier.pin(body) != REVIEWED_LOCK:
        raise ValueError("GitHub response content differs from the reviewed lock blob")
    with args.output.open("xb") as output:
        output.write(body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
