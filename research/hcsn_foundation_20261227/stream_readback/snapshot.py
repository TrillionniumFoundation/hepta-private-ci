"""Read small slices of a pinned packed checkpoint without requiring all packs.

The caller keeps the manifest and source namespace immutable while reading.
This is a local research reader with no promotion or publication authority.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from pack_checkpoint import plan
from tools.hcsn.foundation_20261227.artifacts import DTYPE, read_manifest


def require(ok, message):
    if not ok:
        raise ValueError(message)


@dataclass(frozen=True)
class Span:
    pack: int
    byte_offset: int
    file_bytes: int
    offset: int
    count: int
    digest: str
    nonzero: int


@dataclass(frozen=True)
class SliceReceipt:
    manifest: str
    layout: str
    owner: int
    frames: int
    physical_bytes: int
    returned_bytes: int


class PackedSnapshot:
    """One immutable version. Touched frames are read and checked in full."""

    def __init__(self, root: Path, manifest_pin: str, width: int, layout_pin: str):
        self._root = Path(root)
        manifest = read_manifest(self._root)
        with (self._root / "manifest.json").open("rb") as handle:
            raw = handle.read((32 << 20) + 1)
        require(len(raw) <= 32 << 20 and sha256(raw).hexdigest() == manifest_pin,
                "manifest pin")
        require(json.loads(raw) == manifest, "manifest must remain stable")
        groups = plan(manifest, width)
        lengths = tuple(tuple(c["file_bytes"] for c in group) for group in groups)
        encoded = "".join(" ".join(map(str, row)) + "\n" for row in lengths).encode()
        require(sha256(encoded).hexdigest() == layout_pin, "layout pin")
        self._manifest_pin = manifest_pin
        self._layout_pin = layout_pin
        self._sizes = tuple(map(sum, lengths))
        lookup = {}
        for i, group in enumerate(groups):
            start = 0
            for c in group:
                size = c["file_bytes"]
                require(size == 128 + c["count"] * 4, "frame length")
                lookup[c["file"]] = Span(i, start, size, c["offset"], c["count"],
                                          c["sha256"], c["nonzero"])
                start += size
        self._tensors = {
            t["name"]: (t["owner"], t["numel"], tuple(lookup[c["file"]] for c in t["chunks"]))
            for t in manifest["tensors"]
        }

    def _pack_path(self, span):
        path = self._root / f"pack_{span.pack:08}.bin"
        require(not path.is_symlink() and path.is_file(), "pack unavailable")
        require(path.stat().st_size == self._sizes[span.pack], "pack size")
        return path

    def _frame(self, span):
        with self._pack_path(span).open("rb") as handle:
            handle.seek(span.byte_offset)
            data = handle.read(span.file_bytes)
        require(len(data) == span.file_bytes and sha256(data).hexdigest() == span.digest,
                "frame contents")
        header = ("{'descr': '<f4', 'fortran_order': False, 'shape': (%s,), }" % span.count).encode()
        require(data[:128] == b"\x93NUMPY\x01\x00v\x00" + header.ljust(117, b" ") + b"\n",
                "flat NPY v1")
        values = np.frombuffer(data, dtype=DTYPE, count=span.count, offset=128)
        require(bool(np.all(np.isfinite(values))) and int(np.count_nonzero(values)) == span.nonzero,
                "finite scalar counts")
        return values

    def _interval(self, span, lo, hi):
        return self._frame(span)[lo:hi], span.file_bytes

    def read_slice(self, name, start, count):
        require(type(start) is int and type(count) is int and start >= 0 and 0 <= count <= 1 << 24,
                "slice bound")
        require(name in self._tensors, "unknown tensor")
        owner, size, spans = self._tensors[name]
        end = start + count
        require(end <= size, "tensor bounds")
        result = np.empty(count, dtype=DTYPE)
        got = touched = physical = 0
        for span in spans:
            lo = max(start, span.offset)
            hi = min(end, span.offset + span.count)
            if lo < hi:
                require(start + got == lo, "contiguous slice")
                view, byte_count = self._interval(span, lo-span.offset, hi-span.offset)
                result[got:got+hi-lo] = view
                del view
                got += hi-lo
                touched += 1
                physical += byte_count
        require(got == count, "coverage")
        return result, SliceReceipt(self._manifest_pin, self._layout_pin, owner, touched,
                                    physical, result.nbytes)
