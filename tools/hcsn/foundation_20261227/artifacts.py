"""Bounded, independently verifiable F32 tensor chunks for HCSN research.

This is a research serialization, not the native PFT V1 owner wire format.
Counts describe actual serialized arrays, not learned or independent capacity.
Files must remain immutable while a reader lives.
"""

from collections import OrderedDict
from dataclasses import dataclass
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from typing import Callable, Iterable, Mapping

import numpy as np


SCHEMA = "hepta.hcsn.foundation.chunked-parameters.v2"
MAX_CHUNK_BYTES = 64 << 20
MAX_MANIFEST_BYTES = 32 << 20
DTYPE = np.dtype("<f4")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,159}\Z")
_FILE = re.compile(r"chunk_[0-9]{8}\.npy\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_COUNTS = {
    "parameter_scalars", "buffer_scalars", "materialized_scalars",
    "nonzero_parameter_scalars", "nonzero_buffer_scalars", "physical_bytes", "chunks",
}


class ArtifactError(ValueError):
    """Malformed, incomplete or changed tensor artifact."""


@dataclass(frozen=True)
class TensorSpec:
    name: str
    shape: tuple[int, ...]
    owner: int = 0
    category: str = "parameter"
    assignment: str = "analytic"

    @property
    def numel(self) -> int:
        return math.prod(self.shape)


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ArtifactError(message)


def _int(value: object, label: str, minimum: int = 0) -> int:
    _need(type(value) is int and minimum <= value <= (1 << 63) - 1, label)
    return value


def _keys(value: object, keys: set[str], label: str) -> dict:
    _need(type(value) is dict and set(value) == keys, label)
    return value


def _shape(value: object) -> tuple[int, ...]:
    _need(type(value) is list and 1 <= len(value) <= 16, "shape must be a positive-rank list")
    result = tuple(_int(x, "shape dimension", 1) for x in value)
    _int(math.prod(result), "shape product", 1)
    return result


def _spec(spec: TensorSpec) -> None:
    _need(isinstance(spec, TensorSpec), "TensorSpec required")
    _need(type(spec.name) is str and bool(_NAME.fullmatch(spec.name)), "tensor name")
    _need(type(spec.shape) in {tuple, list}, "TensorSpec shape")
    _shape(list(spec.shape))
    _int(spec.owner, "logical owner")
    _need(type(spec.category) is str and spec.category in {"parameter", "buffer"}, "tensor category")
    _need(type(spec.assignment) is str and 1 <= len(spec.assignment) <= 96, "assignment label")


def _header(count: int) -> bytes:
    stream = io.BytesIO()
    np.lib.format.write_array_header_1_0(
        stream, {"descr": "<f4", "fortran_order": False, "shape": (count,)}
    )
    return stream.getvalue()


def _capacity(max_chunk_bytes: int) -> int:
    _int(max_chunk_bytes, "chunk byte cap", 256)
    _need(max_chunk_bytes <= MAX_CHUNK_BYTES, "chunk cap exceeds 64 MiB")
    count = (max_chunk_bytes - 128) // 4
    while len(_header(count)) + 4 * count > max_chunk_bytes:
        count -= 1
    _need(count > 0, "chunk cap has no payload space")
    return count


def _json_bytes(value: object) -> bytes:
    try:
        return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2,
                           allow_nan=False) + "\n").encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ArtifactError("metadata must be finite JSON") from exc


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ArtifactError(f"nonfinite JSON constant: {value}")


def _signature(st: os.stat_result) -> tuple:
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _open_regular(path: Path):
    _need(not path.is_symlink(), "symbolic links are not artifact files")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
        result = os.fdopen(fd, "rb")
    except OSError as exc:
        raise ArtifactError(f"cannot open artifact file: {path.name}") from exc
    if not stat.S_ISREG(os.fstat(result.fileno()).st_mode):
        result.close()
        raise ArtifactError("artifact member is not a regular file")
    return result


def _counts(tensors: list[dict]) -> dict:
    result = {name: 0 for name in _COUNTS}
    for tensor in tensors:
        category = tensor["category"]
        result[f"{category}_scalars"] += tensor["numel"]
        result[f"nonzero_{category}_scalars"] += tensor["nonzero"]
        result["materialized_scalars"] += tensor["numel"]
        for chunk in tensor["chunks"]:
            result["physical_bytes"] += chunk["file_bytes"]
            result["chunks"] += 1
    return result


