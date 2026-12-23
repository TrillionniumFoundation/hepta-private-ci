"""Independent byte/short-circuit oracle derived from the original Rust method.

This source does not load authored Core or supply a production fallback.
The claim String can be arbitrary; computed original SHA text is 64 bytes.
"""
import struct

REQUEST = 208
REPLY = 216
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64_MAX = (1 << 64) - 1
NAMESPACE = b"production_cognitive_mutation"


def header(schema=1, namespace=NAMESPACE, external=0):
    return (struct.pack("<6Q", 1, 1, schema, len(namespace), external, 0)
            + namespace[:32].ljust(32, b"\0") + bytes(128))


def digest_frame(phase, claimed, computed):
    assert len(computed) == 64
    return (struct.pack("<6Q", 1, phase, len(claimed), 64, 0, 0)
            + bytes(32) + claimed[:64].ljust(64, b"\0") + computed)


def word(source, offset, value):
    changed = bytearray(source)
    changed[offset:offset + 8] = struct.pack("<Q", value)
    return bytes(changed)


def expected(source, capacity):
    if len(source) != REQUEST:
        return INVALID, b""
    version, phase, first, second, external, reserved = struct.unpack("<6Q", source[:48])
    if version != 1 or reserved != 0:
        return INVALID, b""
    if phase == 1:
        if first > 0xFFFFFFFF or external > 1 or any(source[80:]):
            return INVALID, b""
        if any(source[48 + min(second, 32):80]):
            return INVALID, b""
        action = 1 if (first == 1 and second == len(NAMESPACE)
                       and source[48:48 + len(NAMESPACE)] == NAMESPACE
                       and external == 0) else 16
    elif phase in (2, 3):
        if second != 64 or external != 0 or any(source[48:80]):
            return INVALID, b""
        if any(source[80 + min(first, 64):144]):
            return INVALID, b""
        action = phase if first == 64 and source[80:144] == source[144:208] else 16
    else:
        return INVALID, b""
    if capacity < REPLY:
        return SHORT, b""
    return REPLY, source + struct.pack("<Q", action)


def well_formed_cases():
    namespaces = (NAMESPACE, b"", NAMESPACE[:-1], NAMESPACE + b"x",
                  NAMESPACE + b"x" * 4096, bytes(len(NAMESPACE)),
                  "完整".encode(), NAMESPACE.upper())
    for schema in (0, 1, 2, 0xFFFFFFFF):
        for namespace in namespaces:
            for external in (0, 1):
                yield "header-short-circuit-shapes", header(schema, namespace, external), REPLY + 7
    for index in range(len(NAMESPACE)):
        for bit in (1, 128):
            altered = bytearray(NAMESPACE)
            altered[index] ^= bit
            yield "every-namespace-byte", header(namespace=bytes(altered)), REPLY
    for phase in (2, 3):
        for base in (b"0" * 64, b"f" * 64, bytes(range(64))):
            yield "complete-digest-equality", digest_frame(phase, base, base), REPLY
            for index in range(64):
                for bit in (1, 128):
                    altered = bytearray(base)
                    altered[index] ^= bit
                    yield "every-digest-byte", digest_frame(phase, bytes(altered), base), REPLY
                    yield "every-reversed-digest-byte", digest_frame(phase, base, bytes(altered)), REPLY
        for logical in (0, 1, 31, 63, 64, 65, 127, 255, 1 << 32, 1 << 63, U64_MAX):
            source = digest_frame(phase, b"0" * min(logical, 64), b"0" * 64)
            yield "complete-claim-length-not-prefix", word(source, 16, logical), REPLY
    for logical in (len(NAMESPACE), 32, 33, 1 << 32, 1 << 63, U64_MAX):
        yield "complete-namespace-length-not-prefix", word(header(), 24, logical), REPLY


def cases():
    yield from well_formed_cases()
    good = header()
    for length in range(REQUEST):
        yield "short-input-before-capacity", good[:length], 0
    for extra in range(1, 10):
        yield "trailing-input", good + bytes(extra), REPLY
    for capacity in range(REPLY):
        yield "short-output-unchanged", good, capacity
    for source in (good, digest_frame(2, b"0" * 64, b"0" * 64), digest_frame(3, b"0" * 64, b"0" * 64)):
        for version in (0, 2, U64_MAX):
            yield "bad-version-before-capacity", word(source, 0, version), 0
        for phase in (0, 4, U64_MAX):
            yield "unknown-phase-before-capacity", word(source, 8, phase), 0
        for reserved in (1, U64_MAX):
            yield "nonzero-reserved-before-capacity", word(source, 40, reserved), 0
    for schema in (1 << 32, U64_MAX):
        yield "invalid-schema-transport", word(good, 16, schema), REPLY
    for external in (2, U64_MAX):
        yield "invalid-bool-transport", word(good, 32, external), REPLY
    for offset in (80, 143, 144, 207):
        source = bytearray(good)
        source[offset] = 1
        yield "unused-header-digest-bytes", bytes(source), REPLY
    for offset in range(48 + len(NAMESPACE), 80):
        source = bytearray(good)
        source[offset] = 1
        yield "header-witness-padding", bytes(source), REPLY
    for phase in (2, 3):
        source = digest_frame(phase, b"0" * 64, b"0" * 64)
        for computed in (0, 63, 65, U64_MAX):
            yield "invalid-computed-length-transport", word(source, 24, computed), REPLY
        for offset in (32, 40, 48, 79):
            changed = bytearray(source)
            changed[offset] = 1
            yield "unused-digest-header-bytes", bytes(changed), REPLY
        for offset in (80, 143):
            changed = bytearray(digest_frame(phase, b"", b"0" * 64))
            changed[offset] = 1
            yield "digest-witness-padding", bytes(changed), REPLY


def concurrent_cases():
    sources = (header(), digest_frame(2, b"0" * 64, b"0" * 64),
               digest_frame(3, b"0" * 64, b"f" * 64))
    for index in range(32):
        yield "reentrant-independent-frames", sources[index % 3], REPLY
