"""Independent reference: NumPy NPZ/NPY readers, never the candidate parser."""
from dataclasses import dataclass
import hashlib
import io
import json
import math
import zipfile

import numpy as np

@dataclass(frozen=True)
class ReferenceArray:
    name: str
    dtype: str
    shape: tuple
    payload: bytes
    npy_member: bytes
    header: bytes
    itemsize: int

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def sha(body):
    return hashlib.sha256(body).hexdigest()

def inspect_original(raw, expected_sha256):
    need(type(raw) is bytes and sha(raw) == expected_sha256, "original NPZ pin")
    rows = []
    with zipfile.ZipFile(io.BytesIO(raw)) as zipped, np.load(io.BytesIO(raw), allow_pickle=False) as loaded:
        need(zipped.comment == b"", "empty NPZ archive comment")
        names = tuple(loaded.files)
        need(tuple(i.filename for i in zipped.infolist()) == tuple(n + ".npy" for n in names),
             "original member order")
        need(len(names) == len(set(names)), "unique original arrays")
        for name in names:
            array = loaded[name]
            need(array.dtype.str in ("<f4", "<f8", "|u1") and array.flags.c_contiguous,
                 "original dtype/C layout")
            member = zipped.read(name + ".npy")
            with io.BytesIO(member) as stream:
                need(np.lib.format.read_magic(stream) == (1, 0), "original NPY version")
                shape, fortran, dtype = np.lib.format.read_array_header_1_0(stream)
                offset = stream.tell()
            payload = array.tobytes(order="C")
            need(not fortran and shape == array.shape and dtype == array.dtype,
                 "independent NPY/NPZ agreement")
            need(member[offset:] == payload and len(payload) == array.size * array.itemsize,
                 "original payload bit identity")
            if array.dtype.kind == "f":
                need(bool(np.isfinite(array).all()), "original finite floating values")
            rows.append(ReferenceArray(name, array.dtype.str, tuple(array.shape), payload,
                                       member, member[:offset], array.itemsize))
    return tuple(rows)

def expected_slice(rows, name, start, count):
    row = next(r for r in rows if r.name == name)
    need(type(start) is int and type(count) is int and start >= 0 and count >= 0 and
         start + count <= math.prod(row.shape), "reference slice extent")
    return row.payload[start * row.itemsize:(start + count) * row.itemsize]

def verify_published_bundle(raw, rows, manifest_bytes, blocks, expected_cap):
    """Cross-check a publisher result against original independent array bytes."""
    manifest = json.loads(manifest_bytes)
    need(manifest["source"] == {"bytes": len(raw), "sha256": sha(raw)}, "archive binding")
    need(manifest["schema"] == "hepta.hcsn.typed-chunks.v3" and
         manifest["format"] == "stored-npz-exact-envelope-v1", "versioned format")
    need(manifest["max_chunk_bytes"] == expected_cap, "frozen chunk cap")
    need(len(manifest["arrays"]) == len(rows), "array record count")
    whole, referenced = [], set()
    for record, row in zip(manifest["arrays"], rows):
        need(record["name"] == row.name and record["dtype"] == row.dtype and
             record["shape"] == list(row.shape), "typed original layout")
        need(record["payload_bytes"] == len(row.payload) and
             record["payload_sha256"] == sha(row.payload) and
             record["npy_sha256"] == sha(row.npy_member), "all original array identities")
        cursor, pieces = 0, []
        capacity = expected_cap // row.itemsize
        need(len(record["chunks"]) == (math.prod(row.shape) + capacity - 1) // capacity,
             "canonical payload partition count")
        for chunk in record["chunks"]:
            take = min(capacity, math.prod(row.shape) - cursor)
            expected = row.payload[cursor * row.itemsize:(cursor + take) * row.itemsize]
            need(chunk == {"offset": cursor, "count": take, "bytes": len(expected),
                           "sha256": sha(expected)}, "independent typed chunk descriptor")
            need(blocks[chunk["sha256"]] == expected, "independent chunk body")
            pieces.append(expected)
            referenced.add(chunk["sha256"])
            cursor += take
        prefix = bytes.fromhex(record["prefix_hex"])
        need(prefix.endswith(row.header), "exact original NPY header in envelope")
        need(b"".join(pieces) == row.payload, "all original scalar bytes")
        whole.extend((prefix, row.payload))
    whole.append(bytes.fromhex(manifest["tail_hex"]))
    need(b"".join(whole) == raw, "exact original ZIP envelope and full NPZ")
    need(set(blocks) == referenced, "no unreferenced publisher bodies")
    return dict(arrays=len(rows), dtype_counts={d: sum(r.dtype == d for r in rows)
                                               for d in ("<f4", "<f8", "|u1")},
                referenced_blobs=len(referenced), original_npz_sha256=sha(raw))
