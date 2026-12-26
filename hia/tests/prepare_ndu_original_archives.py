#!/usr/bin/env python3
"""Prepare exact original registry archives before the offline NDU gate."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import urllib.request


EXPECTATIONS = Path(__file__).parent / "fixtures/ndu_original_reference/dependency-authority/archive-expectations.json"
EXPECTATIONS_BYTES = 12173
EXPECTATIONS_SHA256 = "24baf50f2a7992142ca64dfdaea6bcdcfb142442a35527edb683046445ca9c00"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def expectations():
    raw = EXPECTATIONS.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (EXPECTATIONS_BYTES, EXPECTATIONS_SHA256):
        raise ValueError("original archive expectations changed")
    value = json.loads(raw)
    packages = value["packages"]
    if (value["schema"] != "hepta.stage1.ndu-archive-expectations-registry.v2"
            or len(packages) != 10 or value["package_count"] != 10):
        raise ValueError("original archive inventory differs")
    names = set()
    for package in packages:
        filename = package["name"] + "-" + package["version"] + ".crate"
        if (package["registry"] != REGISTRY
                or not re.fullmatch(r"[a-z0-9_-]+", package["name"])
                or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", package["version"])
                or filename in names
                or package["archive"]["sha256"] != package["original_lock_checksum"]):
            raise ValueError("original registry identity differs")
        names.add(filename)
    return packages


def checked_archive(path, expected):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size != expected["bytes"]:
        raise ValueError("cached original archive kind or length differs: " + str(path))
    with path.open("rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
    after = path.lstat()
    if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
            or len(raw) != expected["bytes"]
            or hashlib.sha256(raw).hexdigest() != expected["sha256"]):
        raise ValueError("cached original archive bytes differ: " + str(path))
    return {"path": str(path), **expected}


def prepare(cache, packages, report):
    cache = Path(cache).absolute()
    cache.mkdir(parents=True, exist_ok=True)
    if cache.is_symlink() or not cache.is_dir():
        raise ValueError("ordinary registry cache directory required")
    for package in packages:
        filename = package["name"] + "-" + package["version"] + ".crate"
        destination = cache / filename
        expected = package["archive"]
        row = {"name": package["name"], "version": package["version"], "downloaded": False}
        report["archives"].append(row)
        try:
            row.update(checked_archive(destination, expected))
            continue
        except FileNotFoundError:
            pass
        url = "https://static.crates.io/crates/" + package["name"] + "/" + filename
        row["url"] = url
        # Downloads precede the offline validator. A corrupt existing archive is
        # rejected above, and a new file is published only after exact admission.
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(expected["bytes"] + 1)
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise ValueError("downloaded original archive differs: " + filename)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=cache, prefix=".hia-original-", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, destination)
                row["downloaded"] = True
            except FileExistsError:
                # Another cache writer may have installed the same immutable
                # archive. Its bytes still must pass the original identity.
                pass
            row.update(checked_archive(destination, expected))
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    for row in report["archives"]:
        checked_archive(Path(row["path"]), row)
    report["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(os.environ.get("CARGO_HOME", Path.home() / ".cargo")) / "registry/cache/index.crates.io-1949cf8c6b5b557f"
    parser.add_argument("--archive-cache", type=Path, default=default)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = {"schema": "codex.hia.ndu-original-archive-preparation.v1", "passed": False,
              "archives": [], "original_expectations_sha256": EXPECTATIONS_SHA256,
              "offline_validator_changed": False, "historical_success_transferred": False}
    try:
        prepare(args.archive_cache, expectations(), report)
        expectations()
    except Exception as error:
        report.update(passed=False, error=f"{type(error).__name__}: {error}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": report["passed"], "archives": len(report["archives"]),
                      "report": str(args.report)}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
