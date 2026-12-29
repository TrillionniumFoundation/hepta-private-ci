"""Decode only the saved encoder's scalar/container/byte snapshots, never classes."""
from hashlib import sha256
import struct
import sys

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    need(type(raw) is bytes, "Exact immutable words")
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def decode_capture(got):
    """Resolve existing typed references without importing or constructing classes."""
    need(type(got) is dict and {"value", "byte_values", "array_bytes", "manifest"} <= set(got),
         "Complete original expanded capture")
    need(not got["array_bytes"], "Encoder tensor_words uses byte records, not NPY objects")
    memo, open_ids = {}, set()
    def decode(value, depth=0):
        need(depth <= 256, "Bounded saved graph")
        if value is None or type(value) in (bool, str, int):
            return value
        need(type(value) is dict, "Known typed snapshot")
        if set(value) == {"python_bytes", "length"}:
            key, length = value["python_bytes"], value["length"]
            need(type(key) is str and key.startswith("bytes:")
                 and type(length) is int and length >= 0 and key in got["byte_values"],
                 "Existing exact byte record")
            raw = got["byte_values"][key]
            need(type(raw) is bytes and len(raw) == length
                 and key == "bytes:" + sha256(raw).hexdigest(), "Original immutable bytes")
            return raw
        if set(value) == {"python_float_hex", "ieee754_le_hex"}:
            raw = bytes.fromhex(value["ieee754_le_hex"])
            need(len(raw) == 8, "Exact F64 scalar extent")
            number = struct.unpack("<d", raw)[0]
            need(number.hex() == value["python_float_hex"], "F64 display and words agree")
            return number
        if set(value) == {"object_ref"}:
            token = value["object_ref"]
            need(type(token) is int and token in memo and token not in open_ids,
                 "Only previously expanded acyclic aliases")
            return memo[token]
        need(type(value.get("object_id")) is int and value["object_id"] >= 0,
             "Explicit object identity")
        token = value["object_id"]
        need(token not in memo and token not in open_ids, "Unique expanded object")
        open_ids.add(token)
        try:
            if set(value) == {"object_id", "dict_items"}:
                items = value["dict_items"]
                need(type(items) is list, "Saved dictionary items")
                out = {}
                memo[token] = out
                for pair in items:
                    need(type(pair) is list and len(pair) == 2, "Saved named pair")
                    key = decode(pair[0], depth + 1)
                    need(type(key) is str and key not in out, "Unique encoder field")
                    out[key] = decode(pair[1], depth + 1)
            elif set(value) in ({"object_id", "tuple"}, {"object_id", "list"}):
                kind = "tuple" if "tuple" in value else "list"
                need(type(value[kind]) is list, "Saved bounded sequence")
                out = [decode(x, depth + 1) for x in value[kind]]
                if kind == "tuple":
                    out = tuple(out)
                memo[token] = out
            else:
                raise ValueError("Arbitrary classes, arrays and unknown scalar codecs are not restored")
            return out
        finally:
            open_ids.remove(token)
    return decode(got["value"])

TENSOR_FIELDS = {"kind", "dtype", "shape", "stride", "device", "layout",
                 "byteorder", "contiguous_value_bytes", "nbytes", "sha256"}

def exact_tensor_words(value, expected):
    need(type(value) is dict and set(value) == TENSOR_FIELDS,
         "Complete original named tensor record")
    need(value["kind"] == "torch-tensor-values-v1"
         and value["dtype"] == expected["dtype"]
         and value["shape"] == tuple(expected["shape"])
         and value["stride"] == tuple(expected["stride"])
         and value["device"] == "cpu" and value["layout"] == "torch.strided"
         and value["byteorder"] == "little" == sys.byteorder,
         "Exact fixed CPU tensor layout")
    raw = value["contiguous_value_bytes"]
    need(identity(raw) == {"bytes": expected["nbytes"], "sha256": expected["sha256"]}
         and value["nbytes"] == expected["nbytes"] and value["sha256"] == expected["sha256"],
         "Exact complete tensor word identity")
    return raw

def restore_fixed_tensor(raw, expected, torch, np):
    """Only reinterpret/copy admitted words; no model, cast, pooling or normalization."""
    need(identity(raw) == {"bytes": expected["nbytes"], "sha256": expected["sha256"]},
         "Tensor bytes changed before reconstruction")
    words = np.frombuffer(raw, dtype=expected["numpy_dtype"]).copy()
    tensor = torch.from_numpy(words.reshape(tuple(expected["shape"])))
    dtype = {"torch.float32": torch.float32, "torch.int64": torch.int64}[expected["dtype"]]
    need(tensor.dtype == dtype and tensor.device.type == "cpu"
         and tuple(tensor.stride()) == tuple(expected["stride"]), "Restored exact tensor type")
    observed = tensor.reshape(-1).view(torch.uint8).numpy().tobytes(order="C")
    need(observed == raw, "Restored tensor preserves every original byte")
    return tensor

def pooling_pair_words(value):
    """The two contiguous F32 rows are the exact original stack/astype output words."""
    need(type(value) is dict and set(value) == {"mask", "pooled", "unit"},
         "Complete actual pooling output")
    result = []
    for key in ("pooled", "unit"):
        row = value[key]
        need(type(row) is dict and set(row) == TENSOR_FIELDS
             and row["kind"] == "torch-tensor-values-v1"
             and row["dtype"] == "torch.float32" and row["shape"] == (1, 768)
             and row["stride"] == (768, 1) and row["device"] == "cpu"
             and row["layout"] == "torch.strided" and row["byteorder"] == "little",
             "Original complete pooled/unit CPU F32 rows")
        raw = row["contiguous_value_bytes"]
        need(type(raw) is bytes and len(raw) == row["nbytes"] == 3072
             and sha256(raw).hexdigest() == row["sha256"], "Pooled/unit exact bytes")
        result.append(raw)
    return b"".join(result)
