# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Closed B49/196 raw-F64 wire profile and qualification-only integer oracle.

The fixed native profile calculates supplied-center norms, not center identity.
Host packaging pins the original parent and extracts its49 center words without
float conversion. The oracle is never part of transaction acceptance.
"""
from hashlib import sha256
from math import isqrt
import struct

NETWORK_WORDS, PROTECTED_WORDS, EDIT_WORDS = 196, 147, 49
EDIT_INDICES = tuple(range(144, 192)) + (195,)
EDITABLE = frozenset(EDIT_INDICES)
INPUT_BYTES, CERT_BYTES, WORK_BYTES = 3592, 640, 8192
PARENT_BASE, CANDIDATE_BASE, CENTER_BASE = 64, 1632, 3200
MAGIC = int.from_bytes(b"HPB049V1", "little")
CERT_MAGIC = int.from_bytes(b"HPB049C1", "little")
HEADER = (MAGIC, 1, NETWORK_WORDS, EDIT_WORDS, 64, 2148, 264, 0)
EXP_MASK, FRAC_MASK = 0x7FF0000000000000, (1 << 52) - 1
U64_MAX = (1 << 64) - 1
RADIUS_NUMERATOR = 7473634191514381335401
RADIUS_DENOMINATOR = 18889465931478580854784
THRESHOLD = RADIUS_NUMERATOR << 2074
PARENT_BODY_SHA256 = "f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033"
REPAIRED_BODY_SHA256 = "f00327feb67700f1e622edec8669a3c83f2e61447f80358788212c07e89b67bd"
ORIGINAL_CENTER_SHA256 = "378588b63ad7b046e3b60ec98bd4a52bcaa8979b25c34e03d635b435e577f44b"


def exact_bytes(value, count):
    if type(value) is not bytes or len(value) != count:
        raise ValueError("complete fixed byte extent required")
    return value


def center_bytes(original_parent):
    parent = exact_bytes(original_parent, 1568)
    if sha256(parent).hexdigest() != PARENT_BODY_SHA256:
        raise ValueError("original full parent identity")
    center = b"".join(parent[i * 8:i * 8 + 8] for i in EDIT_INDICES)
    if sha256(center).hexdigest() != ORIGINAL_CENTER_SHA256:
        raise ValueError("original49 center byte identity")
    return center


def pack_fixture_image(parent, candidate, center):
    return (struct.pack("<8Q", *HEADER) + exact_bytes(parent, 1568)
            + exact_bytes(candidate, 1568) + exact_bytes(center, 392))


def pack_actual_image(parent, candidate, *, endpoint):
    allowed = {"original_parent": PARENT_BODY_SHA256, "repaired_b49": REPAIRED_BODY_SHA256}
    if endpoint not in allowed or sha256(exact_bytes(candidate, 1568)).hexdigest() != allowed[endpoint]:
        raise ValueError("only the two fixed existing endpoints")
    return pack_fixture_image(parent, candidate, center_bytes(parent))


def units(word):
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError("nonfinite binary64")
    magnitude = word & FRAC_MASK
    if exponent:
        magnitude = ((1 << 52) | magnitude) << (exponent - 1)
    return -magnitude if word >> 63 else magnitude


def certificate(status, scanned, protected, center, edits, kind=0, index=U64_MAX, total=0):
    if type(total) is not int or not 0 <= total < 1 << 4206:
        raise ValueError("fixed conservative output bound")
    header = (CERT_MAGIC, 1, status, scanned, protected, center, edits,
              66, 2148, 4224, kind, index, 0, 0)
    return struct.pack("<14Q", *header) + total.to_bytes(528, "little")


def reference_certificate(image, certificate_bytes=640, work_bytes=8192):
    """Independent qualification oracle; no limb implementation or model calls."""
    if type(image) is not bytes or type(certificate_bytes) is not int or type(work_bytes) is not int:
        raise ValueError("exact qualification types")
    if not 0 <= certificate_bytes <= 640 or not 0 <= work_bytes <= 8192:
        raise ValueError("qualification extent bound")
    unchanged = b"\xa5" * certificate_bytes
    if len(image) != INPUT_BYTES or certificate_bytes != 640 or work_bytes != 8192:
        return 1, unchanged
    if struct.unpack_from("<8Q", image) != HEADER:
        return 2, unchanged
    p = struct.unpack_from("<196Q", image, PARENT_BASE)
    x = struct.unpack_from("<196Q", image, CANDIDATE_BASE)
    center = struct.unpack_from("<49Q", image, CENTER_BASE)
    protected = 0
    for i, (before, after) in enumerate(zip(p, x)):
        if before & EXP_MASK == EXP_MASK or after & EXP_MASK == EXP_MASK:
            return 3, certificate(3, i, protected, 0, 0, 1, i)
        if i not in EDITABLE:
            if before != after:
                return 4, certificate(4, i, protected, 0, 0, 2, i)
            protected += 1
    if protected != 147:
        raise ValueError("closed196/49 protection inventory")
    for i, word in enumerate(center):
        if word & EXP_MASK == EXP_MASK:
            return 3, certificate(3, 196, 147, i, 0, 3, i)
    total = sum((units(x[index]) - units(center[i])) ** 2
                for i, index in enumerate(EDIT_INDICES))
    if total >= 1 << 4204:
        raise ValueError("49-term finite-F64 bound")
    if total <= THRESHOLD:
        return 0, certificate(0, 196, 147, 49, 49, total=total)
    high = ((total ^ THRESHOLD).bit_length() - 1) // 16
    return 6, certificate(6, 196, 147, 49, 49, 7, high, total)


def qualification_cases(parent_body, repaired_body):
    """Exactly13 proposed cases; called only by the later approved carrier."""
    if RADIUS_DENOMINATOR != 1 << 74:
        raise ValueError("original exact rational radius")
    # radius is in [1/2,1). M/2^53 is the lower adjacent finite binary64.
    # M^2 <= p*2^32 < (M+1)^2, with strict lower inequality here.
    m = isqrt(RADIUS_NUMERATOR << 32)
    if not (1 << 52) <= m < (1 << 53) or m*m == RADIUS_NUMERATOR << 32:
        raise ValueError("fixed adjacent threshold fixture")
    lower = (1022 << 52) | (m - (1 << 52))
    cases = []
    def add(name, values=None, centers=None, mutations=(), image=None):
        if image is None:
            p, x = [0] * 196, [0] * 196
            values = [0] * 49 if values is None else values
            centers = [0] * 49 if centers is None else centers
            if len(values) != 49 or len(centers) != 49:
                raise ValueError("49-element fixed fixture")
            for i, w in zip(EDIT_INDICES, values):
                x[i] = w
            for i, w in mutations:
                x[i] = w
            image = pack_fixture_image(struct.pack("<196Q", *p), struct.pack("<196Q", *x),
                                       struct.pack("<49Q", *centers))
        status, cert = reference_certificate(image)
        cases.append({"name": name, "image": image, "certificate_bytes": 640,
                      "work_bytes": 8192, "expected_status": status,
                      "expected_certificate": cert})

    values = [(i << 1) | 1 | ((i & 1) << 63) for i in range(49)]
    values[0], values[48] = 1 << 63, 0
    centers = [i | (((i + 1) & 1) << 63) for i in range(49)]
    add("all49_scatter_signed_zero_subnormal", values, centers)
    add("protected_last_Q_weight143", mutations=((143, 1 << 63),))
    add("protected_first_Q_bias192", mutations=((192, 1),))
    add("protected_last_Q_bias194", mutations=((194, 1),))
    add("candidate_nonfinite_final195", values=[0] * 48 + [0x7FF0000000000000])
    add("center_nonfinite_final48", centers=[0] * 48 + [0x7FF8000000000001])
    largest = 0x7FEFFFFFFFFFFFFF
    add("maximum_finite_opposite_all49", [largest] * 49, [largest | (1 << 63)] * 49)
    add("original_radius_lower_neighbor", [lower] + [0] * 48)
    add("original_radius_upper_neighbor", [lower + 1] + [0] * 48)
    zero = pack_fixture_image(bytes(1568), bytes(1568), bytes(392))
    wrong = bytearray(zero)
    struct.pack_into("<Q", wrong, 0, int.from_bytes(b"HPQ147V1", "little"))
    add("reject_old_Q147_profile_magic", image=bytes(wrong))
    add("new3592_input_extent_minus_one", image=zero[:-1])
    add("actual_original_parent196",
        image=pack_actual_image(parent_body, parent_body, endpoint="original_parent"))
    add("actual_repaired_B49_196",
        image=pack_actual_image(parent_body, repaired_body, endpoint="repaired_b49"))
    if len(cases) != 13:
        raise ValueError("fixed delta-only qualification count")
    return cases