def validate_manifest(manifest: object) -> dict:
    """Validate layout/count claims; byte verification is verify_checkpoint."""
    m = _keys(manifest, {"schema", "format", "max_chunk_bytes", "metadata", "tensors", "counts"},
              "manifest fields")
    _need(m["schema"] == SCHEMA and m["format"] == "npy-v1-f32le", "manifest schema/format")
    _capacity(m["max_chunk_bytes"])
    _need(type(m["metadata"]) is dict, "metadata object")
    _json_bytes(m["metadata"])
    _need(type(m["tensors"]) is list and 1 <= len(m["tensors"]) <= 100_000, "tensor list")
    names: set[str] = set()
    files: set[str] = set()
    index = 0
    for tensor in m["tensors"]:
        t = _keys(tensor, {"name", "shape", "owner", "category", "assignment", "dtype",
                           "numel", "nonzero", "payload_sha256", "chunks"}, "tensor fields")
        shape = _shape(t["shape"])
        spec = TensorSpec(t["name"], shape, t["owner"], t["category"], t["assignment"])
        _spec(spec)
        _need(t["name"] not in names, "duplicate tensor name")
        names.add(t["name"])
        _need(t["dtype"] == "<f4", "tensor dtype")
        _need(_int(t["numel"], "tensor numel", 1) == spec.numel, "shape/numel mismatch")
        _need(_int(t["nonzero"], "tensor nonzero") <= t["numel"], "nonzero exceeds numel")
        _need(type(t["payload_sha256"]) is str and bool(_SHA.fullmatch(t["payload_sha256"])),
              "tensor payload digest")
        _need(type(t["chunks"]) is list and bool(t["chunks"]), "tensor chunks")
        offset = 0
        nonzero = 0
        for chunk in t["chunks"]:
            c = _keys(chunk, {"file", "offset", "count", "file_bytes", "sha256", "nonzero"},
                      "chunk fields")
            _need(type(c["file"]) is str and bool(_FILE.fullmatch(c["file"])), "chunk path")
            _need(c["file"] == f"chunk_{index:08d}.npy", "noncanonical chunk sequence")
            _need(c["file"] not in files, "duplicate chunk path")
            files.add(c["file"])
            index += 1
            _need(_int(c["offset"], "chunk offset") == offset, "gap or overlap in chunk coverage")
            count = _int(c["count"], "chunk count", 1)
            offset += count
            _need(offset <= t["numel"], "chunk extends beyond tensor")
            _need(4 * count < _int(c["file_bytes"], "chunk file bytes", 1)
                  <= m["max_chunk_bytes"], "chunk byte count or cap")
            _need(type(c["sha256"]) is str and bool(_SHA.fullmatch(c["sha256"])), "chunk digest")
            nz = _int(c["nonzero"], "chunk nonzero")
            _need(nz <= count, "chunk nonzero exceeds count")
            nonzero += nz
        _need(offset == t["numel"], "incomplete tensor coverage")
        _need(nonzero == t["nonzero"], "tensor nonzero mismatch")
    _keys(m["counts"], _COUNTS, "counts fields")
    for value in m["counts"].values():
        _int(value, "integer counts")
    _need(m["counts"] == _counts(m["tensors"]), "aggregate counts mismatch")
    return m


