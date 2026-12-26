"""Deterministic input recipes for an independent, not-yet-run Rust oracle.

Candidate hashes are bound only by the frozen original Rust `bind` operation.
This module does not implement a validator or calculate candidate digests.
Expected tags annotate source-review assertions; Rust remains the oracle.
"""
from dataclasses import dataclass
from itertools import combinations
import json
import struct

HEADER = 768
ROW = 216
WORKSPACE = 26048
ONE = 1 << 32
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1
OK = (0, U64_MAX)
EMPTY_SUPPORT = (2, 16)
NONCANONICAL = (13, U64_MAX)
INVALID = U32_MAX
SHORT = U32_MAX - 1
ALPHABET = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._:-"


def word(data, index, value):
    struct.pack_into("<Q", data, index * 8, value & U64_MAX)


def row_word(data, row, index, value):
    struct.pack_into("<Q", data, HEADER + row * ROW + index * 8, value & U64_MAX)


def digest(data, index, value):
    assert len(value) == 32
    data[128 + index * 32:160 + index * 32] = value


def support(data, row, value):
    assert len(value) == 32
    start = HEADER + row * ROW + 56
    data[start:start + 32] = value


def identifier(data, row, value):
    assert 1 <= len(value) <= 128 and all(b in ALPHABET for b in value)
    row_word(data, row, 0, len(value))
    start = HEADER + row * ROW + 88
    data[start:start + 128] = value + bytes(128 - len(value))


def base(count=3):
    rows = count if 1 <= count <= 128 else 0
    data = bytearray(HEADER + ROW * rows)
    values = [1, count, count, 9, 20, 100, 100, 9, 10, 30, 100, 9, 10, 30, 100, 0]
    for i, value in enumerate(values):
        word(data, i, value)
    for i in range(19):
        digest(data, i, bytes([i + 1]) * 32)
    digest(data, 16, bytes([4]) * 32)
    digest(data, 17, bytes([4]) * 32)
    digest(data, 18, bytes([2]) * 32)
    for i in range(rows):
        identifier(data, i, f"id:{i:03}".encode("ascii"))
        for j, value in enumerate((1, 0, -1, ONE, 0, ONE), 1):
            row_word(data, i, j, value)
        support(data, i, bytes([1 + i % 255]) * 32)
    return data


@dataclass(frozen=True)
class Case:
    label: str
    source: bytes
    after_bind: tuple = ()
    expected: tuple | None = OK
    mode: str = "validate"
    bind: bool = True


def patch_bound(bound, operations):
    data = bytearray(bound)
    for kind, offset, value in operations:
        if kind == "word":
            word(data, offset, value)
        elif kind == "digest":
            digest(data, offset, value)
        elif kind == "xor":
            data[offset] ^= value
        else:
            raise ValueError(f"unknown recipe operation {kind}")
    return bytes(data)


def word_op(index, value):
    return ("word", index, value)


def digest_op(index, value):
    return ("digest", index, bytes(value))


def xor_op(index, position=0, mask=1):
    return ("xor", 128 + index * 32 + position, mask)


