"""Public prefix invariants and a one-pass sum and mean codec."""
import numpy as np

from ..selector import K, check
from ..scaling.optimize import fit_weights


N = 48
BITS = (4, 6, 8, 16)


def compatible(slot):
    last, parallel, seen, equal = ((slot >> b) & 1 for b in (3, 2, 1, 0))
    return (last or not (parallel or seen)) and (not (last and equal) or seen)


SLOTS = np.array([i for i in range(K) if compatible(i)])
D = len(SLOTS)
INDEX = np.full(K, -1, dtype=int)
INDEX[SLOTS] = np.arange(D)
KEYS = INDEX[[0, 40, 56, 16]]


def narrow(item):
    p, u, b = item
    check(np.array_equal(p, np.rint(p * 65535) / 65535), "expected native uint16 priors")
    check(not (u[INDEX < 0].any() or b[INDEX < 0].any()), "unreachable validation mass")
    return p[SLOTS], u[SLOTS], b[SLOTS]


def quantized(p, bits):
    check(bits in BITS and p.shape == (D,) and ((p >= 0) & (p <= 1)).all(), "prior")
    return np.rint(p * (2**bits - 1)).astype(np.int64)


def bucket(p, groups):
    check(groups in (8, 16), "bucket count")
    votes = p[KEYS[:groups.bit_length()-1]] >= .5
    return int(votes @ (1 << np.arange(len(votes))))


def contribution(p, bits, groups):
    own = bucket(p, groups)
    result = np.zeros((groups, 1 + D), dtype=np.int64)
    result[own, 0], result[own, 1:] = 1, quantized(p, bits)
    return result


def pack(values, width):
    check(width > 0 and len(values) * width % 8 == 0 and
          ((values >= 0) & (values < (1 << width))).all(), "bit range")
    bits = (values[:, None] >> np.arange(width)) & 1
    return np.packbits(bits, bitorder="little").tobytes()


def unpack(raw, width):
    check(width > 0 and len(raw) * 8 % width == 0, "field alignment")
    fields = np.unpackbits(np.frombuffer(raw, dtype=np.uint8), bitorder="little")
    return fields.reshape(-1, width) @ (1 << np.arange(width))


def validate(table, bits, means):
    m = table[:, 0]
    total = m.sum()
    cap = np.minimum(1, m) if means else m
    check(table.shape in ((8, D+1), (16, D+1)) and bits in BITS and
          (table >= 0).all() and 1 <= total <= N and (not means or total == N) and
          (table[:, 1:] <= cap[:, None] * (2**bits - 1)).all(), "invalid counts or slots")


def width(count, bits, means):
    return bits if means else (int(count) * (2**bits - 1)).bit_length()


def serialize(table, bits, means):
    validate(table, bits, means)
    data = [pack(table[:, 0], N.bit_length())]
    for row in table:
        if row[0]:
            data.append(pack(row[1:], width(row[0], bits, means)))
    return b"".join(data)


def deserialize(raw, bits, groups, means):
    check(groups in (8, 16) and bits in BITS, "schema")
    row = np.zeros((groups, D+1), dtype=np.int64)
    pos = N.bit_length() * groups // 8
    check(len(raw) >= pos, "short counts")
    row[:, 0] = unpack(raw[:pos], N.bit_length())
    for part in row:
        if part[0]:
            size = width(part[0], bits, means)
            end = pos + D * size // 8
            check(end <= len(raw), "short row")
            part[1:] = unpack(raw[pos:end], size)
            pos = end
    check(pos == len(raw), "extra row")
    validate(row, bits, means)
    return row


def mean_table(total, bits):
    validate(total, bits, False)
    m = total[:, :1]
    out = total.copy()
    out[:, 1:] = (total[:, 1:] + m // 2) // np.maximum(1, m)
    validate(out, bits, True)
    return out


def peers(p, table, bits):
    mine = contribution(p, bits, len(table))
    count = table[:, 0] - mine[:, 0]
    check((count >= 0).all() and count.sum() == N - 1, "self removal")
    others = table[:, 1:] * table[:, :1] - mine[:, 1:]
    active = count > 0
    count = count[active]
    means = others[active] / ((2**bits - 1) * count[:, None])
    return count, np.clip(means, 0., 1.)


def prediction(local, table, bits):
    return fit_weights(local, *peers(local[0], table, bits))
