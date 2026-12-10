#!/usr/bin/env python3
"""Check actual isolated Cargo resolution against the original package pins."""
import argparse
import hashlib
import json
from pathlib import Path
import tomllib


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", required=True)
    parser.add_argument("--upstream", required=True)
    args = parser.parse_args()
    actual_bytes = Path(args.lock).read_bytes()
    upstream_bytes = Path(args.upstream).read_bytes()
    actual = tomllib.loads(actual_bytes.decode())["package"]
    upstream = tomllib.loads(upstream_bytes.decode())["package"]
    pins = {(p["name"], p["version"], p.get("source")): p.get("checksum") for p in upstream}
    for package in actual:
        key = (package["name"], package["version"], package.get("source"))
        assert key in pins, f"new or changed dependency: {key}"
        assert pins[key] == package.get("checksum"), f"checksum mismatch: {key}"
    print(json.dumps({"passed": True, "resolved_packages": len(actual),
        "actual_lock_sha256": hashlib.sha256(actual_bytes).hexdigest(),
        "upstream_lock_sha256": hashlib.sha256(upstream_bytes).hexdigest(),
        "all_package_versions_sources_and_checksums_match_upstream": True}, indent=2))


if __name__ == "__main__":
    main()