def request_cases():
    """All cases here reconstruct real original request types, including 0/129."""
    for count in (1, 2, 3, 127, 128):
        yield Case(f"count-valid-{count}", bytes(base(count)))
    for count in (0, 129):
        yield Case(f"count-real-Vec-{count}", bytes(base(count)), expected=(1, U64_MAX), bind=False)

    for i in range(16):
        yield Case(f"digest-zero-{i}", bytes(base()), (digest_op(i, bytes(32)),), (2, i))
        for pos in range(32):
            for mask in (1, 128):
                value = bytes([0]) * pos + bytes([mask]) + bytes(31 - pos)
                operations = [digest_op(i, value)]
                if i == 1:
                    operations.append(digest_op(18, value))
                if i == 3:
                    operations.extend((digest_op(16, value), digest_op(17, value)))
                # A one-hot supplied binding may disagree with the original
                # digest. Its independent Rust result is compared in full.
                expected = None if i in (9, 10) else OK
                yield Case(f"digest-onehot-{i}-{pos}-{mask}", bytes(base()), tuple(operations), expected)

    for first, second in combinations(range(16), 2):
        operations = (digest_op(first, bytes(32)), digest_op(second, bytes(32)))
        yield Case(f"digest-priority-{first}-{second}", bytes(base()), operations, (2, first))

    for index, status in ((9, 3), (10, 4), (16, 6), (17, 6), (18, 7)):
        for pos in range(32):
            for mask in (1, 128):
                yield Case(f"digest-compare-{index}-{pos}-{mask}", bytes(base()),
                           (xor_op(index, pos, mask),), (status, U64_MAX))

    for declared in (0, 1, 2, 3, 4, 128, 129, U32_MAX):
        yield Case(f"declared-{declared}", bytes(base()), (word_op(2, declared),),
                   OK if declared == 3 else (5, U64_MAX))

    for generation in (0, 1, U32_MAX, U32_MAX + 1, U64_MAX - 1, U64_MAX):
        ops = tuple(word_op(i, generation) for i in (3, 7, 11))
        yield Case(f"generation-equal-{generation}", bytes(base()), ops)
        for field in (7, 11):
            yield Case(f"generation-mismatch-{field}-{generation}", bytes(base()),
                       ops + (word_op(field, generation ^ (1 << 63)),), (8, U64_MAX))

    for sequence in (0, 1, U32_MAX, U32_MAX + 1, U64_MAX - 1, U64_MAX):
        ops = tuple(word_op(i, v) for i, v in ((4, sequence), (8, 0), (9, U64_MAX),
                                              (12, 0), (13, U64_MAX)))
        yield Case(f"window-full-{sequence}", bytes(base()), ops)
        exact = tuple(word_op(i, sequence) for i in (4, 8, 9, 12, 13))
        yield Case(f"window-singleton-{sequence}", bytes(base()), exact)
    for start, end in ((8, 9), (12, 13)):
        for sequence in (9, 10, 11, 29, 30, 31):
            yield Case(f"window-boundary-{start}-{sequence}", bytes(base()),
                       (word_op(start, 10), word_op(end, 30), word_op(4, sequence)),
                       OK if 10 <= sequence <= 30 else (10, U64_MAX))
        for left, right in ((1, 0), (U64_MAX, U64_MAX - 1), (U64_MAX, 0)):
            yield Case(f"window-reversed-{start}-{left}-{right}", bytes(base()),
                       (word_op(start, left), word_op(end, right)), (9, U64_MAX))

    for maximum, measured, status in ((5, 10, 11), (6, 14, 12)):
        for limit in (0, 1, U32_MAX - 1, U32_MAX):
            for value in sorted({0, limit, max(0, limit - 1), min(U32_MAX, limit + 1), U32_MAX}):
                yield Case(f"quality-{maximum}-{limit}-{value}", bytes(base()),
                           (word_op(maximum, limit), word_op(measured, value)),
                           OK if value <= limit else (status, U64_MAX))

    for legal in (0, 1):
        for veto in (0, 1):
            value = base(1)
            row_word(value, 0, 1, legal)
            row_word(value, 0, 2, veto)
            yield Case(f"flags-{legal}-{veto}", bytes(value))
    for utility in (-(1 << 63), -(1 << 63) + 1, -(1 << 32), -1, 0, 1,
                    1 << 32, (1 << 63) - 2, (1 << 63) - 1):
        value = base(1)
        row_word(value, 0, 3, utility)
        yield Case(f"utility-{utility}", bytes(value))
    for field in (4, 5, 6):
        for probability in (0, 1, ONE - 1, ONE):
            value = base(1)
            row_word(value, 0, field, probability)
            yield Case(f"probability-{field}-{probability}", bytes(value))

    for byte in ALPHABET:
        value = base(1)
        identifier(value, 0, bytes([byte]))
        yield Case(f"identifier-alphabet-{byte}", bytes(value))
    for position in range(128):
        a = b"A" * position + b"A" + b"z" * (127 - position)
        b = b"A" * position + b"B" + b"z" * (127 - position)
        for name, left, right, expected in (("up", a, b, OK), ("down", b, a, NONCANONICAL),
                                           ("duplicate", a, a, NONCANONICAL)):
            value = base(2)
            identifier(value, 0, left)
            identifier(value, 1, right)
            yield Case(f"identifier-position-{position}-{name}", bytes(value), expected=expected)
    for length in range(1, 128):
        for descending in (False, True):
            left, right = b"q" * length, b"q" * (length + 1)
            if descending:
                left, right = right, left
            value = base(2)
            identifier(value, 0, left)
            identifier(value, 1, right)
            yield Case(f"identifier-prefix-{length}-{descending}", bytes(value),
                       expected=NONCANONICAL if descending else OK)

    value = base(128)
    for i in range(128):
        identifier(value, i, f"{i:03}".encode() + b"Z" * 125)
    yield Case("maximum-canonical-preimage-25391", bytes(value))
    for position in range(32):
        for mask in (1, 128):
            value = base(1)
            support(value, 0, bytes(position) + bytes([mask]) + bytes(31 - position))
            yield Case(f"support-onehot-{position}-{mask}", bytes(value))
    for row in range(128):
        value = base(128)
        support(value, row, bytes(32))
        yield Case(f"support-zero-row-{row}", bytes(value), expected=EMPTY_SUPPORT)
        if row < 127:
            # The empty support is visited before the following inversion.
            identifier(value, row + 1, b"0")
            yield Case(f"earlier-support-before-later-order-{row}", bytes(value), expected=EMPTY_SUPPORT)
        if row > 0:
            value = base(128)
            identifier(value, row, b"0")
            support(value, row, bytes(32))
            # In the same row, strict order is checked before support.
            yield Case(f"same-row-order-before-support-{row}", bytes(value), expected=NONCANONICAL)

    failures = ("empty", "set", "order", "declared", "policy", "objective", "generation",
                "window", "expired", "ece", "ood", "row-order", "row-support")
    statuses = ((2, 0), (3, U64_MAX), (4, U64_MAX), (5, U64_MAX), (6, U64_MAX),
                (7, U64_MAX), (8, U64_MAX), (9, U64_MAX), (10, U64_MAX),
                (11, U64_MAX), (12, U64_MAX), NONCANONICAL, EMPTY_SUPPORT)

    def add_failure(name, value, ops):
        table = {"empty": digest_op(0, bytes(32)), "set": xor_op(9), "order": xor_op(10),
                 "declared": word_op(2, 0), "policy": xor_op(16), "objective": xor_op(18),
                 "generation": word_op(7, 10), "expired": word_op(4, 31),
                 "ece": word_op(10, 101), "ood": word_op(14, 101)}
        if name == "window":
            ops.extend((word_op(8, 31), word_op(9, 30)))
        elif name == "row-order":
            identifier(value, 2, b"0")
        elif name == "row-support":
            support(value, 2, bytes(32))
        else:
            ops.append(table[name])

    for i, j in combinations(range(len(failures)), 2):
        value, ops = base(), []
        add_failure(failures[i], value, ops)
        add_failure(failures[j], value, ops)
        yield Case(f"priority-{failures[i]}-{failures[j]}", bytes(value), tuple(ops), statuses[i])
    for count in (0, 129):
        for name in failures[:11]:
            value, ops = base(count), []
            add_failure(name, value, ops)
            yield Case(f"real-count-{count}-before-{name}", bytes(value), tuple(ops), (1, U64_MAX), bind=False)

    for count in (1, 3, 128):
        yield Case(f"ignored-original-fields-{count}", bytes(base(count)), mode="validate-ignored")


