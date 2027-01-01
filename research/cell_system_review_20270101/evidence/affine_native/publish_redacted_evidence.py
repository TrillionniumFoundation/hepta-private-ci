"""Publish labeled copies while retaining original receipt bytes privately.

Only explicit identity fields, occurrences of their known values, and named
path prefixes are replaced. Scientific numbers, statuses and artifact digests
are preserved. Embedded JSON strings are processed by the same rules.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

SENSITIVE_FIELDS = frozenset({"account", "requested_account", "account_identity_sha256",
    "endpoint", "kernel_id", "session_id", "profile_hash", "runtime_url", "kernel_url",
    "websocket_url", "ws_url", "ssh_target"})
FILES = ("installed_manifest.json", "installed_backend.json", "installed_validation.json",
         "hia_tool_receipts.json", "cloud_tool_observations.json", "hia_verified_build_v2.json",
         "native_full136_result.json", "canonical32_evaluation.json", "canonical32_measurements.json")
PATH_PREFIXES = (("/workspace/scratch/e6465dee9d0c", "<TASK_WORKSPACE>"),
                 ("/tmp/hepta-cell-e6465-repo", "<TASK_REPOSITORY>"),
                 ("/tmp/e6465d-affine-native-run-v1", "<NATIVE_RUN_DIR>"),
                 ("/tmp/e6465d-affine-native-v2.so", "<NATIVE_ARTIFACT_PATH>"))


def parsed_string(value):
    if isinstance(value, str) and value.lstrip().startswith(("{", "[")):
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            pass
    return None


def discover(value, found):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in SENSITIVE_FIELDS and isinstance(child, str) and child:
                found.add(child)
            if key == "bytes_hex" and isinstance(child, str):
                try:
                    discover(bytes.fromhex(child).decode("utf-8"), found)
                except (ValueError, UnicodeDecodeError):
                    pass
            discover(child, found)
    elif isinstance(value, list):
        for child in value:
            discover(child, found)
    else:
        decoded = parsed_string(value)
        if decoded is not None:
            discover(decoded, found)


def redact(value, substitutions):
    if isinstance(value, dict):
        result = {}
        for key, child in value.items():
            if key == "bytes_hex" and isinstance(child, str):
                try:
                    text = bytes.fromhex(child).decode("utf-8")
                    child = redact(text, substitutions).encode("utf-8").hex()
                except (ValueError, UnicodeDecodeError):
                    pass
            else:
                child = redact(child, substitutions)
            result[redact(key, substitutions)] = child
        return result
    if isinstance(value, list):
        return [redact(child, substitutions) for child in value]
    if not isinstance(value, str):
        return value
    decoded = parsed_string(value)
    if decoded is not None:
        return json.dumps(redact(decoded, substitutions), sort_keys=True, separators=(",", ":"))
    for original, replacement in substitutions.items():
        value = value.replace(original, replacement)
    for original, replacement in PATH_PREFIXES:
        value = value.replace(original, replacement)
    value = re.sub(r"/(?:home|Users)/[A-Za-z0-9_.-]+", "<USER_HOME>", value)
    value = re.sub(r"ssh://(?:[A-Za-z0-9_.-]+@)?[A-Za-z0-9_.-]+", "ssh://<CONFIGURED_HOST>", value)
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-root", required=True, type=Path)
    parser.add_argument("--public-root", required=True, type=Path)
    args = parser.parse_args()
    originals = {name: (args.raw_root / name).read_bytes() for name in FILES
                 if (args.raw_root / name).exists()}
    decoded = {name: json.loads(raw) for name, raw in originals.items()}
    found = set()
    for value in decoded.values():
        discover(value, found)
    substitutions = {value: f"<PRIVATE_ID_{index:03d}>" for index, value in enumerate(sorted(found), 1)}
    manifest = {"schema": "hepta.cell.redacted-evidence-map.v1", "copies_are_redacted": True,
                "numeric_results_and_statuses_modified": False,
                "identity_fields": sorted(SENSITIVE_FIELDS),
                "path_rules": ["named task workspace and temporary artifact prefixes", "/home/<username>",
                               "/Users/<username>", "ssh://<configured-host>"],
                "encoded_text_rule": "UTF-8 bytes_hex fields are decoded, redacted by the same rules and re-encoded; original byte counts and hashes still refer to the private raw receipt",
                "private_identity_value_count": len(substitutions), "files": []}
    for name, value in decoded.items():
        public = (json.dumps(redact(value, substitutions), indent=2, sort_keys=True) + "\n").encode()
        (args.public_root / name).write_bytes(public)
        manifest["files"].append({"filename": name,
            "original_bytes": len(originals[name]), "original_sha256": hashlib.sha256(originals[name]).hexdigest(),
            "public_bytes": len(public), "public_sha256": hashlib.sha256(public).hexdigest(),
            "redacted_copy": True})
    (args.public_root / "redaction_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    # This mapping is deliberately written only to the private evidence root.
    (args.raw_root / "private_redaction_values.json").write_text(json.dumps(substitutions, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"files": len(manifest["files"]), "private_values_replaced": len(substitutions)}))


if __name__ == "__main__":
    main()
