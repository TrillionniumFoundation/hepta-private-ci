"""Exact lexicographic grammar and receipts with computed totals."""
from functools import lru_cache

from stream_owner import require
from ..inventory.codec import SERIAL, bare, counts, unpack


@lru_cache(maxsize=2)
def grammar(m):
    require(1 <= m <= 15, "catalog")

    def amount(k, groups, run):
        # If no suffix can reach the group limit, only the current run length matters.
        return size(k, 0 if k+groups <= 64 else groups, run)

    @lru_cache(maxsize=100000)
    def size(k, groups, run):
        if k == 0:
            return 1
        a, b, c = blocks(k, groups, run)
        return a+m*(b+c)

    def blocks(k, groups, run):
        return (amount(k-1, 0, 0),
                amount(k-1, groups+1, 1) if groups < 64 else 0,
                amount(k-1, groups, run+1) if 0 < run < 16 else 0)

    return amount, blocks


def ordinal(m, n, *, answer=None, wire=None):
    require(n > 0 and ((answer is None) != (wire is None)), "shape")
    if answer is not None:
        require(len(answer) == n and answer[-1] == 0, "terminal")
    size, blocks = grammar(m)
    bound = size(n-1, 0, 0)
    width = ((bound-1).bit_length()+7)//8
    rank = groups = run = 0
    output = []
    if wire is not None:
        rank = int.from_bytes(wire, "big")
        require(len(wire) == width and rank < bound, "noncanonical")
    for i in range(n-1):
        a, b, c = blocks(n-1-i, groups, run)
        if wire is None:
            x = answer[i]
            require(0 <= x <= 2*m, "alphabet")
        elif rank < a:
            x = 0
        elif rank < a+b*m:
            x = 1+(rank-a)//b
        else:
            require(c > 0, "invalid extension")
            x = m+1+(rank-a-b*m)//c
        if x == 0:
            delta = groups = run = 0
        elif x <= m:
            require(b > 0, "too many groups")
            delta = a+b*(x-1)
            groups += 1
            run = 1
        else:
            require(c > 0, "invalid continuation")
            delta = a+b*m+c*(x-m-1)
            run += 1
        rank += delta if wire is None else -delta
        output.append(x)
    if wire is None:
        require(rank < bound, "bad rank")
        return rank.to_bytes(width, "big")
    require(rank == 0, "terminal state")
    return (*output, 0)


def recover(mode, body, n, m):
    require(mode in ("U", "J"), "format")
    return unpack(body, n, m) if mode == "U" else ordinal(m, n, wire=body)


def receipt(mode, xs, m, seq, retry):
    inventory = counts(xs, m)
    body = bare(xs, m) if mode == "U" else ordinal(m, len(xs), answer=xs)
    decoded = recover(mode, body, len(xs), m)
    require(xs == decoded and counts(decoded, m) == inventory, "incorrect totals")
    return SERIAL.pack(2*seq+int(retry))+body


def verify(mode, data, xs, m, seq, retry):
    require(data[:2] == SERIAL.pack(2*seq+int(retry)), "cursor")
    got = recover(mode, data[2:], len(xs), m)
    row = [got.count(j)+got.count(j+m) for j in range(1, m+1)]
    parallel = sum(0 < x <= m and y > m for x, y in zip(got, got[1:]))
    require(got == xs and (*row, parallel, got.count(0)) == counts(xs, m), "method inventory")