@dataclass(frozen=True)
class ProtocolCase:
    label: str
    source: bytes
    output_length: int
    workspace_length: int
    expected_return: int


def protocol_cases():
    """Malformed ABI calls never enter the original typed-request oracle."""
    canonical = bytes(base(1))
    required = len(canonical) + 80

    def invalid(label, value):
        return ProtocolCase(label, bytes(value), required + 31, WORKSPACE, INVALID)

    for length in (0, 1, 7, 8, 127, 128, 735, 736, 767):
        yield invalid(f"short-source-{length}", canonical[:length])
    for version in (0, 2, U64_MAX):
        value = bytearray(canonical)
        word(value, 0, version)
        yield invalid(f"version-{version}", value)
    for position in range(120, 128):
        value = bytearray(canonical)
        value[position] = 128
        yield invalid(f"reserved-word-{position}", value)
    for position in range(736, 768):
        value = bytearray(canonical)
        value[position] = 1
        yield invalid(f"reserved-header-{position}", value)
    for index in (2, 5, 6, 10, 14):
        for large in (U32_MAX + 1, U64_MAX):
            value = bytearray(canonical)
            word(value, index, large)
            yield invalid(f"u32-width-{index}-{large}", value)
    for n in (0, 2, 128, 129, U64_MAX):
        value = bytearray(canonical)
        word(value, 1, n)
        yield invalid(f"count-row-shape-{n}", value)
    for extra in (b"\x00", bytes(ROW)):
        yield invalid(f"trailing-source-{len(extra)}", canonical + extra)
    for short_by in (1, ROW):
        yield invalid(f"truncated-row-{short_by}", canonical[:-short_by])
    for index in (1, 2):
        for value in (2, U64_MAX):
            source = bytearray(canonical)
            row_word(source, 0, index, value)
            yield invalid(f"bool-width-{index}-{value}", source)
    for index in (4, 5, 6):
        for value in (ONE + 1, U64_MAX):
            source = bytearray(canonical)
            row_word(source, 0, index, value)
            yield invalid(f"probability-width-{index}-{value}", source)
    for length in (0, 129, U64_MAX):
        value = bytearray(canonical)
        row_word(value, 0, 0, length)
        yield invalid(f"identifier-length-{length}", value)
    for byte in range(256):
        if byte not in ALPHABET:
            value = bytearray(canonical)
            value[HEADER + 88] = byte
            yield invalid(f"identifier-illegal-byte-{byte}", value)
    for position in range(1, 128):
        value = bytearray(canonical)
        identifier(value, 0, b"A")
        value[HEADER + 88 + position] = 128
        yield invalid(f"identifier-padding-{position}", value)
    for length in (0, 1, required - 1):
        yield ProtocolCase(f"short-output-{length}", canonical, length, WORKSPACE, SHORT)
    for length in (0, 1, WORKSPACE - 1, WORKSPACE + 1):
        yield ProtocolCase(f"workspace-exact-{length}", canonical, required, length, INVALID)
    invalid_source = bytearray(canonical)
    word(invalid_source, 0, 0)
    yield ProtocolCase("invalid-before-short-output", bytes(invalid_source), 0, WORKSPACE, INVALID)
    yield ProtocolCase("wrong-workspace-before-short-output", canonical, 0, WORKSPACE - 1, INVALID)


