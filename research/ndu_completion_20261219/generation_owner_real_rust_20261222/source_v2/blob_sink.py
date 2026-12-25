"""Exact original BlobSink, copied from the fixed reviewed materializer."""
from hashlib import sha1, sha256
from pathlib import Path, PurePosixPath
import os
import posixpath
from byte_inputs import ROOT, TREE_LIMIT, check_time, require
TREE = ROOT / "checkout_v1"

class BlobSink:
    def __init__(self, sequence, groups, sizes, deadline):
        self.sequence, self.groups, self.sizes = sequence, groups, sizes
        self.deadline = deadline
        self.index = 0
        self.buffer = bytearray()
        self.remaining = None
        self.stream = None
        self.first_path = None
        self.link_bytes = bytearray()
        self.digest = self.git_digest = None
        self.rows = {}
        self.total = 0

    def start(self, header):
        fields = header.decode("ascii").split(" ")
        require(self.index < len(self.sequence) and len(fields) == 3, "blob_header")
        oid = self.sequence[self.index]
        require(fields == [oid, "blob", str(self.sizes[oid])], "blob_header_identity")
        self.remaining = self.sizes[oid]
        self.digest = sha256()
        self.git_digest = sha1(b"blob " + str(self.remaining).encode() + b"\0")
        self.first_path = next((r for r in self.groups[oid] if r["mode"] != "120000"), None)
        self.link_bytes = bytearray()
        if self.first_path is not None:
            path = TREE / self.first_path["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            self.stream = path.open("xb")

    def finish_object(self):
        oid = self.sequence[self.index]
        require(self.git_digest.hexdigest() == oid, "complete_git_blob_identity")
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
            self.stream = None
        for row in self.groups[oid]:
            check_time(self.deadline)
            path = TREE / row["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            if row["mode"] == "120000":
                data = (TREE / self.first_path["path"]).read_bytes() if self.first_path else bytes(self.link_bytes)
                require(len(data) <= 4096, "symlink_target_size")
                target = data.decode("utf-8", "strict")
                require(target and "\x00" not in target and not target.startswith("/"), "relative_symlink")
                combined = posixpath.normpath(str(PurePosixPath(row["path"]).parent / target))
                require(combined != ".." and not combined.startswith("../"), "symlink_stays_in_tree")
                os.symlink(target, path)
            else:
                if row is not self.first_path:
                    with (TREE / self.first_path["path"]).open("rb") as source, path.open("xb") as dest:
                        while data := source.read(1024 * 1024):
                            check_time(self.deadline)
                            dest.write(data)
                        dest.flush()
                        os.fsync(dest.fileno())
                path.chmod(0o700 if row["mode"] == "100755" else 0o600)
            self.rows[row["path"]] = {"mode": row["mode"], "git_blob": oid,
                "bytes": self.sizes[oid], "sha256": self.digest.hexdigest()}
            self.total += self.sizes[oid]
            require(self.total <= TREE_LIMIT, "materialized_tree_limit")
        self.index += 1
        self.remaining = None

    def feed(self, chunk):
        self.buffer.extend(chunk)
        while self.buffer:
            check_time(self.deadline)
            if self.remaining is None:
                index = self.buffer.find(b"\n")
                if index < 0:
                    require(len(self.buffer) < 100, "bounded_blob_header")
                    break
                header = bytes(self.buffer[:index])
                del self.buffer[:index + 1]
                self.start(header)
            if self.remaining:
                size = min(self.remaining, len(self.buffer))
                data = bytes(self.buffer[:size])
                del self.buffer[:size]
                self.digest.update(data)
                self.git_digest.update(data)
                if self.stream is None:
                    self.link_bytes.extend(data)
                    require(len(self.link_bytes) <= 4096, "bounded_symlink_bytes")
                else:
                    self.stream.write(data)
                self.remaining -= size
                if self.remaining:
                    break
            if self.remaining == 0:
                if not self.buffer:
                    break
                require(self.buffer[0] == 10, "blob_delimiter")
                del self.buffer[0]
                self.finish_object()

    def finish(self):
        require(self.index == len(self.sequence) and not self.buffer and self.remaining is None,
                "complete_blob_batch")

    def close(self):
        if self.stream is not None:
            try:
                self.stream.flush()
                os.fsync(self.stream.fileno())
            finally:
                self.stream.close()
                self.stream = None


