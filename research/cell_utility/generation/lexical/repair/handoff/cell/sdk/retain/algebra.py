"""Consensus as equality of eight-bit affine literals. No task inputs."""
from .......data import require


def literal(j):
    require(0 <= j < 18, "literal index")
    if j < 2:
        return 0, j
    return 1 << ((j-2) % 8), int(j >= 10)


def equations(live):
    """Use one base per output. The rest of its pair equalities are redundant."""
    rows = set()
    for candidates in live:
        row = [literal(j) for j, ok in enumerate(candidates) if ok]
        require(bool(row), "at least one consistent expression")
        m, b = row[0]
        rows.update((m ^ n, b ^ c) for n, c in row[1:])
    return sorted(rows)


def rank(rows):
    """Independent rows of the coefficients. Inconsistent training is an error."""
    pivots = {}
    for m, b in rows:
        while m and m.bit_length() in pivots:
            x, y = pivots[m.bit_length()]
            m, b = m ^ x, b ^ y
        if m:
            pivots[m.bit_length()] = (m, b)
        else:
            require(not b, "consistent training inputs")
    return len(pivots)


def residual(rows, value):
    return sum((((m & value).bit_count() & 1) ^ b) << i
               for i, (m, b) in enumerate(rows))


def change(rows, delta):
    return sum(((m & delta).bit_count() & 1) << i for i, (m, _) in enumerate(rows))


def crossing(rows, first, current):
    earlier = residual(rows, first)
    offset = change(rows, first ^ current)
    require(earlier ^ offset == residual(rows, current), "binary affine difference")
    return ("both" if not offset else "loss") if not earlier else (
            "gain" if earlier == offset else "neither")