WIDE_COUNTS = (130, 255, 256, U32_MAX, U32_MAX + 1, 1 << 63, U64_MAX)


def inventory():
    requests = list(request_cases())
    protocol = list(protocol_cases())
    labels = [case.label for case in requests] + [case.label for case in protocol]
    assert len(labels) == len(set(labels))
    assert all(len(case.source) <= 28416 for case in requests)
    assert all(case.mode in ("validate", "validate-ignored") for case in requests)
    assert sum(not case.bind for case in requests) == 24
    return {
        "schema": "codex.hia.intuition-request-case-plan.v2",
        "request_cases_planned": len(requests),
        "original_bind_requests_per_build": sum(case.bind for case in requests),
        "original_validate_requests_per_build": len(requests),
        "original_count_helper_requests_per_build": len(WIDE_COUNTS),
        "protocol_refusal_cases_planned": len(protocol),
        "wide_counts_helper_only": list(WIDE_COUNTS),
        "request_source_bytes": sum(len(case.source) for case in requests),
        "maximum_source_bytes": max(len(case.source) for case in requests),
        "executed_original_requests": 0,
        "executed_native_calls": 0,
        "hash_binding": "original Rust sha2 0.10.9 only; never a Python digest oracle",
        "candidate_error_order": "earlier support before later order; same-row order before support",
    }


if __name__ == "__main__":
    print(json.dumps(inventory(), sort_keys=True, indent=2))
