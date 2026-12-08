"""Export all existing NPZ arrays as typed original bytes; no model execution."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import time
import numpy as np


def run(args):
    began = time.perf_counter()
    original = args.input.read_bytes()
    entries, payload = [], bytearray()
    with np.load(io.BytesIO(original), allow_pickle=False) as arrays:
        for name in sorted(arrays.files):
            value = arrays[name]
            if value.dtype.str not in ("<f8", "<i8", "|b1"):
                raise ValueError("unsupported_array_dtype:" + name)
            if value.dtype.kind == "f" and not np.isfinite(value).all():
                raise ValueError("nonfinite_array:" + name)
            raw = value.tobytes(order="C")
            entries.append(dict(name=name, dtype=value.dtype.str, shape=list(value.shape),
                                offset=len(payload), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
            payload.extend(raw)
    index = dict(schema="hepta.raw-array-bundle.v1", source_sha256=hashlib.sha256(original).hexdigest(), entries=entries)
    args.output.mkdir(parents=True, exist_ok=False)
    with (args.output / "ARRAYS.bin").open("xb") as stream:
        if stream.write(payload) != len(payload):
            raise OSError("incomplete_array_payload_write")
    with (args.output / "INDEX.json").open("x") as stream:
        stream.write(json.dumps(index, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
    print(json.dumps(dict(arrays=len(entries), payload_bytes=len(payload),
                         index_sha256=hashlib.sha256((args.output / "INDEX.json").read_bytes()).hexdigest(),
                         payload_sha256=hashlib.sha256(payload).hexdigest(), source_sha256=index["source_sha256"],
                         seconds=time.perf_counter() - began, state_steps=0, kernel_calls=0, new_fits=0)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
