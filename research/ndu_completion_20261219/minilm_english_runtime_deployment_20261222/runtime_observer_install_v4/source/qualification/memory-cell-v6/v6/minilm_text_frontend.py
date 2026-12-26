"""Explicit English MiniLM -> full 384-word Q24 packet; no model download or projection.

The caller admits source files and the numerical runtime before constructing this
frontend. A packet is an execution record, not a source-use grant or remote proof.
Failed calls retain the caller's trace and are never retried here.
"""
import hashlib
import math
import struct
import time

from .encoder import MiniLMEncoder, canonical

SOURCE_SHA = "ab195e4569a99b0c8b0c6764e09f8abbe657acd0516159055b8e15fad0cdace9"
ENCODER_SHA = "8c9ab4a8c2402315d9720099f7e72559da6af12ea1440b030029ef3cd9ab75d2"
MODEL_SHA = "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21"
TOKENIZER_SHA = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
DIMENSION = 384
PACKET_CAP = 131072
SELECTION_FIELDS = ("encoder_impl_sha256", "frontend_impl_sha256", "runtime_sha256")
SCOPE_FIELDS = ("request_id", "principal_id", "purpose_id", "scope_id",
                "generation", "authority_epoch", "expires_at_ms")
PROFILE = {"source_sha256": SOURCE_SHA, "dimension": DIMENSION,
           "pooling": "masked-mean-l2", "native_batch": 1, "max_tokens": 128}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest_bytes(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)
            or value == "0" * 64):
        raise ValueError("nonzero lowercase SHA256 required")
    return bytes.fromhex(value)


def q24_rne(value):
    """Exact binary64 -> Q24, nearest integer with ties to even; no saturation."""
    value = float(value)
    if not math.isfinite(value) or not -8.0 <= value <= 8.0:
        raise ValueError("finite Q24 source outside [-8,8]")
    numerator, denominator = value.as_integer_ratio()
    magnitude, remainder = divmod(abs(numerator) << 24, denominator)
    twice = remainder << 1
    if twice > denominator or (twice == denominator and magnitude & 1):
