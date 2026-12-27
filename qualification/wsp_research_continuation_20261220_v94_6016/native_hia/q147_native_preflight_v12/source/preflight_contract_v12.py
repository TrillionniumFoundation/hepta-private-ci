# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Fixed raw-wire contract and independent qualification oracle.

The oracle is test-only Python integer arithmetic. It is not used to fill a
native acceptance flag. A real owner must bind the complete input artifact,
original E6 center, compiled Core and retained actual native result itself.
"""
import hashlib
import struct

NETWORK_WORDS = 4324
Q_WORDS = 147
Q_INDICES = tuple(i for row in range(3) for i in (*range(4128 + row * 48, 4128 + (row + 1) * 48), 4320 + row))
EDITABLE = frozenset(Q_INDICES)
PROTECTED_WORDS = 4177
INPUT_BYTES, CERT_BYTES, WORK_BYTES = 70424, 640, 8192
PARENT_BASE, CANDIDATE_BASE, CENTER_BASE = 64, 34656, 69248
MAGIC = int.from_bytes(b"HPQ147V1", "little")
CERT_MAGIC = int.from_bytes(b"HPQ147C1", "little")
HEADER = (MAGIC, 1, NETWORK_WORDS, Q_WORDS, 64, 2148, 264, 0)
EXP_MASK, FRAC_MASK = 0x7FF0000000000000, (1 << 52) - 1
U64_MAX = (1 << 64) - 1
RADIUS_NUMERATOR = 501547100544088579179142412049
RADIUS_DENOMINATOR = 1267650600228229401496703205376
THRESHOLD = RADIUS_NUMERATOR << 2048
# Public, exact constant identity; no optimization or checkpoint computation.
RADIUS_ROOT_NUMERATOR = 708199901541993
RADIUS_WORD = (1022 << 52) | ((RADIUS_ROOT_NUMERATOR << 3) - (1 << 52))
ORIGINAL_CENTER_SHA256 = "1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d"


def _bytes(value, size):
    if type(value) is not bytes or len(value) != size:
        raise ValueError("complete fixed raw byte extent required")
    return value


def pack_fixture_image(parent_network, candidate_network, center_q):
    """Pure byte packaging. Synthetic fixtures have no production authority."""
    return (struct.pack("<8Q", *HEADER)
            + _bytes(parent_network, 8 * NETWORK_WORDS)
            + _bytes(candidate_network, 8 * NETWORK_WORDS)
            + _bytes(center_q, 8 * Q_WORDS))


def pack_original_center_image(parent_network, candidate_network, original_center_q):
    """Additional center-byte check; this function does not authenticate an owner."""
    center = _bytes(original_center_q, 8 * Q_WORDS)
    if hashlib.sha256(center).hexdigest() != ORIGINAL_CENTER_SHA256:
        raise ValueError("original E6 center bytes differ")
    return pack_fixture_image(parent_network, candidate_network, center)


def _finite(word):
    return word & EXP_MASK != EXP_MASK


def _units(word):
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError("nonfinite binary64 has no integer-units interpretation")
    fraction = word & FRAC_MASK
    magnitude = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
    return -magnitude if word >> 63 else magnitude


def _certificate(status, network, protected, center, q, kind=0, index=U64_MAX, total=0):
    header = (CERT_MAGIC, 1, status, network, protected, center, q, 66, 2148, 4224, kind, index, 0, 0)
    if total < 0 or total.bit_length() > 4224:
        raise ValueError("test oracle total outside fixed output width")
    return struct.pack("<14Q", *header) + total.to_bytes(528, "little")


def reference_certificate(image, certificate_bytes=CERT_BYTES, work_bytes=WORK_BYTES):
    """Independent unbounded-int oracle; not the limb implementation."""
    if type(image) is not bytes or type(certificate_bytes) is not int or type(work_bytes) is not int:
        raise ValueError("exact fixture types required")
    if not 0 <= certificate_bytes <= CERT_BYTES or not 0 <= work_bytes <= WORK_BYTES:
        raise ValueError("qualification output extents are bounded")
    unchanged = b"\xa5" * certificate_bytes
    if len(image) != INPUT_BYTES or certificate_bytes != CERT_BYTES or work_bytes != WORK_BYTES:
        return 1, unchanged
    if struct.unpack_from("<8Q", image) != HEADER:
        return 2, unchanged
    parent = struct.unpack_from("<4324Q", image, PARENT_BASE)
    candidate = struct.unpack_from("<4324Q", image, CANDIDATE_BASE)
    center = struct.unpack_from("<147Q", image, CENTER_BASE)
    protected = 0
    for i, (p, x) in enumerate(zip(parent, candidate)):
        if not _finite(p) or not _finite(x):
            return 3, _certificate(3, i, protected, 0, 0, 1, i)
        if i not in EDITABLE:
            if p != x:
                return 4, _certificate(4, i, protected, 0, 0, 2, i)
            protected += 1
    if protected != PROTECTED_WORDS:
        raise ValueError("fixed scatter/protected inventory differs")
    for i, raw in enumerate(center):
        if not _finite(raw):
            return 3, _certificate(3, NETWORK_WORDS, PROTECTED_WORDS, i, 0, 3, i)
    total = sum((_units(candidate[index]) - _units(center[q])) ** 2
                for q, index in enumerate(Q_INDICES))
    if total.bit_length() > 4206:
        raise ValueError("test oracle violates derived finite-F64 bound")
    if total <= THRESHOLD:
        return 0, _certificate(0, NETWORK_WORDS, PROTECTED_WORDS, Q_WORDS, Q_WORDS, total=total)
    most_significant_differing_digit = ((total ^ THRESHOLD).bit_length() - 1) // 16
    return 6, _certificate(6, NETWORK_WORDS, PROTECTED_WORDS, Q_WORDS, Q_WORDS, 7,
                           most_significant_differing_digit, total)


def qualification_cases():
    """Exactly 23 ordinary bounded inputs; constructing these does not run HIA."""
    if RADIUS_ROOT_NUMERATOR ** 2 != RADIUS_NUMERATOR or RADIUS_DENOMINATOR != 1 << 100:
        raise ValueError("original exact boundary fixture changed")
    cases = []
    def add(name, *, parent=None, q=None, center=None, candidate_mutations=None,
            header_mutation=None, truncate=0, cert_bytes=CERT_BYTES, work_bytes=WORK_BYTES):
        p = [0] * NETWORK_WORDS if parent is None else list(parent)
        x = p[:]
        if q is not None:
            if len(q) != Q_WORDS:
                raise ValueError("exact Q fixture extent")
            for index, word in zip(Q_INDICES, q):
                x[index] = word
        for index, word in candidate_mutations or ():
            x[index] = word
        cp = [0] * Q_WORDS if center is None else list(center)
        image = pack_fixture_image(struct.pack("<4324Q", *p), struct.pack("<4324Q", *x),
                                   struct.pack("<147Q", *cp))
        if header_mutation is not None:
            field, value = header_mutation
            b = bytearray(image)
            struct.pack_into("<Q", b, field * 8, value)
            image = bytes(b)
        if truncate:
            image = image[:-truncate]
        status, certificate = reference_certificate(image, cert_bytes, work_bytes)
        cases.append({"name": name, "image": image, "certificate_bytes": cert_bytes,
                      "work_bytes": work_bytes, "expected_status": status,
                      "expected_certificate": certificate})
    add("zero")
    add("signed_zero_q", q=[(i & 1) << 63 for i in range(Q_WORDS)],
        center=[((i + 1) & 1) << 63 for i in range(Q_WORDS)])
    add("minimum_subnormal_opposite", q=[1] + [0] * 146, center=[(1 << 63) | 1] + [0] * 146)
    add("normal_subnormal_adjacent", q=[1 << 52] + [0] * 146, center=[(1 << 52) - 1] + [0] * 146)
    largest = 0x7FEFFFFFFFFFFFFF
    add("maximum_finite_opposite_all147", q=[largest] * 147, center=[largest | (1 << 63)] * 147)
    add("maximum_finite_equal_all147", q=[largest] * 147, center=[largest] * 147)
    mixed = [((1 + (i * 37) % 2046) << 52) | ((i * 104729) & FRAC_MASK) | ((i & 1) << 63)
             for i in range(Q_WORDS)]
    add("mixed_exponent_accumulation", q=mixed, center=mixed[::-1])
    add("radius_predecessor", q=[RADIUS_WORD - 1] + [0] * 146)
    add("radius_exact_equality", q=[RADIUS_WORD] + [0] * 146)
    add("radius_successor", q=[RADIUS_WORD + 1] + [0] * 146)
    add("every_scattered_q_slot", q=[0x3F50000000000000] * 147)
    add("protected_first_signed_zero", candidate_mutations=[(0, 1 << 63)])
    add("protected_fourth_w2_row", candidate_mutations=[(4272, 1)])
    add("protected_final_bias", candidate_mutations=[(4323, 1)])
    p = [0] * NETWORK_WORDS
    p[0] = 0x7FF0000000000000
    add("parent_positive_infinity", parent=p)
    add("candidate_negative_infinity", q=[0xFFF0000000000000] + [0] * 146)
    add("candidate_nan", q=[0x7FF8000000000001] + [0] * 146)
    add("center_nan", center=[0] * 146 + [0x7FF8000000000001])
    add("header_magic", header_mutation=(0, 0))
    add("header_dtype", header_mutation=(4, 32))
    add("input_extent", truncate=1)
    add("certificate_extent", cert_bytes=CERT_BYTES - 1)
    add("workspace_extent", work_bytes=WORK_BYTES - 1)
    if len(cases) != 23:
        raise ValueError("fixed finite qualification inventory differs")
    return cases

