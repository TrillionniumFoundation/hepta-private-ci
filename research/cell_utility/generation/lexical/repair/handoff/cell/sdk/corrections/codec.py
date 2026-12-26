"""Task-local colex ranks over disagreements. n comes from the established directory."""
from math import comb


def width(cardinality):
    return (cardinality-1).bit_length()


def accumulate(digits, base):
    x = 0
    for y in digits:
        assert 0 <= y < base
        x = base*x+y
    return x


def reverse(x, n, base):
    out = [0]*n
    for i in reversed(range(n)):
        x, out[i] = divmod(x, base)
    assert x == 0
    return out


def bag(positions):
    return sum(comb(value, j) for j, value in enumerate(positions, 1))


def unbag(code, n, m):
    assert 0 <= m <= n and 0 <= code < comb(n, m)
    selected = []
    for i in reversed(range(n)):
        if not m:
            break
        before = comb(i, m)
        if code >= before:
            selected.append(i)
            code -= before
            m -= 1
    assert code == m == 0
    return tuple(reversed(selected))


def pack(labels, predicted, direct=False):
    n = len(labels)
    places = tuple(i for i, (y, p) in enumerate(zip(labels, predicted, strict=True)) if y != p)
    m = len(places)
    raw = 1+width(7**n)
    tail = width(comb(n, m)*6**m)
    sparse = 1+n.bit_length()+tail
    if direct or raw <= sparse:
        tag = 1
        bits = raw
        code = (1 << (raw-1)) | accumulate(labels, 7)
    else:
        tag = 0
        bits = sparse
        digits = (labels[i]-int(labels[i] > predicted[i]) for i in places)
        code = (m << tail)+bag(places)*6**m+accumulate(digits, 6)
    pad = (-bits) % 8
    return (code << pad).to_bytes((bits+pad)//8, 'big'), dict(direct=tag, bits=bits, ceiling=raw, pad=pad)


def instructions(packet, n):
    """Each returned number is absolute (direct) or a digit skipping the prediction, -1 means match."""
    code = int.from_bytes(packet, 'big')
    remain = 8*len(packet)

    def read(k):
        nonlocal code, remain
        remain -= k
        assert remain >= 0
        prefix, code = divmod(code, 1 << remain)
        return prefix

    if read(1):
        steps = [v+6 for v in reverse(read(width(7**n)), n, 7)]
    else:
        m = read(n.bit_length())
        assert m <= n
        pos, d = divmod(read(width(comb(n, m)*6**m)), 6**m)
        steps = [-1]*n
        for i, v in zip(unbag(pos, n, m), reverse(d, m, 6), strict=True):
            steps[i] = v
    assert remain < 8 and code == 0
    return steps


def restore(op, prediction):
    if op < 0:
        return prediction
    if op >= 6:
        return op-6
    return op+int(op >= prediction)
