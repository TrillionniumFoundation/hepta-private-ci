#!/usr/bin/env python3
"""Execute the original byte-bound spelling review on its frozen text inputs.

The current repository scan and its existing custody checks remain independent
required checks. This snapshot never replaces current files or spelling policy.
"""

import argparse
import base64
import json
from pathlib import Path
import tempfile

import hepta_codespell_guard as guard


EXPECTED_MANIFEST_SHA256 = (
    "b46cc361ba2e0ae76eb27b648f4d18deb0a8cf89fdd2df3fbce06a7addb08c01"
)
FROZEN_INPUTS = "scripts/fixtures/codespell_80c6/frozen_inputs.json"
FROZEN_SCHEMA = "hepta.codespell-frozen-inputs.v1"
FROZEN_PATHS = frozenset(
    {
        ".codespellrc",
        ".codespellignore",
        "tools/hcsn/feasible_target_control_20261227/RESULT.md",
    }
)


def source_bytes(root, relative, cap, checks):
    raw = guard.read_bounded(guard.regular_path(root, relative), cap)
    checks[relative] = guard.digest(raw)
    return raw


def prepare_snapshot(root, snapshot, checks):
    manifest = source_bytes(root, guard.MANIFEST, guard.MAX_MANIFEST_BYTES, checks)
    guard.require(
        guard.digest(manifest) == EXPECTED_MANIFEST_SHA256,
        "frozen review manifest identity changed",
    )
    document = json.loads(manifest)
    packet = json.loads(
        source_bytes(root, FROZEN_INPUTS, guard.MAX_MANIFEST_BYTES, checks)
    )
    guard.require(packet.get("schema") == FROZEN_SCHEMA, "frozen input schema changed")
    frozen = packet.get("inputs")
    guard.require(
        isinstance(frozen, dict) and set(frozen) == FROZEN_PATHS,
        "frozen input path set changed",
    )
    pins = dict(document["config_pins"])
    for row in document["files"]:
        guard.require(row["path"] not in pins, "duplicate snapshot input")
        pins[row["path"]] = {"bytes": row["bytes"], "sha256": row["sha256"]}
    guard.require(FROZEN_PATHS <= pins.keys(), "frozen inputs are not in review")
    for relative, pin in pins.items():
        if relative in frozen:
            encoded = frozen[relative]
            guard.require(isinstance(encoded, str), "invalid frozen input")
            raw = base64.b64decode(encoded, validate=True)
        else:
            raw = source_bytes(root, relative, guard.MAX_REVIEWED_FILE_BYTES, checks)
        guard.require(
            len(raw) == pin["bytes"] and guard.digest(raw) == pin["sha256"],
            f"frozen input bytes changed: {relative}",
        )
        destination = snapshot / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
    manifest_path = snapshot / guard.MANIFEST
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(manifest)
    # Reuse the complete parser and input validation before invoking any tool.
    reviewed, verified, _, manifest_digest = guard.read_manifest(
        snapshot, guard.MANIFEST
    )
    guard.verify_inputs(snapshot, guard.MANIFEST, manifest_digest, reviewed, verified)


def verify_sources(root, checks):
    for relative, expected in checks.items():
        cap = guard.MAX_REVIEWED_FILE_BYTES
        raw = guard.read_bounded(guard.regular_path(root, relative), cap)
        guard.require(
            guard.digest(raw) == expected,
            f"source changed during frozen review: {relative}",
        )


def run_snapshot(root, audit, executable):
    root = Path(root).resolve(strict=True)
    audit = Path(audit)
    parent = audit.parent.resolve(strict=True)
    guard.require(
        parent != root and root not in parent.parents,
        "audit output must be outside the current repository",
    )
    audit = parent / audit.name
    audit.mkdir(mode=0o700)
    result = {
        "schema": "hepta.codespell-frozen-review-result.v1",
        "complete": False,
        "status": "failed",
        "input_checks": [],
        "manifest_sha256": EXPECTED_MANIFEST_SHA256,
        "current_repository_scan_replaced": False,
    }
    checks = {}
    try:
        with tempfile.TemporaryDirectory(
            prefix="codespell-frozen-review-"
        ) as temporary:
            snapshot = Path(temporary).resolve()
            prepare_snapshot(root, snapshot, checks)
            result["input_checks"].append("before")
            try:
                result["native"] = guard.run(snapshot, audit / "native", executable)
            finally:
                verify_sources(root, checks)
                result["input_checks"].append("after")
            guard.require(result["native"]["complete"], "native frozen review rejected")
        result.update(complete=True, status="accepted_frozen_review")
    except (guard.Rejected, OSError, ValueError, KeyError, TypeError) as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        result["source_pins"] = checks
        with (audit / "result.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-dir", type=Path, required=True)
    parser.add_argument("--codespell", required=True)
    args = parser.parse_args()
    result = run_snapshot(Path.cwd(), args.audit_dir, args.codespell)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
