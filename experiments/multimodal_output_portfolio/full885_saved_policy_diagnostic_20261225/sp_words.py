"""Read saved IEEE words; never infer an omitted coefficient or array."""
import hashlib
import math
import struct

def raw_words(value, width, finite=True):
    if type(value) is not str or len(value) != 16 * width:
        raise ValueError("Wrong fixed binary64 byte length")
    raw = bytes.fromhex(value)
    if raw.hex() != value:
        raise ValueError("Noncanonical byte representation")
    words = struct.unpack("<" + "d" * width, raw)
    if finite and not all(math.isfinite(x) for x in words):
        raise ValueError("Nonfinite saved word")
    return words

def scalar(record):
    if type(record) is not dict:
        raise ValueError("A saved scalar record is required")
    value, = raw_words(record["ieee754_le_hex"], 1)
    if value.hex() != record["float_hex"] or value != record["display"]:
        raise ValueError("Saved scalar representations disagree")
    return value

def row(record, shape, context, finite=True):
    if (type(record) is not dict or record["dtype"] != "<f8"
            or record["shape"] != list(shape) or record["context"] != context):
        raise ValueError("Saved array row type, shape, or context differs")
    size = math.prod(shape) if shape else 1
    values = raw_words(record["words_le_hex"], size, finite)
    if [x.hex() for x in values] != record["float_hex"]:
        raise ValueError("Saved array word representations disagree")
    digest = record["source_npy_sha256"]
    if (type(digest) is not str or len(digest) != 64
            or record["source_content_key"] != "npy:" + digest):
        raise ValueError("Saved NPY source identity is absent")
    return values

def history(value):
    if (type(value) is not list or len(value) > 2
            or any(type(pair) is not list or len(pair) != 2
                   or type(pair[0]) is not int or pair[0] not in (1, 2)
                   or type(pair[1]) is not int or pair[1] not in (-1, 1)
                   for pair in value)):
        raise ValueError("Invalid public action/result history")
    return tuple(tuple(pair) for pair in value)

def checked_state(node):
    words = raw_words(node["state400_words_le_hex"], 400)
    raw = bytes.fromhex(node["state400_words_le_hex"])
    if (node["state400_row_bytes"] != 3200
            or hashlib.sha256(raw).hexdigest() != node["state400_row_sha256"]):
        raise ValueError("Full saved 400-state identity differs")
    return words

def numerical_key(words):
    """IEEE equality for finite words: signed zero does not create new information."""
    return b"".join(struct.pack("<d", 0.0 if x == 0.0 else x) for x in words).hex()
