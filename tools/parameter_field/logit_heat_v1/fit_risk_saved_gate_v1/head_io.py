"""Pinned, bounded-memory extraction of the unchanged Pythia output head."""
import hashlib
import json
from pathlib import Path
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
import numpy as np


def raw_sha(array):
    return hashlib.sha256(np.ascontiguousarray(array, dtype="<f4").tobytes()).hexdigest()


def unique_object(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("duplicate safetensors metadata key")
        output[key] = value
    return output


def decode_head(blob, key, shape, expected_raw_hash):
    if len(blob) < 8:
        raise ValueError("short safetensors data")
    length = struct.unpack("<Q", blob[:8])[0]
    if not 2 <= length <= 8*1024*1024 or 8+length > len(blob):
        raise ValueError("bounded safetensors header")
    header = json.loads(bytes(blob[8:8+length]), object_pairs_hook=unique_object)
    item = header.get(key)
    if not isinstance(item, dict) or item.get("shape") != list(shape):
        raise ValueError("selected head shape or key")
    dtype = item.get("dtype")
    if dtype not in ("F32", "F16", "BF16"):
        raise ValueError("selected head dtype")
    offsets = item.get("data_offsets")
    if (not isinstance(offsets, list) or len(offsets) != 2 or
            any(type(x) is not int for x in offsets)):
        raise ValueError("selected offsets")
    start, end = offsets
    width = 4 if dtype == "F32" else 2
    count = int(np.prod(shape))
    if not 0 <= start <= end <= len(blob)-8-length or end-start != count*width:
        raise ValueError("selected head byte range")
    raw = memoryview(blob)[8+length+start:8+length+end]
    if dtype == "BF16":
        values = (np.frombuffer(raw, dtype="<u2").astype("<u4") << 16).view("<f4")
    else:
        values = np.frombuffer(raw, dtype="<f4" if dtype == "F32" else "<f2")
    head = np.array(values.reshape(shape), dtype="<f4", order="C", copy=True)
    if not np.isfinite(head).all() or raw_sha(head) != expected_raw_hash:
        raise ValueError("parent F32 raw-byte identity")
    head.flags.writeable = False
    return head, {"selected_tensor": key, "source_dtype": dtype, "shape": list(shape),
                  "data_offsets": offsets, "raw_f32_sha256": expected_raw_hash}


def load_parent(spec, existing=None):
    wall, cpu = time.perf_counter(), time.process_time()
    if existing is not None:
        path = Path(existing)
        head = np.load(path, mmap_mode="r", allow_pickle=False)
        if head.dtype != np.dtype("<f4") or list(head.shape) != spec["head_shape"]:
            raise ValueError("existing parent dtype or shape")
        if not np.isfinite(head).all() or raw_sha(head) != spec["raw_f32_sha256"]:
            raise ValueError("existing parent raw-byte identity")
        receipt = {"method": "explicit_existing_readonly_npy", "path": str(path),
                   "file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                   "file_bytes": path.stat().st_size, "raw_f32_sha256": raw_sha(head)}
    else:
        data = bytearray()
        request = urllib.request.Request(spec["url"], headers={"User-Agent": "pft-research-pinned-head/2"})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                host = urllib.parse.urlparse(response.geturl()).hostname
                while True:
                    block = response.read(65536)
                    if not block:
                        break
                    data.extend(block)
                    if len(data) > spec["file_bytes"]:
                        raise ValueError("pinned model exceeds declared file size")
        except urllib.error.URLError as exc:
            raise RuntimeError("pinned public fetch failed: "+type(exc).__name__+
                               " status="+str(getattr(exc, "code", None))) from None
        if len(data) != spec["file_bytes"] or hashlib.sha256(data).hexdigest() != spec["file_sha256"]:
            raise ValueError("pinned public model file identity")
        head, receipt = decode_head(data, spec["tensor_key"], spec["head_shape"], spec["raw_f32_sha256"])
        receipt.update(method="one_pinned_public_download_to_memory", url=spec["url"],
                       final_redirect_hostname=host, file_bytes=len(data), file_sha256=spec["file_sha256"],
                       disk_download_bytes=0)
    head.flags.writeable = False
    receipt.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    return head, receipt
