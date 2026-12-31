"""Prepare the exact frozen NDU archives before the offline reference producer.

This entry point only prepares dependency input data. It never invokes Cargo,
extracts sources, changes the frozen fixture, or grants execution qualification.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import stat
import sys
import tempfile
import tomllib
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
import ndu_original_archive_inputs as archives
import ndu_original_runtime as runtime


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def locked_inputs():
    bound = runtime.fixture_inputs()
    fixture = runtime.FIXTURE
    expectation = fixture / "dependency-authority/archive-expectations.json"
    _, raw = runtime.check_identity(bound["files"][str(expectation)], collect=True)
    expected = json.loads(raw)
    lock_path = fixture / "frozen/codex-rs/Cargo.lock.txt"
    _, lock_raw = runtime.check_identity(bound["files"][str(lock_path)], collect=True)
    lock = tomllib.loads(lock_raw.decode("utf-8"))
    packages = expected["packages"]
    runtime.require(len(packages) == 10 and len({p["name"] for p in packages}) == 10,
                    "the ten frozen NDU packages are required")
    for package in packages:
        name, version = package["name"], package["version"]
        runtime.require(re.fullmatch(r"[A-Za-z0-9_-]+", name) is not None
                        and re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version) is not None,
                        "noncanonical frozen package name or version")
        matches = [p for p in lock["package"]
                   if p["name"] == name and p["version"] == version
                   and p.get("source") == REGISTRY]
        runtime.require(len(matches) == 1 and package["registry"] == REGISTRY
                        and matches[0]["checksum"] == package["original_lock_checksum"]
                        == package["archive"]["sha256"],
                        "archive identity differs from the original Cargo lock")
    return expected, bound


def ensure_directory(directory):
    runtime.require(directory.is_absolute() and ".." not in directory.parts,
                    "archive directory must be an absolute canonical path")
    for part in reversed((directory, *directory.parents)):
        part.mkdir(mode=0o700, exist_ok=True)
        runtime.require(stat.S_ISDIR(part.lstat().st_mode),
                        "archive directory must not contain symlinks")


def archive_identity(path, expected):
    info = runtime.identity(path, maximum=expected["bytes"])
    runtime.require(all(info[key] == expected[key] for key in ("bytes", "sha256")),
                    "cached original archive bytes differ")
    return info


def download_archive(package, path):
    name = package["name"] + "-" + package["version"] + ".crate"
    url = "https://static.crates.io/crates/" + package["name"] + "/" + name
    expected = package["archive"]
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
    with urllib.request.urlopen(request, timeout=30,
                                context=ssl.create_default_context()) as response:
        runtime.require(response.status == 200 and response.geturl() == url
                        and response.headers.get("Content-Encoding", "identity") == "identity",
                        "original crate HTTP response or final URL differs")
        raw = response.read(expected["bytes"] + 1)
    runtime.require(len(raw) == expected["bytes"]
                    and hashlib.sha256(raw).hexdigest() == expected["sha256"],
                    "downloaded archive differs from its original lock checksum or length")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o644)
    archive_identity(path, expected)
    return url


def prepare(archive_cache):
    expected, bound = locked_inputs()
    ensure_directory(archive_cache)
    packages = expected["packages"]
    destinations = {}
    missing = []
    # Reject every bad existing entry before downloading or publishing any file.
    for package in packages:
        path = archive_cache / (package["name"] + "-" + package["version"] + ".crate")
        destinations[package["name"]] = path
        try:
            path.lstat()
        except FileNotFoundError:
            missing.append(package)
        else:
            archive_identity(path, package["archive"])
    transfers = []
    with tempfile.TemporaryDirectory(prefix=".hia-ndu-archives-", dir=archive_cache) as directory:
        staging = Path(directory)
        selected = dict(destinations)
        for package in missing:
            path = staging / destinations[package["name"]].name
            url = download_archive(package, path)
            selected[package["name"]] = path
            transfers.append({"name": package["name"], "version": package["version"], "url": url})
        # Restore the bound upstream framing exactly as the original producer does.
        authority = staging / "authority"
        authority.mkdir(mode=0o700)
        for row in bound["manifests"]["dependency-source-manifest.json"]["files"]:
            stored = row["stored"]
            if stored.startswith("dependency-authority/upstream/"):
                relative = stored.removeprefix("dependency-authority/").removesuffix(".txt")
                destination = authority / relative
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                _, raw = runtime.check_identity(
                    bound["files"][str(runtime.FIXTURE / stored)], collect=True)
                runtime.write_bytes(destination, raw)
        # Reuse the original complete registry/upstream data admission. No Cargo runs here.
        data_admission = archives.admit_archive_manifests(expected, selected, authority)
        for info in bound["files"].values():
            runtime.check_identity(info)
        for package in missing:
            path = selected[package["name"]]
            destination = destinations[package["name"]]
            try:
                # Atomic publication without replacing a concurrently created cache entry.
                os.link(path, destination)
            except FileExistsError:
                archive_identity(destination, package["archive"])
            else:
                path.unlink()
        identities = [archive_identity(destinations[p["name"]], p["archive"])
                      for p in packages]
    for info in bound["files"].values():
        runtime.check_identity(info)
    return {
        "schema": "codex.hia.ndu-original-archive-preparation.v1",
        "status": "prepared",
        "archive_cache": str(archive_cache),
        "archives": identities,
        "downloads": transfers,
        "fixture_inputs": bound["files"],
        "data_admission_status": data_admission["status"],
        "http_GETs": len(transfers),
        "cargo_commands": 0,
        "original_rust_executions": 0,
        "whole_product_qualified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-cache", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = prepare(args.archive_cache)
        code = 0
    except Exception as error:
        result = {
            "schema": "codex.hia.ndu-original-archive-preparation.v1",
            "status": "failed",
            "error": type(error).__name__ + ": " + str(error),
            "cargo_commands": 0,
            "whole_product_qualified": False,
        }
        code = 1
    ensure_directory(args.report.parent)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "report": str(args.report)}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
