"""Verify signed external receipt envelopes without claiming typed acceptance.

Successful envelope verification does not establish deployment, recovery,
rollback or operator outcomes. Existing typed evidence verifiers make those
separate decisions when the actual typed payloads are supplied.
"""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import time

from .control_plane import EngineeringError
from .external_production_transport import (
    OpenSslPublicKeyTrustStore,
    _read_regular_file,
    _decode_json,
    PublicKeyBinding,
    load_external_receipts,
    verify_external_production_bundle,
)

_SCHEMA = "hepta.control-engineering-external-envelope-verification.v1"
_MAX_KEY_MANIFEST_BYTES = 1_048_576


def _load_bindings(path: Path) -> dict[tuple[str, str], PublicKeyBinding]:
    try:
        raw = _read_regular_file(
            path, _MAX_KEY_MANIFEST_BYTES, "public key manifest size"
        )
        value = _decode_json(
            raw,
            _MAX_KEY_MANIFEST_BYTES,
            "public key manifest input",
            duplicate_code="duplicate JSON key",
        )
    except EngineeringError as error:
        raise ValueError(str(error)) from None
    if not isinstance(value, list) or not value or len(value) > 128:
        raise ValueError("public key manifest must be a nonempty array")
    result: dict[tuple[str, str], PublicKeyBinding] = {}
    for row in value:
        if not isinstance(row, dict) or set(row) != {
            "issuer",
            "signingIdentity",
            "publicKeyPath",
            "algorithm",
        }:
            raise ValueError("invalid public key manifest row")
        issuer = row.get("issuer")
        identity = row.get("signingIdentity")
        public_key_path = row.get("publicKeyPath")
        algorithm = row.get("algorithm")
        if not all(
            isinstance(item, str) and item
            for item in (issuer, identity, public_key_path, algorithm)
        ):
            raise ValueError("invalid public key manifest row")
        if (
            any(len(item.encode("utf-8")) > 256 for item in (issuer, identity))
            or len(public_key_path) > 4096
        ):
            raise ValueError("public key manifest field limit")
        key_path = Path(public_key_path)
        if not key_path.is_absolute():
            key_path = path.parent / key_path
        key = (issuer, identity)
        if key in result:
            raise ValueError("duplicate public key identity")
        result[key] = PublicKeyBinding(str(key_path), algorithm)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipts", required=True, type=Path)
    parser.add_argument("--public-keys", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-tree", required=True)
    parser.add_argument("--target-digest", required=True)
    parser.add_argument("--now-ns", type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if os.path.lexists(args.output):
            raise FileExistsError("output already exists")
        now_ns = time.time_ns() if args.now_ns is None else args.now_ns
        trust = OpenSslPublicKeyTrustStore(_load_bindings(args.public_keys))
        receipts = load_external_receipts(args.receipts)
        decision = verify_external_production_bundle(
            receipts,
            trust,
            expected_source_commit=args.source_commit,
            expected_source_tree=args.source_tree,
            expected_target_digest=args.target_digest,
            now_ns=now_ns,
        )
        value = {
            "schema": _SCHEMA,
            "decision": asdict(decision),
            "verificationScope": "external_receipt_envelopes_only",
            "verificationTimeNs": now_ns,
            "explicitVerificationTime": args.now_ns is not None,
            "typedAcceptancePerformed": False,
            "productionImplementationChanged": False,
            "activationPerformed": False,
            "releasePerformed": False,
        }
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
    except (OSError, ValueError, EngineeringError) as error:
        print(
            json.dumps({"schema": _SCHEMA, "status": "rejected", "error": str(error)})
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
