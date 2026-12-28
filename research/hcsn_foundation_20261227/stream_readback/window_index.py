"""Optional sidecar for small local reads. Never trust an unpinned catalog."""
from hashlib import sha256

import numpy as np

from snapshot import DTYPE, PackedSnapshot, require

WIDTH = 16 << 10
LIMIT = 32 << 20
MAGIC = b"hepta.hcsn.f32-window-16k.v1\0"


def _header(view):
    return MAGIC + bytes.fromhex(view._manifest_pin) + bytes.fromhex(view._layout_pin)


def _spans(view):
    for _, _, spans in view._tensors.values():
        yield from spans


def _layout(view):
    cursor = len(_header(view))
    starts = {}
    for span in _spans(view):
        starts[span] = cursor
        cursor += 32 * ((4 * span.count + WIDTH - 1) // WIDTH)
        require(cursor <= LIMIT, "window catalog budget")
    return starts, cursor


def export_windows(view: PackedSnapshot):
    """Trusted build only. Verify every frame before indexing payload windows."""
    _, length = _layout(view)
    out = bytearray(_header(view))
    for span in _spans(view):
        payload = memoryview(view._frame(span)).cast("B")
        for start in range(0, len(payload), WIDTH):
            out.extend(sha256(payload[start:start+WIDTH]).digest())
        del payload
    require(len(out) == length, "catalog coverage")
    return bytes(out)


class WindowSnapshot(PackedSnapshot):
    """Verify only returned windows. The host separately approves the entire index."""

    def __init__(self, root, manifest_pin, width, layout_pin, catalog, catalog_pin):
        super().__init__(root, manifest_pin, width, layout_pin)
        self._starts, length = _layout(self)
        require(type(catalog) is bytes and len(catalog) == length, "catalog length")
        require(sha256(catalog).hexdigest() == catalog_pin, "catalog identity")
        require(catalog.startswith(_header(self)), "catalog version and layout")
        self._catalog = catalog

    def _interval(self, span, lo, hi):
        # Every digest covers one payload window within a single NPY frame.
        # Shape, format and placement are supplied by the two frozen inventories.
        first = (4 * lo) // WIDTH
        end = (4 * hi + WIDTH - 1) // WIDTH
        begin_byte = first * WIDTH
        stop_byte = min(end * WIDTH, 4 * span.count)
        size = stop_byte - begin_byte
        with self._pack_path(span).open("rb") as source:
            source.seek(span.byte_offset + 128 + begin_byte)
            data = source.read(size)
        require(len(data) == size, "incomplete range")
        base = self._starts[span]
        view = memoryview(data)
        for i in range(first, end):
            start = (i-first)*WIDTH
            pos = base + 32*i
            require(sha256(view[start:start+WIDTH]).digest() == self._catalog[pos:pos+32],
                    "window contents")
        offset = 4*lo - begin_byte
        values = np.frombuffer(data, dtype=DTYPE, count=hi-lo, offset=offset)
        require(bool(np.all(np.isfinite(values))), "finite values")
        return values, size
