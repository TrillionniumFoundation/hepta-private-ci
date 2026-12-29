"""Lossless actual borrowed-buffer evidence shared by streaming digest gates."""
from collections import Counter
import hashlib
import json
import threading
import zlib

class Evidence:
    def __init__(self, directory):
        self.data = (directory / "native-buffers.zlib.bin").open("xb")
        self.rows = (directory / "native-calls.jsonl").open("x")
        self.index = {}
        self.lock = threading.Lock()
        self.counts = Counter()
        self.verified = 0

    def put(self, raw):
        digest = hashlib.sha256(raw).hexdigest()
        key = (len(raw), digest)
        if key not in self.index:
            packed = zlib.compress(raw, 1)
            assert zlib.decompress(packed) == raw
            self.index[key] = dict(offset=self.data.tell(), bytes=len(raw), sha256=digest,
                encoding="zlib", stored_bytes=len(packed),
                stored_sha256=hashlib.sha256(packed).hexdigest())
            self.data.write(packed)
        return self.index[key]

    def record(self, row, buffers):
        with self.lock:
            row["buffers"] = {name: self.put(raw) for name, raw in buffers.items()}
            self.rows.write(json.dumps(row, sort_keys=True) + "\n")
            self.rows.flush()
            self.data.flush()
            self.counts[row["group"]] += 1

    def checked(self):
        with self.lock:
            self.verified += 1

    def close(self):
        self.data.close()
        self.rows.close()
