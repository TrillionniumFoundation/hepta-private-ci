"""Bounded byte primitives for one fixed Z3 wheel materialization."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import urllib.request

ROOT = Path("/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v1")
CHUNK = 1024 * 1024


def require(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def guard(deadline):
    require(time.monotonic() < deadline, "deadline")


def identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_uid,
            st.st_gid, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def file_pin(path, cap, deadline):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular_single_link")
    require(before.st_size <= cap, "file_cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest, size = hashlib.sha256(), 0
    try:
        require(identity(os.fstat(fd)) == identity(before), "file_open_identity")
        while True:
            guard(deadline)
            block = os.read(fd, CHUNK)
            guard(deadline)
            if not block:
                break
            size += len(block)
            require(size <= cap, "file_read_cap")
            digest.update(block)
        require(identity(os.fstat(fd)) == identity(before), "file_fd_unchanged")
    finally:
        os.close(fd)
    require(identity(path.lstat()) == identity(before), "file_path_unchanged")
    require(size == before.st_size, "file_size")
    guard(deadline)
    return {"bytes": size, "sha256": digest.hexdigest()}


def read_pinned(path, pin, cap, deadline):
    require(file_pin(path, cap, deadline) == pin, "input_pin")
    with open(path, "rb") as stream:
        data = stream.read(cap + 1)
    require(len(data) <= cap and len(data) == pin["bytes"], "input_read_size")
    require(hashlib.sha256(data).hexdigest() == pin["sha256"], "input_read_sha")
    guard(deadline)
    return data


def write_new(path, data, deadline):
    guard(deadline)
    path = Path(path)
    require(path.parent.resolve(strict=True) == path.parent, "write_parent_canonical")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    guard(deadline)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def write_json(path, value, deadline):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(data) <= 1024 * 1024, "json_output_cap")
    return write_new(path, data, deadline)


def mkdir_new(path):
    path = Path(path)
    require(path.parent.resolve(strict=True) == path.parent, "mkdir_parent_canonical")
    path.mkdir(mode=0o700, exist_ok=False)
    require(path.resolve(strict=True) == path and path.stat().st_uid == os.getuid(), "owned_directory")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise RuntimeError("redirect_forbidden")


def fetch_once(url, destination, cap, expected_size, expected_sha, deadline, journal):
    guard(deadline)
    entry = {"url": url, "attempt": 1, "observed_body_bytes": 0,
             "complete": False, "started_monotonic": time.monotonic()}
    journal.append(entry)
    require(url.startswith("https://pypi.org/") or
            url.startswith("https://files.pythonhosted.org/"), "official_https")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(url, headers={"Accept-Encoding": "identity",
                                                  "User-Agent": "ndu-fixed-z3-byte-materializer-v1"})
    digest, size, reads = hashlib.sha256(), 0, 0
    try:
        with opener.open(request, timeout=min(20.0, deadline - time.monotonic())) as response:
            require(response.status == 200 and response.geturl() == url, "http_status_url")
            encoding = response.headers.get("Content-Encoding", "identity")
            require(encoding == "identity", "http_content_encoding")
            declared = response.headers.get("Content-Length")
            if declared is not None:
                require(declared.isascii() and declared.isdecimal(), "http_length_format")
                require(int(declared) <= cap, "http_length_cap")
            if expected_size is not None:
                require(declared is not None and int(declared) == expected_size, "http_exact_length")
            entry["headers"] = {key: response.headers.get(key) for key in
                                ("Content-Length", "Content-Type", "ETag", "Last-Modified")}
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as stream:
                while True:
                    guard(deadline)
                    reads += 1
                    require(reads <= 4096, "http_read_count")
                    block = response.read(min(CHUNK, cap + 1 - size))
                    guard(deadline)
                    if not block:
                        break
                    size += len(block)
                    entry["observed_body_bytes"] = size
                    require(size <= cap, "http_body_cap")
                    digest.update(block)
                    stream.write(block)
                stream.flush()
                os.fsync(stream.fileno())
            require(declared is None or size == int(declared), "http_complete_length")
        require(expected_size is None or size == expected_size, "download_size")
        require(expected_sha is None or digest.hexdigest() == expected_sha, "download_sha")
        guard(deadline)
        entry.update({"complete": True, "read_calls": reads, "sha256": digest.hexdigest()})
        return {"bytes": size, "sha256": digest.hexdigest()}
    except BaseException as exc:
        entry["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        raise
    finally:
        entry["finished_monotonic"] = time.monotonic()
