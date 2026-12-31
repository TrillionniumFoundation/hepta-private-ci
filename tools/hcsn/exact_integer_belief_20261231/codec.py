"""EIC1/EIS1 CPU integer specification; no normalization or limb truncation."""
import struct

D = 1 << 16
U32_MAX = (1 << 32)-1
MAX_K = 64
MIN_LIMBS = 2
MAX_LIMBS = 1023
MAX_ENVELOPE = 16+16*MAX_K*MAX_LIMBS


def dimensions(k, limbs):
    return type(k) is int and type(limbs) is int and 1 <= k <= MAX_K and MIN_LIMBS <= limbs <= MAX_LIMBS


def encode_config(probabilities, hazards, limbs):
    probabilities, hazards = tuple(probabilities), tuple(hazards)
    if (not dimensions(len(probabilities), limbs) or len(hazards) != len(probabilities)
            or any(type(p) is not int or not 0 < p < D for p in probabilities)
            or any(type(h) is not int or not 0 <= h <= D//2 for h in hazards)):
        raise ValueError("canonical interior symmetric Q16 configuration required")
    words = [x for pair in zip(probabilities, hazards) for x in pair]
    return b"EIC1"+struct.pack("<II", len(probabilities), limbs)+struct.pack("<"+"I"*len(words), *words)


def decode_config(raw):
    if type(raw) is not bytes or len(raw) < 12 or raw[:4] != b"EIC1":
        raise ValueError("EIC1 header required")
    k, limbs = struct.unpack_from("<II", raw, 4)
    if not dimensions(k, limbs) or len(raw) != 12+8*k:
        raise ValueError("exact bounded EIC1 extent required")
    pairs = struct.unpack_from("<"+"I"*(2*k), raw, 12)
    return k, limbs, tuple(pairs[::2]), tuple(pairs[1::2])


def encode_payload(masses, k, limbs, cursor):
    masses = tuple(masses)
    if (not dimensions(k, limbs) or len(masses) != 2*k or type(cursor) is not int
            or not 0 <= cursor <= U32_MAX or any(type(x) is not int or x < 0
            or x.bit_length() > 32*limbs for x in masses)):
        raise ValueError("bounded nonnegative exact integer state required")
    return b"EIS1"+struct.pack("<III", k, limbs, cursor)+b"".join(x.to_bytes(4*limbs, "little") for x in masses)


def decode_payload(raw):
    if type(raw) is not bytes or len(raw) < 16 or raw[:4] != b"EIS1":
        raise ValueError("EIS1 header required")
    k, limbs, cursor = struct.unpack_from("<III", raw, 4)
    if not dimensions(k, limbs) or len(raw) != 16+8*k*limbs:
        raise ValueError("exact bounded EIS1 extent required")
    masses = tuple(int.from_bytes(raw[16+i*4*limbs:16+(i+1)*4*limbs], "little") for i in range(2*k))
    return k, limbs, cursor, masses


def envelope(payload, scratch=None):
    k, limbs, _, _ = decode_payload(payload)
    size = 8*k*limbs
    scratch = b"\xa5"*size if scratch is None else scratch
    if type(scratch) is not bytes or len(scratch) != size:
        raise ValueError("exact immutable scratch extent required")
    return payload+scratch


def reference_step(config, before, observation):
    """Return (status, complete envelope), preserving every byte on rejection.

    observation is the raw ABI bit, zero for minus and one for plus. This
    independent Python specification uses unbounded integer multiplication;
    the separate HIA implementation uses bounded little-endian u32 limbs.
    """
    if type(before) is not bytes or type(observation) is not int or observation not in (0, 1):
        return 10, before
    try:
        k, limbs, probabilities, hazards = decode_config(config)
        if len(before) != 16+16*k*limbs:
            return 10, before
        pk, pl, cursor, masses = decode_payload(before[:16+8*k*limbs])
        if (pk, pl) != (k, limbs):
            return 10, before
    except (ValueError, struct.error):
        return 10, before
    if cursor == U32_MAX:
        return 14, before
    if any(not 0 < p < D or not 0 <= h <= D//2 for p, h in zip(probabilities, hazards)):
        return 11, before
    for value in masses:
        if value >> (32*(limbs-1)):
            return 13, before
        if value == 0:
            return 12, before
    updated = []
    for p, h, a, b in zip(probabilities, hazards, masses[::2], masses[1::2]):
        eplus, eminus = (p, D-p) if observation else (D-p, p)
        if cursor:
            a, b = (D-h)*a+h*b, h*a+(D-h)*b
        updated.extend((eplus*a, eminus*b))
    if any(value <= 0 or value.bit_length() > 32*limbs for value in updated):
        raise ArithmeticError("integer specification violated admitted capacity proof")
    payload = encode_payload(updated, k, limbs, cursor+1)
    return 0, payload+payload[16:]
