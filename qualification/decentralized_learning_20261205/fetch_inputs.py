"""Fetch the exact published HCSN inputs; never execute downloaded programs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import time
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent


def main(destination):
    manifest = json.loads((HERE / "UPSTREAM_INPUTS.json").read_text())
    original = (HERE / "ORIGINAL_FETCH_RECEIPT.json").read_bytes()
    if hashlib.sha256(original).hexdigest() != manifest["original_receipt_sha256"]:
        raise ValueError("historical receipt identity changed")
    destination.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    def fetch(item):
        relative = PurePosixPath(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("input path must remain below destination")
        target = destination / relative
        reused = target.exists()
        if reused:
            content = target.read_bytes()
        else:
            url = (
                "https://raw.githubusercontent.com/"
                + manifest["repository"]
                + "/"
                + manifest["commit"]
                + "/"
                + str(relative)
            )
            with urlopen(url, timeout=30) as response:
                content = response.read(item["bytes"] + 1)
        git_blob = hashlib.sha1(
            b"blob " + str(len(content)).encode() + b"\0" + content
        ).hexdigest()
        if (
            len(content) != item["bytes"]
            or git_blob != item["git_blob_sha1"]
            or hashlib.sha256(content).hexdigest() != item["sha256"]
        ):
            raise ValueError("source identity mismatch: " + str(relative))
        if not reused:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        return {"path": str(relative), "bytes": len(content), "reused": reused}

    with ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(fetch, manifest["files"]))
    # This is the archived receipt, including the original measured download time.
    # Preserve its bytes for the experiment seal; do not call it this fetch's cost.
    (destination / "FETCH_RECEIPT.json").write_bytes(original)
    result = {
        "commit": manifest["commit"],
        "verified_files": len(rows),
        "verified_bytes": sum(r["bytes"] for r in rows),
        "downloaded_bytes": sum(r["bytes"] for r in rows if not r["reused"]),
        "this_fetch_wall_seconds": time.perf_counter() - started,
        "historical_receipt_restored_exactly": True,
    }
    (destination / "THIS_FETCH_RESULT.json").write_text(
        json.dumps(result, indent=2) + "\n"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", type=Path, required=True)
    main(parser.parse_args().destination.resolve())
