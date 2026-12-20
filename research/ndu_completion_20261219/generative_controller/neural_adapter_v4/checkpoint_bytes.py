"""Independent parser for the two exact float32 adapter safetensors matrices."""
import hashlib
import json
import math
import numpy as np


def inspect(raw):
    if len(raw) < 8:
        raise ValueError("truncated safetensors header")
    size = int.from_bytes(raw[:8], "little")
    if not 1 <= size <= 1048576 or size+8 > len(raw):
        raise ValueError("invalid bounded header")
    header = json.loads(raw[8:8+size]); data = raw[8+size:]
    if set(header) != {"A", "B"}:
        raise ValueError("exactly A/B required")
    arrays, regions = {}, []
    digest = hashlib.sha256()
    for name in sorted(header):
        row = header[name]
        if row["dtype"] != "F32" or len(row["shape"]) != 2:
            raise ValueError("two float32 matrices required")
        shape = row["shape"]
        if not all(type(x) is int and x > 0 for x in shape):
            raise ValueError("invalid shape")
        start, end = row["data_offsets"]
        if not (0 <= start <= end <= len(data)) or end-start != 4*math.prod(shape):
            raise ValueError("data range/shape differs")
        body = data[start:end]
        value = np.frombuffer(body, dtype="<f4").reshape(shape)
        if not np.isfinite(value).all():
            raise ValueError("nonfinite adapter")
        arrays[name] = value; regions.append((start,end))
        h = json.dumps([name, "torch.float32", shape], separators=(",", ":")).encode()
        digest.update(len(h).to_bytes(8,"little"));digest.update(h);digest.update(body)
    if arrays["A"].shape[0] != 4 or arrays["B"].shape[1] != 4:
        raise ValueError("rank-four adapter required")
    regions.sort()
    if regions[0][0] != 0 or regions[0][1] != regions[1][0] or regions[1][1] != len(data):
        raise ValueError("unaccounted or overlapping data")
    return {"tensor_state_sha256":digest.hexdigest(),
            "shapes":{name:list(value.shape) for name,value in arrays.items()},
            "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}, arrays
