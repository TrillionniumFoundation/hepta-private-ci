"""Read individually CRC-checked GRID members using byte ranges from the official immutable record."""
import io
import re
import urllib.request
import zipfile


class GridArchive(io.RawIOBase):
    def __init__(self, name):
        if not re.fullmatch(r"(alignments|audio_25k|s[0-9]+)\.zip", name):
            raise ValueError(name)
        self.name = name
        self.url = "https://zenodo.org/records/3625687/files/" + name + "?download=1"
        self.bytes_read = 0
        self.requests = 0
        self.pos = 0
        data, self.length = self.fetch(0, 0)
        if data != b"P":
            raise ValueError("ZIP signature prefix")

    def fetch(self, start, end):
        headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity",
                   "User-Agent": "HeptaRuntime GRID corpus research (DOI 10.5281/zenodo.3625687)"}
        req = urllib.request.Request(self.url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as f:
            content_range = f.headers.get("Content-Range", "")
            m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", content_range)
            if f.status != 206 or not m or tuple(map(int, m.groups()[:2])) != (start, end):
                raise ValueError(f"{self.name} unexpected Range {content_range} for {start}-{end}")
            expected = end - start + 1
            chunks = bytearray()
            while len(chunks) < expected:
                part = f.read(min(32768, expected - len(chunks)))
                if not part:
                    break
                chunks.extend(part)
            payload = bytes(chunks)
        if len(payload) != end - start + 1:
            raise EOFError(f"truncated {self.name} bytes {start}-{end}: {len(payload)} of {end-start+1}")
        self.requests += 1
        self.bytes_read += len(payload)
        return payload, int(m[3])

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, position, whence=0):
        target = position if whence == 0 else self.pos + position if whence == 1 else self.length + position
        if whence not in (0, 1, 2) or target < 0:
            raise OSError("invalid seek")
        self.pos = target
        return target

    def tell(self):
        return self.pos

    def read(self, size=-1):
        if self.pos >= self.length or size == 0:
            return b""
        n = min(self.length - self.pos, size) if size >= 0 else self.length - self.pos
        if n > 12 * 1024 * 1024:
            raise ValueError("request exceeds bounded member/index range")
        data, total = self.fetch(self.pos, self.pos + n - 1)
        if total != self.length:
            raise ValueError("archive length changed")
        self.pos += n
        return data


def index(name):
    with GridArchive(name) as source, zipfile.ZipFile(source) as z:
        members = [{"name": m.filename, "size": m.file_size, "compressed": m.compress_size,
                    "header_offset": m.header_offset, "crc32": f"{m.CRC:08x}"}
                   for m in z.infolist() if not m.is_dir()]
        return {"name": name, "length": source.length, "requests": source.requests,
                "index_transfer": source.bytes_read, "members": members}
