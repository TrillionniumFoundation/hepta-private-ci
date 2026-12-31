"""On-demand typed byte reads and exact full-NPZ materialization; no model calls."""
from bisect import bisect_right
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
import io
import threading
from types import MappingProxyType
import zipfile

from .typed_format_v3 import (
    DTYPES, MAX_ARCHIVE_BYTES, TypedChunkError, check_payload, integer,
    load_manifest, need, sha,
)

@dataclass(frozen=True)
class TypedSlice:
    data: bytes
    dtype: str
    array_shape: tuple
    start: int
    count: int
    manifest_sha256: str
    npz_sha256: str
    selected_chunk_sha256: tuple
    provider_calls: int
    newly_verified_bytes: int
    cache_hit_bytes: int
    verification_scope: str = "selected-typed-payload-chunks"

@dataclass(frozen=True)
class MaterializedNPZ:
    data: bytes
    manifest_sha256: str
    npz_sha256: str
    array_count: int
    provider_calls: int
    newly_verified_bytes: int
    cache_hit_bytes: int
    verification_scope: str = "complete-original-npz-and-member-bytes"

class TypedChunkReader:
    """Trusts independently pinned identities, not provider claims or authority.

    fetch(digest, exact_bytes) owns network deadlines and its allocation costs.
    Cache accounting counts retained immutable bodies, not all process memory.
    Failed accepted requests may retain earlier verified chunks. Reentry and
    concurrent methods fail immediately; no partial result is returned.
    An immutable offset index adds O(m) constructor work/storage. Nonempty
    metadata selection is O(log m + k); empty slices avoid chunk scanning.
    Payload validation, copying, provider costs and full materialization are separate.
    """
    def __init__(self, manifest_bytes, *, expected_manifest_sha256, expected_npz_sha256,
                 fetch, cache_bytes=64 << 20, max_slice_bytes=64 << 20):
        self._layout = load_manifest(
            manifest_bytes, expected_manifest_sha256=expected_manifest_sha256,
            expected_npz_sha256=expected_npz_sha256)
        need(callable(fetch), "immutable content provider required")
        self._cache_limit = integer(cache_bytes, 0, 1 << 30, "cache body limit")
        self._slice_limit = integer(max_slice_bytes, 0, MAX_ARCHIVE_BYTES, "slice byte limit")
        self._arrays = {a.name: a for a in self._layout.arrays}
        self._offsets = MappingProxyType({
            a.name: tuple(c.offset for c in a.chunks) for a in self._layout.arrays})
        self._fetch = fetch
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._gate = threading.Lock()
        self._closed = False
        self._totals = dict(accepted_requests=0, successful_requests=0, failed_requests=0,
                            provider_calls=0, received_immutable_bytes=0,
                            newly_verified_bytes=0, cache_hit_bytes=0, returned_bytes=0)

    @property
    def manifest_sha256(self):
        return self._layout.manifest_sha256

    @property
    def npz_sha256(self):
        return self._layout.npz_sha256

    @property
    def array_names(self):
        return tuple(self._arrays)

    @contextmanager
    def _access(self, *, allow_closed=False):
        need(self._gate.acquire(blocking=False), "reader already in use")
        try:
            need(allow_closed or not self._closed, "reader is closed")
            yield
        finally:
            self._gate.release()

    def _chunk(self, array, entry):
        key = (entry.sha256, entry.bytes, array.dtype, entry.count)
        if key in self._cache:
            self._cache.move_to_end(key)
            self._totals["cache_hit_bytes"] += entry.bytes
            return self._cache[key]
        self._totals["provider_calls"] += 1
        body = self._fetch(entry.sha256, entry.bytes)
        need(type(body) is bytes, "provider must return immutable bytes")
        self._totals["received_immutable_bytes"] += len(body)
        need(len(body) == entry.bytes, "chunk length mismatch")
        need(sha(body) == entry.sha256, "chunk identity mismatch")
        check_payload(body, array.dtype)
        self._totals["newly_verified_bytes"] += len(body)
        if len(body) <= self._cache_limit:
            while self._cache and self._cache_bytes + len(body) > self._cache_limit:
                old_key, old_body = self._cache.popitem(last=False)
                self._cache_bytes -= old_key[1]
                del old_body
            self._cache[key] = body
            self._cache_bytes += len(body)
        return body

    def _slice(self, array, start, count):
        width = DTYPES[array.dtype][0]
        if count == 0:
            return b"", ()
        result = bytearray(count * width)
        end, filled, selected = start + count, 0, []
        first = bisect_right(self._offsets[array.name], start) - 1
        for index in range(first, len(array.chunks)):
            entry = array.chunks[index]
            if entry.offset >= end:
                break
            lo, hi = max(start, entry.offset), min(end, entry.offset + entry.count)
            if lo < hi:
                body = self._chunk(array, entry)
                result[(lo-start)*width:(hi-start)*width] = memoryview(body)[
                    (lo-entry.offset)*width:(hi-entry.offset)*width]
                filled += hi - lo
                selected.append(entry.sha256)
        need(filled == count, "complete requested typed coverage")
        return bytes(result), tuple(selected)

    def _delta(self, before):
        return tuple(self._totals[key] - before[key] for key in
                     ("provider_calls", "newly_verified_bytes", "cache_hit_bytes"))

    def read_slice(self, name, start, count):
        with self._access():
            need(type(name) is str and name in self._arrays, "unknown array")
            array = self._arrays[name]
            integer(start, 0, array.numel, "slice start")
            integer(count, 0, array.numel, "slice count")
            need(start + count <= array.numel and
                 count * DTYPES[array.dtype][0] <= self._slice_limit, "slice extent or byte limit")
            before = self._totals.copy()
            self._totals["accepted_requests"] += 1
            try:
                data, selected = self._slice(array, start, count)
                answer = TypedSlice(data, array.dtype, array.shape, start, count,
                                    self.manifest_sha256, self.npz_sha256, selected,
                                    *self._delta(before))
            except BaseException:
                self._totals["failed_requests"] += 1
                raise
            self._totals["returned_bytes"] += len(data)
            self._totals["successful_requests"] += 1
            return answer

    def materialize_npz(self):
        """Return exact source archive bytes after every array and ZIP member verifies.

        This does not call Stem.loads, register/adopt a model, or alter a lease.
        Materialization necessarily fetches every missing array chunk.
        """
        with self._access():
            before = self._totals.copy()
            self._totals["accepted_requests"] += 1
            try:
                pieces = []
                for array in self._layout.arrays:
                    payload = b"".join(self._chunk(array, c) for c in array.chunks)
                    need(len(payload) == array.payload_bytes and
                         sha(payload) == array.payload_sha256, "complete array payload identity")
                    need(sha(array.npy_header + payload) == array.npy_sha256,
                         "complete NPY member identity")
                    pieces.extend((array.prefix, payload))
                pieces.append(self._layout.tail)
                raw = b"".join(pieces)
                need(len(raw) == self._layout.npz_bytes and sha(raw) == self.npz_sha256,
                     "complete original NPZ identity")
                try:
                    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                        infos = archive.infolist()
                        need([i.filename for i in infos] ==
                             [a.name + ".npy" for a in self._layout.arrays], "ZIP member order/set")
                        need(not archive.comment, "ZIP archive comment")
                        for info, array in zip(infos, self._layout.arrays):
                            need(info.compress_type == zipfile.ZIP_STORED and info.flag_bits == 0,
                                 "stored ZIP member profile")
                            need(sha(archive.read(info)) == array.npy_sha256,
                                 "ZIP member CRC or bytes")
                except (zipfile.BadZipFile, EOFError, OSError) as exc:
                    raise TypedChunkError("complete ZIP validation failed") from exc
                answer = MaterializedNPZ(raw, self.manifest_sha256, self.npz_sha256,
                                         len(self._layout.arrays), *self._delta(before))
            except BaseException:
                self._totals["failed_requests"] += 1
                raise
            self._totals["returned_bytes"] += len(raw)
            self._totals["successful_requests"] += 1
            return answer

    def statistics(self):
        with self._access(allow_closed=True):
            return dict(self._totals, cached_bytes=self._cache_bytes, closed=self._closed)

    def close(self):
        with self._access(allow_closed=True):
            self._cache.clear()
            self._cache_bytes = 0
            self._closed = True

    def __enter__(self):
        with self._access():
            return self

    def __exit__(self, *_):
        self.close()
