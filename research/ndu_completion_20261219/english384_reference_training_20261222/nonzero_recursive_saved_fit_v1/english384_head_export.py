"""Bounded data-only export to the original 384-wide Sequence Reader artifact.
No training, model import, file access, selection or execution authority.
"""
import hashlib
import json
import math
import struct

Q = 1 << 24
WIDTH = 384
IDENTITIES = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
              "quantization_digest", "preprocessing_digest", "adapter_digest")
PROVENANCE = ("dataset_manifest_sha256", "training_source_sha256",
              "training_result_sha256", "objective_sha256",
              "normalization_sha256", "numeric_epoch_sha256")


def require(value, rule):
    if not value:
        raise ValueError(rule)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def digest(value):
    require(type(value) is str and len(value) == 64
            and set(value) <= set("0123456789abcdef")
            and value != "0" * 64, "nonzero lowercase SHA256")
    return value


def word(value):
    require(type(value) is str and len(value) == 16
            and set(value) <= set("0123456789abcdef"), "canonical F64 LE word")
    raw = bytes.fromhex(value)
    x = struct.unpack("<d", raw)[0]
    require(math.isfinite(x), "finite master coefficient")
    return x
