from itertools import product
import random
from ..direct_flight.simulator import check
from ..direct_flight_stream.state import merge
from ..direct_flight_credit.replay import update
from .codec import combine, exchange, packet, read, indices, MAX


def apply(base, mask):
    return update(base, {0: mask}) if mask else base


def exhaustive():
    pairs = active_clear = nonmonotone = distinct_partial = 0
    for base, truth in product(range(8), repeat=2):
        alphabet = [x for x in range(8) if x | truth == truth]+[8 | truth]
        for x, y in product(alphabet, repeat=2):
            facts = merge([{0: v} for v in (x, y) if v])
            expected = update(base, facts)
            local = [apply(base, v) for v in (x, y)]+[base]*6
            deltas = tuple(v ^ base for v in local)
            a, d, *patches = combine(base, deltas)
            check(a == expected == base ^ d, "common truth")
            check(all(v ^ p == a for v, p in zip(local, patches, strict=True)), "install")
            check(facts.get(0, 0) in alphabet, "closed")
            pairs += 1
            active_clear += bool(base & ~a)
            nonmonotone += bool(base & ~a) and bool(a & ~base)
            distinct_partial += 0 < x < 8 and 0 < y < 8 and x != y
    codec = 0
    for k in range(128):
        for v in range(1, 8):
            w = v << (3*k)
            check(read(1, packet(1, w)) == w, "position")
            codec += 1
    for n in range(129):
        w = (8**n-1)
        check(indices(w).bit_count() == n, "population")
        frame = packet(576, w)
        check(len(frame) == 3+min(48, (10*n+7)//8) and read(576, frame) == w, "all counts")
    return dict(pairs=pairs, active_clear=active_clear, nonmonotone=nonmonotone,
                distinct_partial=distinct_partial, positions=codec, lengths=129)


def fixtures():
    yield 0, (0,)*8
    yield MAX, (MAX,)*8
    for i, k in product(range(8), range(384)):
        yield (MAX if k % 2 else 0), tuple((1 << k) if i == j else 0 for j in range(8))
    rng = random.Random(181)
    for _ in range(1024):
        yield rng.getrandbits(384), tuple(rng.getrandbits(384) for _ in range(8))


def random_walk():
    rng = random.Random(43)
    base = rng.getrandbits(384)
    sums = [0]*6
    for seq in range(1, 577):
        if (seq-1) % 48 == 0:
            truth = [rng.randrange(8) for _ in range(128)]
            seen = [{} for _ in range(8)]
        local, sent = [], []
        for i in range(8):
            facts, dirty = {}, {}
            for _ in range(rng.choice((0, 1, 3, 9, 36))):
                k = rng.randrange(128)
                v = 8 | truth[k] if rng.randrange(3) == 0 else truth[k] & rng.randrange(8)
                if v:
                    facts[k] = v | facts.get(k, 0)
            for k, v in facts.items():
                new = seen[i].get(k, 0) | v
                if new != seen[i].get(k):
                    dirty[k] = new
                    seen[i][k] = new
            local.append(update(base, facts))
            sent.append(dirty)
        expected = update(base, merge(sent))
        new, lengths = exchange(base, local, list(map(len, sent)), seq, seq % 2)
        check(expected == new, "independent publication")
        sums = [x+y for x, y in zip(sums, lengths, strict=True)]
        base = new
    return dict(batches=576, old_up=sums[0], old_down=sums[1], filtered_up=sums[2], packed_up=sums[3],
                packed_down=sums[4], individual_down=sums[5])