def read_manifest(directory: str | Path) -> dict:
    directory = Path(directory)
    _need(directory.is_dir() and not directory.is_symlink(), "checkpoint directory")
    with _open_regular(directory / "manifest.json") as handle:
        data = handle.read(MAX_MANIFEST_BYTES + 1)
    _need(len(data) <= MAX_MANIFEST_BYTES, "manifest size limit")
    try:
        value = json.loads(data, object_pairs_hook=_unique_pairs,
                           parse_constant=_reject_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ArtifactError("invalid manifest JSON") from exc
    return validate_manifest(value)


def verify_checkpoint(directory: str | Path) -> dict:
    """Verify every file and real F32 scalar using bounded streaming memory."""
    directory = Path(directory)
    manifest = read_manifest(directory)
    expected = {"manifest.json"}
    expected.update(c["file"] for t in manifest["tensors"] for c in t["chunks"])
    _need({p.name for p in directory.iterdir()} == expected, "missing or unexpected artifact members")
    for tensor in manifest["tensors"]:
        tensor_digest = hashlib.sha256()
        for chunk in tensor["chunks"]:
            with _open_regular(directory / chunk["file"]) as handle:
                before = os.fstat(handle.fileno())
                _need(before.st_size == chunk["file_bytes"], "physical file length mismatch")
                try:
                    version = np.lib.format.read_magic(handle)
                    _need(version == (1, 0), "unsupported NPY version")
                    shape, fortran, dtype = np.lib.format.read_array_header_1_0(handle)
                except (ValueError, EOFError, OSError) as exc:
                    raise ArtifactError("invalid NPY header") from exc
                _need(shape == (chunk["count"],) and not fortran and dtype == DTYPE,
                      "NPY shape/order/dtype mismatch")
                header_size = handle.tell()
                _need(header_size + 4 * chunk["count"] == before.st_size, "NPY payload/trailing bytes")
                handle.seek(0)
                header = handle.read(header_size)
                digest = hashlib.sha256(header)
                nonzero = 0
                remaining = chunk["count"] * 4
                while remaining:
                    data = handle.read(min(1 << 20, remaining))
                    _need(bool(data) and len(data) % 4 == 0, "truncated F32 payload")
                    values = np.frombuffer(data, dtype=DTYPE)
                    _need(bool(np.all(np.isfinite(values))), "nonfinite F32 payload")
                    nonzero += int(np.count_nonzero(values))
                    digest.update(data)
                    tensor_digest.update(data)
                    remaining -= len(data)
                _need(not handle.read(1), "trailing payload bytes")
                _need(_signature(before) == _signature(os.fstat(handle.fileno())), "file changed during verification")
                _need(digest.hexdigest() == chunk["sha256"], "chunk SHA256 mismatch")
                _need(nonzero == chunk["nonzero"], "real nonzero count mismatch")
        _need(tensor_digest.hexdigest() == tensor["payload_sha256"], "tensor payload SHA256 mismatch")
    return manifest


def write_checkpoint(
    directory: str | Path,
    specs: Iterable[TensorSpec],
    fill: Callable[[TensorSpec, int, int], np.ndarray],
    *,
    metadata: Mapping | None = None,
    max_chunk_bytes: int = MAX_CHUNK_BYTES,
) -> dict:
    """Construct immutable new files from fill(spec, flat_offset, count).

    fill returns exactly count one-dimensional, little-endian F32 values.
    One physical chunk is requested at a time. The destination must be absent.
    Failed construction removes only its private temporary directory.
    """
    directory = Path(directory)
    _need(not directory.exists() and not directory.is_symlink(), "destination already exists")
    _need(directory.parent.is_dir() and not directory.parent.is_symlink(), "destination parent")
    capacity = _capacity(max_chunk_bytes)
    specs = list(specs)
    _need(1 <= len(specs) <= 100_000, "spec count")
    names = set()
    for spec in specs:
        _spec(spec)
        _need(spec.name not in names, "duplicate TensorSpec name")
        names.add(spec.name)
    metadata = dict(metadata or {})
    _json_bytes(metadata)
    stage = Path(tempfile.mkdtemp(prefix=f".{directory.name}.building-", dir=directory.parent))
    try:
        tensors = []
        index = 0
        for spec in specs:
            tensor = dict(name=spec.name, shape=list(spec.shape), owner=spec.owner,
                          category=spec.category, assignment=spec.assignment, dtype="<f4",
                          numel=spec.numel, nonzero=0, payload_sha256="", chunks=[])
            tensor_digest = hashlib.sha256()
            for offset in range(0, spec.numel, capacity):
                count = min(capacity, spec.numel - offset)
                values = np.asarray(fill(spec, offset, count))
                _need(values.dtype == DTYPE and values.shape == (count,), "filler must return exact flat F32 slice")
                values = np.ascontiguousarray(values)
                _need(bool(np.all(np.isfinite(values))), "filler returned nonfinite values")
                payload = memoryview(values).cast("B")
                header = _header(count)
                _need(len(header) + len(payload) <= max_chunk_bytes, "physical chunk exceeds cap")
                filename = f"chunk_{index:08d}.npy"
                with open(stage / filename, "xb") as handle:
                    handle.write(header)
                    _need(handle.write(payload) == len(payload), "short chunk write")
                    handle.flush()
                    os.fsync(handle.fileno())
                digest = hashlib.sha256(header)
                digest.update(payload)
                tensor_digest.update(payload)
                nonzero = int(np.count_nonzero(values))
                tensor["nonzero"] += nonzero
                tensor["chunks"].append(dict(file=filename, offset=offset, count=count,
                                              file_bytes=len(header) + len(payload),
                                              sha256=digest.hexdigest(), nonzero=nonzero))
                index += 1
            tensor["payload_sha256"] = tensor_digest.hexdigest()
            tensors.append(tensor)
        manifest = dict(schema=SCHEMA, format="npy-v1-f32le", max_chunk_bytes=max_chunk_bytes,
                        metadata=metadata, tensors=tensors, counts=_counts(tensors))
        data = _json_bytes(validate_manifest(manifest))
        _need(len(data) <= MAX_MANIFEST_BYTES, "manifest size limit")
        with open(stage / "manifest.json", "xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        verify_checkpoint(stage)
        _need(not directory.exists() and not directory.is_symlink(), "destination appeared during construction")
        os.rename(stage, directory)
        return manifest
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


class CheckpointReader:
    """Verified slice access with a bounded mmap cache.

    Verification scans all bytes once on construction. Later reads reject
    changed file identities. Callers retain immutable files during this reader's
    lifetime; this is not a concurrent-mutation transaction.
    """

    def __init__(self, directory: str | Path, *, cache_chunks: int = 8,
                 max_slice_scalars: int = 16_777_216):
        _int(cache_chunks, "cache size", 1)
        _int(max_slice_scalars, "slice bound", 1)
        self.directory = Path(directory)
        self.manifest = verify_checkpoint(self.directory)
        self.tensors = {t["name"]: t for t in self.manifest["tensors"]}
        self.cache_chunks = cache_chunks
        self.max_slice_scalars = max_slice_scalars
        self._cache: OrderedDict[str, np.memmap] = OrderedDict()
        self._stats = {c["file"]: _signature((self.directory / c["file"]).stat())
                       for t in self.tensors.values() for c in t["chunks"]}
        self._closed = False

    def _array(self, filename: str) -> np.ndarray:
        path = self.directory / filename
        try:
            same = not path.is_symlink() and _signature(path.stat()) == self._stats[filename]
        except OSError as exc:
            raise ArtifactError("artifact file unavailable after verification") from exc
        _need(same, "artifact file changed after verification")
        if filename in self._cache:
            self._cache.move_to_end(filename)
            return self._cache[filename]
        value = np.load(path, mmap_mode="r", allow_pickle=False)
        self._cache[filename] = value
        if len(self._cache) > self.cache_chunks:
            _, old = self._cache.popitem(last=False)
            old._mmap.close()
        return value

    def read_slice(self, name: str, start: int, count: int) -> np.ndarray:
        _need(not self._closed, "reader is closed")
        _need(name in self.tensors, "unknown tensor")
        _int(start, "slice start")
        _int(count, "slice count")
        tensor = self.tensors[name]
        _need(count <= self.max_slice_scalars and start + count <= tensor["numel"], "slice bounds")
        result = np.empty(count, dtype=DTYPE)
        end = start + count
        for chunk in tensor["chunks"]:
            lo = max(start, chunk["offset"])
            hi = min(end, chunk["offset"] + chunk["count"])
            if lo < hi:
                result[lo - start:hi - start] = self._array(chunk["file"])[
                    lo - chunk["offset"]:hi - chunk["offset"]]
        return result

    def close(self) -> None:
        for value in self._cache.values():
            value._mmap.close()
        self._cache.clear()
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def read_tensor_slice(directory: str | Path, name: str, start: int, count: int) -> np.ndarray:
    """One read convenience. Reuse CheckpointReader for repeated forwards."""
    with CheckpointReader(directory) as reader:
        return reader.read_slice(name, start, count)
