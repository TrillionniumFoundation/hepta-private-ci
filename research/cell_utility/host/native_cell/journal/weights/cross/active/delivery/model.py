"""Count-table class and a universal integer construction for vote majorities."""
from collections import Counter
from functools import lru_cache
from itertools import product
import struct

from ..tree import answer
from ....codec import HEADER


def direct(hypothesis):
    mask, b, rule = hypothesis
    toggles = {"any": (0, 1, 1, 1), "one": (0, 1, 0, 0), "parity": (0, 1, 0, 1)}
    return mask, tuple(b ^ flag for flag in toggles[rule])


def order(row):
    mask, table = row
    return sum(u != v for u, v in zip(table, table[1:])), mask, table


def lookup(row, x):
    mask, table = row
    return table[(mask & x).bit_count()]


@lru_cache(maxsize=2)
def all_tables(n):
    return sorted(((mask, t) for mask in range(1 << n) if mask.bit_count() == 3
                   for t in product((0, 1), repeat=4)), key=order)


def counts(candidates, x):
    return sum(answer(c, x) for c in candidates)


def bit(candidates, x):
    return int(2*counts(candidates, x) > len(candidates))


def best(rows, observe, inputs, votes, size):
    best_loss = None
    exact = None
    for row in rows:
        if any(lookup(row, x) != b for x, b in observe):
            continue
        charge = 0
        matched = True
        for x in inputs:
            y = lookup(row, x)
            d = votes[x]
            charge += size-d if y else d
            if y != int(2*d > size):
                matched = False
        if best_loss is None or charge < best_loss:
            best_loss = charge
        if matched:
            exact = row
            break
    if best_loss is None:
        raise ValueError("no model fits all teaching responses")
    return best_loss, exact


def encode(rows):
    """Return one C-order HMCELL3. One Q12 tick resolves a tie toward S."""
    if not 1 <= len(rows) <= 120:
        raise ValueError("vote count")
    jumps = Counter()
    bias = -1
    for mask, table in rows:
        if not (0 <= mask < 64 and mask.bit_count() == 3 and len(table) == 4
                and set(table) <= {0, 1}):
            raise ValueError("table")
        bias += 16*(table[0]+table[-1]-1)
        for j in (1, 2, 3):
            jumps[mask, j] += 16*(table[j]-table[j-1])
    cuts = sorted((m, j, a) for (m, j), a in jumps.items() if a) or [(0, 1, 0)]
    width = len(cuts)
    first = [8192*((m >> i) & 1) for i in range(6) for m, _, _ in cuts]
    first.extend(4096*(1-2*j) for _, j, _ in cuts)
    params = first+[a for _, _, a in cuts]+[bias]
    if not 1 <= width <= 60 or len(params) != 8*width+1:
        raise ValueError("hidden width")
    return HEADER.pack(b"HMCELL3\0", 1, 6, width, 1, 4096, len(params))+struct.pack(
        f"<{len(params)}h", *params)


def parse(raw):
    magic, version, inputs, width, bits, scale, count = HEADER.unpack_from(raw)
    if ((magic, version, inputs, bits, scale) != (b"HMCELL3\0", 1, 6, 1, 4096)
            or not 1 <= width <= 60 or count != 8*width+1 or len(raw) != 24+2*count):
        raise ValueError("layout")
    return width, struct.unpack_from(f"<{count}h", raw, 24)


def forward(raw, x):
    width, weights = parse(raw)
    acc = weights[-1]*4096
    for j in range(width):
        z = weights[6*width+j]+sum(weights[i*width+j] for i in range(6) if x & (1 << i))
        acc += max(-4096, min(z, 4096))*weights[7*width+j]
    return acc


def choose(n, candidates, path, targets, *, audit=False):
    """Only candidates, public inputs and completed teaching enter the compiler."""
    records = sorted(map(direct, candidates), key=order)
    votes = {x: counts(candidates, x) for x in targets}
    count = len(records)
    loss = sum(min(d, count-d) for d in votes.values())
    representative, same = best(records, path, targets, votes, count)
    if same is not None and not audit:
        return encode([same]), "representative"
    table_loss, other = best(all_tables(n), path, targets, votes, count)
    if same is not None:
        kind, raw = "representative", encode([same])
    elif other is not None:
        kind, raw = "table", encode([other])
    else:
        kind, raw = "sum", encode(records)
    if not audit:
        return raw, kind
    full = encode(records)
    space = range(1 << n)
    all_votes = {x: counts(candidates, x) for x in space}
    full_rep = best(records, (), space, all_votes, count)[1]
    full_table = best(all_tables(n), (), space, all_votes, count)[1]
    if any(forward(full, x) != 4096*(16*(2*d-count)-1) for x, d in all_votes.items()):
        raise ValueError("integer expansion")
    scope = set(targets).union(dict(path))
    if any(int(forward(raw, x) >= 0) != int(2*all_votes[x] > count) for x in scope):
        raise ValueError("compiled target")
    if any(all_votes[x] != count*b for x, b in path):
        raise ValueError("inconsistent support")
    if not loss <= table_loss <= representative:
        raise ValueError("risk bounds")
    stats = dict(rep=same is not None, table=other is not None,
                 rep_free=representative == loss, table_free=table_loss == loss,
                 full_rep=full_rep is not None, full_table=full_table is not None,
                 same_full=all(int(forward(raw, x) >= 0) == int(2*d > count)
                               for x, d in all_votes.items()))
    return raw, kind, stats, dict(errors=loss, table_errors=table_loss,
                                  rep_errors=representative, sum_bytes=len(full))
