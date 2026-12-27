"""Restore complete research evidence from its pinned public GitHub release.

Files are streamed with exact length and SHA256 checks. Existing mismatched
files are preserved and cause failure. Archives are never automatically run
or extracted. This tool does not change Git history or repository size gates.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import urllib.parse
import urllib.request


REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
PREFIX = "experiments/multimodal_output_portfolio/"
MAX_ASSET_BYTES = 512 * 1024 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,180}\Z")
FINAL_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def check_relative(value):
    if (not isinstance(value, str) or not value.startswith(PREFIX) or "\\" in value
            or PurePosixPath(value).is_absolute() or str(PurePosixPath(value)) != value
            or any(part in (".", "..", ".git") for part in PurePosixPath(value).parts)):
        raise ValueError("Evidence restore path must be a canonical relative portfolio path")
    return value


def validate_manifest(manifest):
    if (manifest.get("schema") != "hepta.ndu.complete-evidence-release.v1"
            or manifest.get("repository") != REPOSITORY
            or manifest.get("release_published") is not True
            or type(manifest.get("release_id")) is not int or manifest["release_id"] <= 0
            or not isinstance(manifest.get("tag"), str) or not NAME.fullmatch(manifest["tag"])):
        raise ValueError("Expected a published complete evidence release for the fixed repository")
    assets = manifest.get("assets")
    if not isinstance(assets, list) or not 1 <= len(assets) <= 128:
        raise ValueError("Expected one to128 complete assets")
    names, paths, ids, total = set(), set(), set(), 0
    for asset in assets:
        name = asset.get("name")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("Invalid release asset name")
        if type(asset.get("asset_id")) is not int or asset["asset_id"] <= 0:
            raise ValueError("Missing actual release asset ID")
        if type(asset.get("bytes")) is not int or not 0 < asset["bytes"] <= MAX_ASSET_BYTES:
            raise ValueError("Release asset is outside the declared byte envelope")
        if not isinstance(asset.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", asset["sha256"]):
            raise ValueError("Missing exact complete-file SHA256")
        expected = "https://github.com/" + REPOSITORY + "/releases/download/" + manifest["tag"] + "/" + name
        if asset.get("browser_download_url") != expected or asset.get("full_download_readback_verified") is not True:
            raise ValueError("Asset URL or completed full-file readback is not bound")
        path = check_relative(asset.get("restore_path"))
        if name in names or path in paths or asset["asset_id"] in ids:
            raise ValueError("Duplicate asset name, ID or restore destination")
        names.add(name)
        paths.add(path)
        ids.add(asset["asset_id"])
        total += asset["bytes"]
    if total > MAX_TOTAL_BYTES:
        raise ValueError("Total release restore exceeds the declared work envelope")
    return assets


def destination(root, relative):
    root = Path(root)
    if root.is_symlink():
        raise ValueError("Destination root must not be a symlink")
    root.mkdir(parents=True, exist_ok=True)
    root = root.resolve()
    target = root
    parts = PurePosixPath(check_relative(relative)).parts
    for part in parts[:-1]:
        target /= part
        if target.is_symlink():
            raise ValueError("Restore path contains a symlink")
        target.mkdir(exist_ok=True)
        target.resolve().relative_to(root)
    result = target / parts[-1]
    if result.is_symlink():
        raise ValueError("Restore destination must not be a symlink")
    return result


def fetch_one(asset, root, *, opener=urllib.request.urlopen):
    """Fetch one previously validated manifest row; return an actual receipt."""
    target = destination(root, asset["restore_path"])
    if target.exists():
        if (not target.is_file() or target.stat().st_size != asset["bytes"]
                or file_digest(target) != asset["sha256"]):
            raise FileExistsError("Existing evidence differs; it was preserved: " + str(target))
        return {"asset": asset["name"], "status": "existing_complete_file_verified",
                "path": str(target), "bytes": asset["bytes"], "sha256": asset["sha256"]}
    descriptor, temporary = tempfile.mkstemp(prefix=".hepta-evidence-", suffix=".partial", dir=target.parent)
    temporary = Path(temporary)
    digest, received = hashlib.sha256(), 0
    try:
        with os.fdopen(descriptor, "wb") as handle:
            request = urllib.request.Request(asset["browser_download_url"],
                        headers={"User-Agent": "Hepta-Evidence-Materializer/1", "Accept-Encoding": "identity"})
            with opener(request, timeout=60) as response:
                final = urllib.parse.urlsplit(response.geturl())
                if final.scheme != "https" or final.hostname not in FINAL_HOSTS or final.username or final.password:
                    raise ValueError("Unexpected release download destination")
                if response.status != 200:
                    raise OSError("Release download did not return HTTP200")
                while True:
                    block = response.read(min(1024 * 1024, asset["bytes"] - received + 1))
                    if not block:
                        break
                    received += len(block)
                    if received > asset["bytes"]:
                        raise ValueError("Downloaded asset exceeded its complete-file byte count")
                    digest.update(block)
                    handle.write(block)
            handle.flush()
            os.fsync(handle.fileno())
        if received != asset["bytes"] or digest.hexdigest() != asset["sha256"]:
            raise ValueError("Downloaded complete-file length or SHA256 differs from the published manifest")
        os.link(temporary, target)
        return {"asset": asset["name"], "status": "downloaded_complete_file_verified",
                "path": str(target), "bytes": received, "sha256": digest.hexdigest()}
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--asset", action="append", help="Exact asset name; repeat to select a subset")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    assets = validate_manifest(manifest)
    if args.asset:
        selected = set(args.asset)
        if selected - {asset["name"] for asset in assets}:
            raise ValueError("Requested asset is absent from the frozen manifest")
        assets = [asset for asset in assets if asset["name"] in selected]
    for asset in assets:
        print(json.dumps(fetch_one(asset, args.destination), sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
