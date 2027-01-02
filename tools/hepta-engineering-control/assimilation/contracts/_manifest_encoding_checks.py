"""Check a native manifest's complete canonical ASCII JSON without encoding it."""

import json

FIELDS = (
    "authorizationWitness",
    "filesystemScopeDigest",
    "hostIdentityDigest",
    "identityMapDigest",
    "networkSurfaceDigest",
    "observedAt",
    "osReleaseDigest",
    "packageInventoryDigest",
    "secretReferenceDigest",
    "serviceGraphDigest",
    "systemClass",
    "systemId",
)


class NativeManifestError(RuntimeError):
    """Native admission, transport or result validation failed."""


def capture_rows(value):
    """Snapshot underlying str data; user-defined str methods are not invoked."""
    if type(value) is not dict or len(value) not in (11, 12):
        raise NativeManifestError("manifest field set")
    fields = FIELDS if len(value) == 12 else tuple(
        name for name in FIELDS if name != "serviceGraphDigest"
    )
    if set(value) != set(fields):
        raise NativeManifestError("manifest field set")
    rows = []
    for key, item in dict.items(value):
        if not isinstance(item, str):
            raise NativeManifestError("manifest value is not text")
        text = str.__str__(item)
        if type(text) is not str:
            raise NativeManifestError("base str snapshot")
        rows.append((key, text))
    return tuple(rows)


def _string_end(data, start):
    """Validate minimal lowercase ensure_ascii spelling for one JSON string."""
    if start >= len(data) or data[start] != 34:
        raise NativeManifestError("JSON string expected")
    position = start + 1
    while position < len(data):
        byte = data[position]
        if byte == 34:
            return position + 1
        if byte == 92:
            position += 1
            if position >= len(data):
                break
            escape = data[position]
            if escape in b'"\\bfnrt':
                position += 1
                continue
            if escape != 117 or position + 5 > len(data):
                break
            digits = data[position + 1:position + 5]
            if any(byte not in b"0123456789abcdef" for byte in digits):
                break
            scalar = int(digits, 16)
            if 32 <= scalar <= 126 or scalar in (8, 9, 10, 12, 13):
                break
            position += 5
            continue
        if byte < 32 or byte > 126:
            break
        position += 1
    raise NativeManifestError("noncanonical JSON string")


def validate_complete(data, rows):
    """Require every field, value and byte spelling; never manufacture output."""
    fields = FIELDS if len(rows) == 12 else tuple(
        name for name in FIELDS if name != "serviceGraphDigest"
    )
    if not data.startswith(b"{"):
        raise NativeManifestError("manifest JSON object expected")
    position = 1
    for ordinal, name in enumerate(fields):
        if ordinal:
            if data[position:position + 1] != b",":
                raise NativeManifestError("manifest member separator")
            position += 1
        end = _string_end(data, position)
        if data[position + 1:end - 1] != name.encode("ascii"):
            raise NativeManifestError("manifest key order")
        if data[end:end + 1] != b":":
            raise NativeManifestError("manifest member colon")
        position = _string_end(data, end + 1)
    if data[position:] != b"}":
        raise NativeManifestError("manifest trailing data")
    try:
        pairs = json.loads(data, object_pairs_hook=lambda items: items)
    except (UnicodeError, ValueError, RecursionError) as error:
        raise NativeManifestError("manifest JSON value") from error
    expected = dict(rows)
    if len(pairs) != len(rows) or tuple(key for key, _ in pairs) != fields:
        raise NativeManifestError("manifest complete field set")
    for key, value in pairs:
        # JSON decoding combines adjacent escaped surrogate pairs. UTF-16 with
        # surrogatepass preserves exactly the equivalence used by ensure_ascii.
        if type(value) is not str or (
            str.encode(value, "utf-16-le", "surrogatepass")
            != str.encode(expected[key], "utf-16-le", "surrogatepass")
        ):
            raise NativeManifestError("manifest value differs")

