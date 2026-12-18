"""Fixed complete renderer asset download; no model or dependency installation."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import urllib.parse
import urllib.request

REPOSITORY = "sd2-community/stable-diffusion-2-1-unclip-small"
REVISION = "c4fa2c555799f276765c4b293c8ff5672d388948"
TOTAL_BYTES = 6391916119
MAX_FILE_BYTES = 3478155168
ASSET_LIMIT_BYTES = 8 * 1024**3
SPACE_MARGIN_BYTES = 8 * 1024**3
WALL_SECONDS = 1700


def main():
    manifest_path, output = map(Path, sys.argv[1:3])
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    files = manifest["files"]
    if manifest["repository"] != REPOSITORY or manifest["revision"] != REVISION:
        raise ValueError("Fixed renderer identity differs")
    if len(files) != 19 or sum(item["bytes"] for item in files) != TOTAL_BYTES:
        raise ValueError("Fixed file count or byte total differs")
    if max(item["bytes"] for item in files) != MAX_FILE_BYTES:
        raise ValueError("Fixed maximum file size differs")
    seen = set()
    for item in files:
        path = Path(item["path"])
        if path.is_absolute() or ".." in path.parts or str(path) in seen:
            raise ValueError("Unsafe or repeated relative path")
        seen.add(str(path))
        url = (
            "https://huggingface.co/"
            + REPOSITORY
            + "/resolve/"
            + REVISION
            + "/"
            + str(path)
        )
        if item["url"] != url or type(item["bytes"]) is not int or item["bytes"] <= 0:
            raise ValueError("Frozen URL or size differs")
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    if any(v != resource.RLIM_INFINITY and v < MAX_FILE_BYTES for v in (soft, hard)):
        raise ValueError("Existing FSIZE does not admit complete regular weights")
    output.mkdir(mode=0o700, exist_ok=False)
    started = time.monotonic()
    deadline = started + WALL_SECONDS
    journal = (output / "DOWNLOAD.jsonl").open("x", encoding="utf-8")
    completed = []
    transferred = 0
    received_total = 0
    written_total = 0
    path = None

    def record(value):
        value = dict(
            utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), **value
        )
        journal.write(json.dumps(value, sort_keys=True) + "\n")
        journal.flush()
        os.fsync(journal.fileno())

    record(
        dict(
            event="begin",
            repository=REPOSITORY,
            revision=REVISION,
            manifest_sha256=hashlib.sha256(raw).hexdigest(),
            rlimit_fsize_soft_hard=[soft, hard],
            expected_bytes=TOTAL_BYTES,
            wall_seconds=WALL_SECONDS,
            automatic_retry=False,
        )
    )
    try:
        for item in files:
            remaining = TOTAL_BYTES - transferred
            statvfs = os.statvfs(output)
            if statvfs.f_bavail * statvfs.f_frsize < remaining + SPACE_MARGIN_BYTES:
                raise RuntimeError("Insufficient observed free space plus margin")
            if time.monotonic() >= deadline:
                raise TimeoutError("Fixed download wall budget")
            path = output / item["path"]
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            sha = hashlib.sha256()
            git = hashlib.sha1(b"blob " + str(item["bytes"]).encode() + b"\0")
            count = 0
            record(
                dict(
                    event="enter_file", path=item["path"], expected_bytes=item["bytes"]
                )
            )
            req = urllib.request.Request(
                item["url"], headers={"User-Agent": "HeptaRuntime-renderer-assets/1"}
            )
            timeout = min(30, max(1, deadline - time.monotonic()))
            with (
                urllib.request.urlopen(req, timeout=timeout) as response,
                path.open("xb") as stream,
            ):
                if response.status != 200:
                    raise RuntimeError("Full regular-file HTTP response required")
                declared = response.headers.get("Content-Length")
                if declared is not None and int(declared) != item["bytes"]:
                    raise RuntimeError("Declared complete file length differs")
                while True:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Fixed download wall budget")
                    chunk = response.read(min(1024 * 1024, item["bytes"] - count + 1))
                    if not chunk:
                        break
                    count += len(chunk)
                    received_total += len(chunk)
                    if count > item["bytes"] or transferred + count > ASSET_LIMIT_BYTES:
                        raise RuntimeError("Fixed asset byte budget exceeded")
                    written = stream.write(chunk)
                    written_total += written
                    if written != len(chunk):
                        raise RuntimeError("Incomplete asset file write")
                    sha.update(chunk)
                    git.update(chunk)
                stream.flush()
                os.fsync(stream.fileno())
                transport_host = urllib.parse.urlparse(response.geturl()).hostname
            digest = sha.hexdigest()
            if count != item["bytes"]:
                raise RuntimeError("Incomplete regular asset")
            if item["git_blob_is_lfs_pointer"]:
                if digest != item["sha256"]:
                    raise RuntimeError("Complete asset SHA256 differs")
            elif git.hexdigest() != item["git_blob"]:
                raise RuntimeError("Small-file Git object differs")
            transferred += count
            result = dict(
                path=item["path"],
                bytes=count,
                sha256=digest,
                actual_git_blob=git.hexdigest(),
                transport_host=transport_host,
            )
            completed.append(result)
            record(dict(event="verified_file", **result))
        if time.monotonic() > deadline:
            raise TimeoutError("Fixed download wall budget after final verified file")
        result = dict(
            schema="hepta.renderer.asset-download-result.v1",
            status="complete",
            repository=REPOSITORY,
            revision=REVISION,
            files=completed,
            transferred_bytes=transferred,
            network_received_bytes=received_total,
            completed_write_bytes=written_total,
            elapsed_seconds=time.monotonic() - started,
            model_calls=0,
            no_limit_change=True,
            automatic_retry=False,
        )
        with (output / "RESULT.json").open("x", encoding="utf-8") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        record(
            dict(
                event="complete",
                verified_files=len(completed),
                verified_bytes=transferred,
            )
        )
        print(json.dumps(result, sort_keys=True))
    except BaseException as exc:
        try:
            partial_bytes = (
                path.stat().st_size if path is not None and path.is_file() else None
            )
        except OSError:
            partial_bytes = None
        record(
            dict(
                event="failure",
                error_type=type(exc).__name__,
                error=str(exc),
                network_received_bytes=received_total,
                completed_write_bytes=written_total,
                current_file=str(path) if path is not None else None,
                current_file_bytes=partial_bytes,
                verified_files=len(completed),
                verified_bytes=transferred,
                elapsed_seconds=time.monotonic() - started,
            )
        )
        raise
    finally:
        journal.close()


if __name__ == "__main__":
    main()
