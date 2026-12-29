"""Preserve the first mismatching result without another model or codec call."""
import hashlib
import json
import os
import struct
import numpy as np


def preserve_current(output, context, result, codec):
    destination = output / "FAILURE_CURRENT"
    destination.mkdir(exist_ok=False)
    arrays = {}

    def retain(value):
        if isinstance(value, np.ndarray):
            name = f"array{len(arrays):04}"
            arrays[name] = value
            return {"array": name, "dtype": value.dtype.str, "shape": list(value.shape),
                    "words_sha256": hashlib.sha256(value.tobytes(order="C")).hexdigest()}
        if isinstance(value, np.generic):
            return retain(value.item())
        if isinstance(value, float):
            return {"f64le": struct.pack("<d", value).hex()}
        if isinstance(value, dict):
            return {key: retain(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [retain(item) for item in value]
        return value

    current = {"schema": "hepta.cost.current-failure.v2", "context": context,
               "result": retain(result), "decoded_u8": retain(codec["decoded_u8"])}
    with (destination / "arrays.npz").open("xb") as stream:
        np.savez(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    for name, data in (("actual.png", codec["png_bytes"]), ("actual_token.txt", codec["token_bytes"])):
        with (destination / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    current["files"] = {path.name: {"bytes": path.stat().st_size,
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                        for path in sorted(destination.iterdir())}
    with (destination / "CURRENT.json").open("x") as stream:
        json.dump(current, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
