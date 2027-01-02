"""Validate the frozen driver's exact JSON copy convention, without execution.

The original input bytes remain separately pinned. A canonical child copy is
not expected to equal the input's whitespace. This helper changes no original
result, envelope, operation, source freeze, or failure status.
"""
import hashlib
import json


def check_protocol_copy(original, copied, expected_input_sha256):
    if (type(original) is not bytes or type(copied) is not bytes
            or not 0 < len(original) <= 65536 or not 0 < len(copied) <= 65536
            or hashlib.sha256(original).hexdigest() != expected_input_sha256):
        raise ValueError("original protocol identity or copy bounds")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate original protocol key")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError("nonfinite protocol value: " + value)

    value = json.loads(original.decode("utf-8"), object_pairs_hook=unique, parse_constant=nonfinite)
    expected = json.dumps(value, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode() + b"\n"
    if copied != expected:
        raise ValueError("copy differs from frozen driver canonical bytes")
    return {"input_sha256": expected_input_sha256, "input_bytes": len(original),
            "copy_sha256": hashlib.sha256(copied).hexdigest(), "copy_bytes": len(copied),
            "copy_matches_exact_frozen_serializer": True,
            "original_bytes_equal_copy": original == copied}
