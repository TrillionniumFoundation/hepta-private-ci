"""Exact combinatorial position rank, base-seven nonzero changes."""
from bisect import bisect_right
from math import comb

from ..direct_flight.simulator import check
from ..direct_flight_delta.codec import HEAD, indices

POSITIONS = tuple(tuple(comb(x, n) for x in range(129)) for n in range(129))
VALUES = tuple(7**n for n in range(129))
TOTAL = tuple(POSITIONS[n][128]*VALUES[n] for n in range(129))


def codebook():
    spare = 256-len(TOTAL)
    tags, options = [], []
    for n, size in enumerate(TOTAL):
        width = ((size-1).bit_length()+7)//8
        count = 1
        if width:
            need = ((size-1) >> (8*(width-1)))+1
            if need-1 <= spare:
                spare -= need-1
                count = need
                width -= 1
        check(width <= min(48, (10*n+7)//8) and count*256**width >= size, "code capacity")
        options.append((len(tags), width, count))
        tags.extend((n, width, k) for k in range(count))
    check(len(tags) == 256 and spare == 0, "tag budget")
    return tuple(tags), tuple(options)


TAGS, OPTIONS = codebook()


def number(change, positions):
    j = rank = digits = 0
    while positions:
        b = positions & -positions
        shift = b.bit_length()-1
        j += 1
        rank += POSITIONS[j][shift//3]
        digits = digits*7+((change >> shift) & 7)-1
        positions ^= b
    return rank*VALUES[j]+digits


def restore(n, value):
    check(0 <= value < TOTAL[n], "rank")
    rank, digits = divmod(value, VALUES[n])
    end, change = 128, 0
    for j in range(n, 0, -1):
        k = bisect_right(POSITIONS[j], rank, 0, end)-1
        check(j-1 <= k < end, "position")
        rank -= POSITIONS[j][k]
        digits, v = divmod(digits, 7)
        change |= (1+v) << (3*k)
        end = k
    check(rank == digits == 0, "exhaustive inverse")
    return change


def packet(seq, change):
    check(1 <= seq <= 576, "sequence")
    bits = indices(change)
    tag, width, count = OPTIONS[bits.bit_count()]
    if width == 48:
        return HEAD.pack(seq, tag)+change.to_bytes(48, "little")
    index, tail = divmod(number(change, bits), 1 << (8*width))
    check(index < count, "tag selection")
    return HEAD.pack(seq, tag+index)+tail.to_bytes(width, "little")


def read(seq, frame):
    check(len(frame) >= HEAD.size, "frame header")
    got, tag = HEAD.unpack_from(frame)
    n, width, offset = TAGS[tag]
    check(got == seq and 1 <= seq <= 576 and len(frame) == HEAD.size+width, "sequence or size")
    tail = int.from_bytes(frame[HEAD.size:], "little")
    if width == 48:
        check(indices(tail).bit_count() == n, "dense population")
        return tail
    return restore(n, (offset << (8*width))+tail)
