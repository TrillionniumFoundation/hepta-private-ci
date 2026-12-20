"""Resume a partial official CPU wheel; verify its complete pinned bytes."""

import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import time
import urllib.request

NAME = "torch-2.13.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
URL = "https://download-r2.pytorch.org/whl/cpu/torch-2.13.0%2Bcpu-cp312-cp312-manylinux_2_28_x86_64.whl"
DIGEST = "4ca4a9394b0c771238a4f73590fdbbc4debad85ed0fa63d026ae1b085da7d6e2"
TOTAL = 191817609


def run(directory):
    started = time.monotonic()
    deadline = started + 240
    report = {"schema": "pft.official-wheel-resume.v2", "complete": False,
              "official_url": URL, "expected_sha256": DIGEST, "bytes": TOTAL}
    previous = json.loads((directory / "REPORT.json").read_text())
    if (previous["sha256"], previous["bytes"], previous["url"]) != (DIGEST, TOTAL, URL):
        raise ValueError("original official index admission differs")
    if previous["complete"]:
        raise ValueError("this resume is only for the observed incomplete transfer")
    with (directory / "RESUME_STARTED.json").open("x") as stream:
        json.dump(report, stream)

    def complete_part(index):
        left, right = TOTAL * index // 16, TOTAL * (index + 1) // 16
        path = directory / (str(index).zfill(2) + ".part")
        initial = path.stat().st_size
        if initial > right - left or path.is_symlink():
            raise ValueError("invalid partial file")
        progress = initial
        retries = 0
        while left + progress < right:
            if time.monotonic() >= deadline:
                raise TimeoutError("bounded resume deadline")
            first = left + progress
            last = min(right, first + 1048576) - 1
            request = urllib.request.Request(URL, headers={
                "Range": f"bytes={first}-{last}", "Accept-Encoding": "identity"})
            error = None
            for attempt in range(3):
                if time.monotonic() >= deadline:
                    raise TimeoutError("bounded resume deadline")
                try:
                    with urllib.request.urlopen(request, timeout=15) as response:
                        if response.status != 206 or response.headers.get("Content-Range") != f"bytes {first}-{last}/{TOTAL}":
                            raise ValueError("incorrect byte range")
                        data = response.read(last - first + 2)
                    if len(data) != last - first + 1:
                        raise ValueError("incorrect chunk length")
                    error = None
                    break
                except (OSError, ValueError) as exc:
                    retries += 1
                    error = exc
            if error is not None:
                raise error
            with path.open("ab") as stream:
                if stream.tell() != progress:
                    raise ValueError("partial file changed during resume")
                stream.write(data)
            progress += len(data)
        result = {"index": index, "initial_bytes": initial,
                  "final_bytes": progress, "retries": retries}
        print(json.dumps(result), flush=True)
        return result

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            report["parts"] = list(pool.map(complete_part, range(16)))
        target = directory / NAME
        digest = hashlib.sha256()
        with target.open("xb") as stream:
            for index in range(16):
                with (directory / (str(index).zfill(2) + ".part")).open("rb") as source:
                    for block in iter(lambda: source.read(1048576), b""):
                        digest.update(block)
                        stream.write(block)
        if target.stat().st_size != TOTAL or digest.hexdigest() != DIGEST:
            raise ValueError("complete official wheel identity mismatch")
        report.update(complete=True, actual_sha256=digest.hexdigest(),
                      wheel_path=str(target))
    except Exception as exc:
        report["error"] = repr(exc)
        raise
    finally:
        report["wall_seconds"] = time.monotonic() - started
        with (directory / "RESUME_RESULT.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print(json.dumps(report), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    run(parser.parse_args().directory)
