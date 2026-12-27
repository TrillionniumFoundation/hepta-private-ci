"""Independent positions report using weak compositions, multiset ranks, and grouping runs."""
from io import BytesIO
from math import comb
from itertools import accumulate

from stream_owner import require
from ..inventory.codec import SERIAL, bare, check_report, counts, report


def size(bound):
    require(bound >= 1, "nonempty alphabet")
    return ((bound-1).bit_length()+7)//8


def write(rank, bound):
    require(0 <= rank < bound, "index")
    return rank.to_bytes(size(bound), "big")


def take(stream, bound):
    width = size(bound)
    field = stream.read(width)
    rank = int.from_bytes(field, "big")
    require(len(field) == width and rank < bound, "noncanonical field")
    return rank


def composition(row):
    # Separator positions among sum(row) stars, with residual replies in row[-1].
    return sum(comb(v+j, j+1) for j, v in enumerate(accumulate(row[:-1])))


def expand(rank, n, m):
    last = n+m
    row = []
    for j in range(m, 0, -1):
        low, high = j-1, last
        while high-low > 1:
            mid = (high+low)//2
            if comb(mid, j) <= rank:
                low = mid
            else:
                high = mid
        row.append(last-low-1)
        rank -= comb(low, j)
        last = low
    require(not rank, "composition")
    return [last, *reversed(row)]


def orders(hist):
    n, out = 0, 1
    for count in hist:
        n += count
        out *= comb(n, count)
    return out


def permutation(row, total, order=None, rank=0):
    """Row starts with reply count. Count each smaller leading symbol's possible suffixes."""
    decode = order is None
    values = row[:]
    out = []
    for i, length in enumerate(range(sum(row), 0, -1)):
        if decode:
            slot = rank*length//total
            label = next(k for k, x in enumerate(accumulate(values)) if x > slot)
        else:
            label = order[i]
        delta = total*sum(values[:label])//length
        rank += -delta if decode else delta
        total = total*values[label]//length
        values[label] -= 1
        out.append(label)
    require(total == 1 and (not decode or rank == 0), "permutation")
    return out if decode else rank


def groups(order, p, mask=None, stream=None):
    """On each allowed following position one may continue a run. No persistent memo."""
    require(0 <= p <= len(order)//2, "group count")
    if not p:
        return [0]*len(order) if mask is None else b""
    allowed = [i > 0 and x and order[i-1] for i, x in enumerate(order)]
    ways = [None]*(len(order)+1)
    ways[-1] = [[int(j == 0)]*16 for j in range(p+1)]
    for i in reversed(range(len(order))):
        nxt = ways[i+1]
        current = [[nxt[j][0]]*16 for j in range(p+1)]
        if allowed[i]:
            for j in range(p+1):
                if j:
                    current[j][0] += nxt[j-1][1]
                for run in range(1, 15):
                    current[j][run] += nxt[j][run+1]
        ways[i] = current
    bound = ways[0][p][0]
    decoding = mask is None
    rank = take(stream, bound) if decoding else 0
    run = 0
    out = []
    for i, legal in enumerate(allowed):
        skip = ways[i+1][p][0]
        choose = rank >= skip if decoding else mask[i]
        if choose:
            require(legal and run < 15 and (run or p), "continuation")
            rank += -skip if decoding else skip
            p -= int(not run)
            run += 1
        else:
            run = 0
        out.append(int(choose))
    require(not p and (not decoding or not rank), "group rank")
    return out if decoding else write(rank, bound)


def compact(xs, m):
    bare(xs, m)
    k = len(xs)-1
    order = [x-m if x > m else x for x in xs[:-1]]
    row = [order.count(j) for j in range(m+1)]
    p = counts(xs, m)[m]
    base = 1+k//2
    first = write(composition(row)*base+p, comb(k+m, m)*base)
    total = orders(row)
    middle = write(permutation(row, total, order=order), total)
    mask = groups(order, p, mask=[int(x > m) for x in xs[:-1]])
    return first+middle+mask


def positions(data, n, m):
    require(n >= 1 and m >= 1, "shape")
    stream, k = BytesIO(data), n-1
    base = 1+k//2
    rank, p = divmod(take(stream, comb(k+m, m)*base), base)
    row = expand(rank, k, m)
    total = orders(row)
    order = permutation(row, total, rank=take(stream, total))
    mask = groups(order, p, stream=stream)
    require(not stream.read(1), "trailing proof")
    answer = tuple(x+b*m for x, b in zip(order, mask, strict=True))+(0,)
    bare(answer, m)
    check = [answer.count(0)-1]+[answer.count(j)+answer.count(j+m) for j in range(1, m+1)]
    require(check == row and p == sum(0 < x <= m and y > m for x, y in zip(answer, answer[1:])),
            "inventory claim")
    return answer


def receipt(mode, xs, m, seq, retry):
    if mode == "F":
        return report(xs, m, seq, retry)
    return SERIAL.pack(2*seq+int(retry))+compact(xs, m)


def verify(mode, data, xs, m, seq, retry):
    if mode == "F":
        return check_report(data, xs, m, seq, retry)
    require(data[:2] == SERIAL.pack(2*seq+int(retry)), "wrong receipt")
    require(positions(data[2:], len(xs), m) == xs, "position mismatch")
