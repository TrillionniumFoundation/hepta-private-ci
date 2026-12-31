"""On-demand verification of a caller-pinned original HCSN v2 manifest.

R2 source candidate. A provider owns network deadlines and response allocation.
Only selected chunks are qualified. Publisher authority and whole-checkpoint
qualification remain separate from this partial reader.
"""
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import io
import json
import re
import threading

import numpy as np

from tools.hcsn.foundation_20261227 import artifacts as original


class SliceError(ValueError):
    """Invalid slice contract, unavailable content, or conflicting access."""


def need(condition, message):
    if not condition:
        raise SliceError(message)


def integer(value, minimum, maximum, name):
    need(type(value) is int and minimum <= value <= maximum, name)
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate manifest key")
        result[key] = value
    return result


def reject_constant(value):
    raise SliceError("nonfinite manifest constant")


@dataclass(frozen=True)
class SliceResult:
    values: np.ndarray
    manifest_sha256: str
    tensor: str
    start: int
    count: int
    selected_chunk_sha256: tuple[str, ...]
    provider_calls: int
    newly_verified_bytes: int
    cache_hit_bytes: int
    verification_scope: str = "selected-chunks"


class PinnedSliceReader:
    """Fail immediately on concurrent or reentrant calls on this reader.

    fetch(sha256, exact_bytes) returns immutable bytes. Successful chunks may
    remain cached after a later chunk fails. Statistics include those failed
    accepted requests; no partial SliceResult is returned. Provider exceptions
    retain their original types. Counters are in-process bookkeeping, not a
    durable record across process death or failure of the bookkeeping itself.
    """
    def __init__(self, manifest_bytes, *, expected_manifest_sha256, fetch,
                 cache_bytes=64 << 20, max_slice_scalars=16_777_216,
                 manifest_limit=4 << 20):
        integer(manifest_limit, 1, original.MAX_MANIFEST_BYTES, "manifest limit")
        need(type(manifest_bytes) is bytes and
             0 < len(manifest_bytes) <= manifest_limit, "manifest bytes")
        need(type(expected_manifest_sha256) is str and
             re.fullmatch(r"[0-9a-f]{64}", expected_manifest_sha256) is not None,
             "independent manifest identity required")
        need(hashlib.sha256(manifest_bytes).hexdigest() ==
             expected_manifest_sha256, "manifest identity mismatch")
        need(callable(fetch), "content provider required")
        integer(cache_bytes, 0, 1 << 30, "cache byte limit")
        integer(max_slice_scalars, 0, 16_777_216, "slice scalar limit")
        try:
            manifest = json.loads(manifest_bytes, object_pairs_hook=unique_pairs,
                                  parse_constant=reject_constant)
            original.validate_manifest(manifest)
        except (UnicodeError, ValueError, TypeError, KeyError, OverflowError) as exc:
            raise SliceError("invalid original v2 manifest") from exc
        self._manifest_sha256 = expected_manifest_sha256
        self._tensors = {item["name"]: item for item in manifest["tensors"]}
        self._fetch = fetch
        self._cache_limit = cache_bytes
        self._slice_limit = max_slice_scalars
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._closed = False
        self._gate = threading.Lock()
        self._totals = dict(accepted_requests=0, successful_requests=0,
                            failed_requests=0, provider_calls=0,
                            received_immutable_bytes=0, newly_verified_bytes=0,
                            cache_hit_bytes=0)

    @property
    def manifest_sha256(self):
        return self._manifest_sha256

    @contextmanager
    def _access(self, *, allow_closed=False):
        need(self._gate.acquire(blocking=False), "reader already in use")
        try:
            need(allow_closed or not self._closed, "reader is closed")
            yield
        finally:
            self._gate.release()

    def _chunk(self, entry):
        key = (entry["sha256"], entry["file_bytes"],
               entry["count"], entry["nonzero"])
        if key in self._cache:
            self._cache.move_to_end(key)
            self._totals["cache_hit_bytes"] += entry["file_bytes"]
            return self._cache[key]
        self._totals["provider_calls"] += 1
        body = self._fetch(entry["sha256"], entry["file_bytes"])
        need(type(body) is bytes, "provider must return immutable bytes")
        self._totals["received_immutable_bytes"] += len(body)
        need(len(body) == entry["file_bytes"], "chunk length mismatch")
        need(hashlib.sha256(body).hexdigest() == entry["sha256"],
             "chunk identity mismatch")
        with io.BytesIO(body) as handle:
            try:
                need(np.lib.format.read_magic(handle) == (1, 0), "NPY v1 required")
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(handle)
            except (ValueError, EOFError, OSError) as exc:
                raise SliceError("invalid chunk header") from exc
            offset = handle.tell()
        need(shape == (entry["count"],) and not fortran and
             dtype == original.DTYPE, "chunk shape/order/dtype")
        need(offset + 4 * entry["count"] == len(body), "chunk payload length")
        values = np.frombuffer(body, dtype=original.DTYPE,
                               count=entry["count"], offset=offset)
        need(not values.flags.writeable, "immutable chunk view required")
        need(bool(np.all(np.isfinite(values))), "nonfinite chunk values")
        need(int(np.count_nonzero(values)) == entry["nonzero"],
             "chunk nonzero count mismatch")
        self._totals["newly_verified_bytes"] += len(body)
        if len(body) <= self._cache_limit:
            while self._cache and self._cache_bytes + len(body) > self._cache_limit:
                old_key, old_value = self._cache.popitem(last=False)
                self._cache_bytes -= old_key[1]
                del old_value
            self._cache[key] = values
            self._cache_bytes += len(body)
        return values

    def read_slice(self, name, start, count):
        with self._access():
            need(type(name) is str and name in self._tensors, "unknown tensor")
            tensor = self._tensors[name]
            integer(start, 0, tensor["numel"], "slice start")
            integer(count, 0, self._slice_limit, "slice count")
            need(start + count <= tensor["numel"], "slice exceeds tensor")
            before = self._totals.copy()
            self._totals["accepted_requests"] += 1
            try:
                result = np.empty(count, dtype=original.DTYPE)
                end = start + count
                selected = []
                filled = 0
                for entry in tensor["chunks"]:
                    lo = max(start, entry["offset"])
                    hi = min(end, entry["offset"] + entry["count"])
                    if lo < hi:
                        values = self._chunk(entry)
                        result[lo - start:hi - start] = values[
                            lo - entry["offset"]:hi - entry["offset"]]
                        filled += hi - lo
                        selected.append(entry["sha256"])
                need(filled == count, "incomplete requested coverage")
                answer = SliceResult(
                    result, self._manifest_sha256, name, start, count, tuple(selected),
                    self._totals["provider_calls"] - before["provider_calls"],
                    self._totals["newly_verified_bytes"] - before["newly_verified_bytes"],
                    self._totals["cache_hit_bytes"] - before["cache_hit_bytes"])
            except BaseException:
                self._totals["failed_requests"] += 1
                raise
            self._totals["successful_requests"] += 1
            return answer

    def statistics(self):
        with self._access(allow_closed=True):
            return dict(self._totals, cached_bytes=self._cache_bytes,
                        closed=self._closed)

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
