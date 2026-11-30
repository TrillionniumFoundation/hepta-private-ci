"""Read bounded public ZIP64 ranges and publish only complete SHA-pinned members."""
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import time
import urllib.parse
import urllib.request
import zipfile

BLOCK = 8 << 20
METADATA_LIMIT = 1 << 20
FILE_LIMIT = 128 << 20


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("redirect is outside the frozen direct public URL")


class Ranges:
    def __init__(self, url, size, budget, opener=None):
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname != "zenodo.org"
                or parsed.username or parsed.password or parsed.fragment
                or type(size) is not int or size < 22):
            raise ValueError("fixed public ZIP identity")
        self.url, self.size, self.budget = url, size, budget
        self.opener = opener or urllib.request.build_opener(NoRedirect())
        self.etag = None

    def get(self, offset, length):
        if (type(offset) is not int or type(length) is not int or offset < 0
                or not 1 <= length <= BLOCK or offset + length > self.size):
            raise ValueError("bounded single range")
        self.budget.check(length + 1)
        headers = {"Range": f"bytes={offset}-{offset+length-1}",
                   "Accept": "*/*", "Accept-Encoding": "identity"}
        if self.etag:
            headers["If-Match"] = self.etag
        row = {"offset": offset, "requested": length, "received": 0, "completed": False}
        self.budget.events.append(row)
        self.budget.requests += 1
        try:
            request = urllib.request.Request(self.url, headers=headers)
            with self.opener.open(request, timeout=min(30, self.budget.remaining())) as response:
                row["http_status"] = response.status
                if response.status != 206:
                    raise ValueError("ignored Range refused before body read")
                if response.headers.get("Content-Encoding", "identity") != "identity":
                    raise ValueError("encoded byte range")
                expected = f"bytes {offset}-{offset+length-1}/{self.size}"
                if (response.headers.get("Content-Range") != expected
                        or response.headers.get("Content-Length") != str(length)):
                    raise ValueError("exact Content-Range and length")
                etag = response.headers.get("ETag")
                if self.etag and etag != self.etag:
                    raise ValueError("observed strong validator changed")
                if etag and not etag.startswith("W/"):
                    if not re.fullmatch(r'"[^"\r\n]*"', etag):
                        raise ValueError("strong validator syntax")
                    self.etag = etag
                parts, left = [], length + 1
                while left:
                    self.budget.check()
                    part = response.read(min(65536, left))
                    if not part:
                        break
                    self.budget.received += len(part)
                    row["received"] += len(part)
                    parts.append(part)
                    left -= len(part)
                raw = b"".join(parts)
                if len(raw) != length:
                    raise ValueError("truncated or oversized range")
            row["completed"] = True
            return raw
        except BaseException as exc:
            row["error_type"] = type(exc).__name__
            raise


class Budget:
    def __init__(self, byte_limit, request_limit=512, seconds=300):
        self.byte_limit, self.request_limit = byte_limit, request_limit
        self.deadline = time.monotonic() + seconds
        self.requests, self.received, self.events = 0, 0, []

    def remaining(self):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("complete input transfer deadline")
        return remaining

    def check(self, reserve=0):
        self.remaining()
        if self.received + reserve > self.byte_limit:
            raise ValueError("application-body byte budget")
        if reserve and self.requests >= self.request_limit:
            raise ValueError("HTTP request budget")


class RangeFile(io.RawIOBase):
    def __init__(self, source):
        super().__init__()
        self.source, self.pos = source, 0
        self.metadata, self.metadata_bytes = True, 0
        self.cache_start, self.cache = 0, b""

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        if type(offset) is not int or whence not in (0, 1, 2):
            raise ValueError("seek")
        value = offset + (0 if whence == 0 else self.pos if whence == 1 else self.source.size)
        if not 0 <= value <= self.source.size:
            raise ValueError("seek outside ZIP")
        self.pos = value
        return value

    def read(self, count=-1):
        if count < 0:
            count = self.source.size - self.pos
            if count > METADATA_LIMIT:
                raise ValueError("unbounded container read")
        count = min(count, self.source.size - self.pos)
        if not count:
            return b""
        if count > (METADATA_LIMIT if self.metadata else BLOCK):
            raise ValueError("bounded ZIP read")
        if not self.cache_start <= self.pos <= self.pos + count <= self.cache_start + len(self.cache):
            amount = count if self.metadata else min(BLOCK, self.source.size - self.pos)
            if self.metadata and self.metadata_bytes + amount > METADATA_LIMIT:
                raise ValueError("metadata cap")
            self.cache_start = self.pos
            self.cache = self.source.get(self.pos, amount)
            if self.metadata:
                self.metadata_bytes += len(self.cache)
        start = self.pos - self.cache_start
        value = self.cache[start:start + count]
        self.pos += len(value)
        return value


class Archive:
    def __init__(self, source):
        self.file = RangeFile(source)
        self.zip = zipfile.ZipFile(self.file, "r", allowZip64=True)
        rows = self.zip.infolist()
        if len(rows) > 8192 or len({r.filename for r in rows}) != len(rows):
            self.zip.close()
            raise ValueError("bounded unique central directory")
        self.rows = {r.filename: r for r in rows}
        self.file.metadata = False

    def info(self, name):
        row = self.rows[name]
        if (row.is_dir() or row.flag_bits & (1 | 64) or row.compress_type not in (0, 8)
                or not 0 <= row.file_size <= FILE_LIMIT
                or not 0 <= row.compress_size <= FILE_LIMIT
                or stat.S_IFMT(row.external_attr >> 16) not in (0, stat.S_IFREG)):
            raise ValueError("bounded regular unencrypted stored/deflated member")
        return {"name": name, "bytes": row.file_size, "compressed_bytes": row.compress_size,
                "crc32": f"{row.CRC:08x}", "method": row.compress_type}

    def save(self, name, sha256, directory, output_name, expected_bytes=None):
        info = self.info(name)
        if expected_bytes is not None and info["bytes"] != expected_bytes:
            raise ValueError("frozen complete member extent")
        if not re.fullmatch("[0-9a-f]{64}", sha256):
            raise ValueError("author complete SHA required")
        if not re.fullmatch("[A-Za-z0-9_.-]{1,120}", output_name) or output_name in (".", ".."):
            raise ValueError("explicit flat output name")
        root = Path(directory)
        if root.is_symlink() or not root.is_dir():
            raise ValueError("owned output root")
        target, partial = root / output_name, root / (output_name + ".partial")
        if os.path.lexists(target):
            raise FileExistsError("create-only destination")
        digest, size = hashlib.sha256(), 0
        with partial.open("xb") as output:
            try:
                with self.zip.open(name) as stream:
                    while True:
                        self.file.source.budget.check()
                        block = stream.read(min(1 << 20, info["bytes"] - size + 1))
                        if not block:
                            break
                        size += len(block)
                        if size > info["bytes"]:
                            raise ValueError("decompressed extent overrun")
                        output.write(block)
                        digest.update(block)
            finally:
                output.flush()
                os.fsync(output.fileno())
        if size != info["bytes"] or digest.hexdigest() != sha256:
            raise ValueError("complete member SHA/size mismatch; partial retained")
        os.link(partial, target)
        partial.unlink()
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return dict(info, sha256=sha256, complete_member_verified=True, whole_container_verified=False)
