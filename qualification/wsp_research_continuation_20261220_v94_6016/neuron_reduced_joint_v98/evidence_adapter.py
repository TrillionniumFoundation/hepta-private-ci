"""Reversible raw-byte frames and bounded compressed row pages over PacketSink."""
import base64
import gzip
import hashlib
import json

class Evidence:
    def __init__(self, sink):
        self.sink, self.rows, self.pages = sink, {}, {}

    def json(self, name, value):
        return self.sink.emit(name, value)

    def raw(self, name, value):
        if type(value) is not bytes or len(value) > 1 << 20:
            raise ValueError("bounded original raw frame")
        identity = {"name": name, "bytes": len(value), "sha256": hashlib.sha256(value).hexdigest(), "complete": True}
        wrapper = {"schema": "exact-raw-bytes-base64-v1", "raw": identity,
                   "base64": base64.b64encode(value).decode("ascii")}
        self.sink.emit(name, wrapper)
        return identity

    def record(self, family, value):
        if family not in ("ASSEMBLY", "STORAGE", "EXACT_VALIDATION", "SAVED_GUARDED_MAPPING"):
            raise ValueError("fixed row stream family")
        self.rows.setdefault(family, []).append(value)
        if len(self.rows[family]) == 64: self.flush(family)

    def flush(self, family):
        values = self.rows.get(family, [])
        if not values: return
        page = self.pages.get(family, 0)
        encoded = (json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
        self.raw("%s_%04d.json.gz" % (family, page), gzip.compress(encoded, mtime=0))
        self.pages[family] = page+1; self.rows[family] = []

    def flush_all(self):
        for family in tuple(self.rows): self.flush(family)
