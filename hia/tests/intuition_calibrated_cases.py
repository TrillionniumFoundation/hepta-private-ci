"""Deterministic input families; expected numeric replies come only from Rust."""
import itertools
import random
import struct

ONE = 1 << 32
MASK = (1 << 64) - 1
MIN_I64 = -(1 << 63)
MAX_I64 = (1 << 63) - 1


def make(rows, *, minimum=ONE // 2, maximum=ONE // 4, risk=0, routing=0,
         mode=0, stream=0, draw=0, abstain=0):
    words = [1, len(rows), minimum, maximum, risk, routing, mode, stream, draw, abstain]
    for legal, veto, utility, confidence, ood, probability in rows:
        words += [legal, veto, utility & MASK, confidence, ood, probability]
    return tuple(words)


def request(words):
    return struct.pack(f'<{len(words)}Q', *words)


def reply_size(words):
    return 64 + 8 * words[1]


def cases():
    rows, labels, precedence = [], [], []

    def add(family, candidates, **options):
        words = make(candidates, **options)
        labels.append(f'{family}/{len(rows)}')
        rows.append(words)
        return len(rows) - 1

    def rule(name, candidates, header, **options):
        index = add('precedence', candidates, **options)
        precedence.append({'label': name, 'case': index, 'expected_header': header})
        return index

    utilities = [MIN_I64, -1, 0, 1, MAX_I64]
    for (a, b), (ca, cb), (risk, routing) in itertools.product(
            itertools.product(utilities, repeat=2),
            itertools.product([ONE // 2, ONE], repeat=2),
            itertools.product(range(3), range(2))):
        add('signed-ties', [(1, 0, a, ca, 0, 0), (1, 0, b, cb, 0, 0)],
            risk=risk, routing=routing)

    states = [(0, 0, ONE, 0), (1, 1, ONE, 0), (1, 0, ONE, ONE),
              (1, 0, 0, 0), (1, 0, ONE, 0)]
    for (a, b), (risk, routing), mode in itertools.product(
            itertools.product(states, repeat=2),
            itertools.product(range(3), range(2)), range(2)):
        candidates = [(x[0], x[1], i, x[2], x[3], 0) for i, x in enumerate((a, b))]
        eligible = [i for i, r in enumerate(candidates)
                    if r[0] and not r[1] and r[3] >= ONE // 2 and r[4] <= ONE // 4]
        abstain = ONE
        if eligible:
            i = eligible[0]
            candidates[i] = (*candidates[i][:5], ONE)
            abstain = 0
        add('routing-masks', candidates, risk=risk, routing=routing, mode=mode,
            stream=1, abstain=abstain)

    for count in (1, 2, 127, 128):
        for winner in sorted({0, count // 2, count - 1}):
            candidates = [(1, 0, MAX_I64 if i == winner else MIN_I64, ONE, 0, 0)
                          for i in range(count)]
            add('max-count', candidates)
        add('wide-probability-total', [(1, 0, 0, ONE, 0, ONE)] * count,
            mode=1, stream=1, abstain=ONE)
        for bad in sorted({0, count // 2, count - 1}):
            candidates = [(1, 0, 0, ONE, 0, 0) for _ in range(count)]
            candidates[bad] = (0, 0, 0, ONE, 0, ONE)
            rule(f'exact-ineligible-index-{count}-{bad}', candidates,
                 [1, 5, 3, 0, bad, count, 0, 0], mode=1, stream=1)

    for draw in (0, 1, ONE - 2, ONE - 1):
        add('cdf-boundary', [(1, 0, -i, ONE, 0, p) for i, p in enumerate([0, 1, ONE - 2, 1])],
            mode=1, stream=1, draw=draw)
    for probabilities in [(0, 1, ONE - 1), (1, ONE - 2, 1),
                          (ONE // 2, 0, 0), (0, 0, 0)]:
        for draw in [0, 1, ONE // 2, ONE - 2, ONE - 1, ONE]:
            add('cdf-abstention', [(1, 0, -1, ONE, 0, p) for p in probabilities],
                mode=1, stream=1, draw=draw, abstain=ONE - sum(probabilities))

    for stream, draw in itertools.product(range(2), (0, ONE - 1, ONE)):
        for risk, routing in itertools.product(range(3), range(2)):
            add('assignment-before-routing', [(0, 0, 0, ONE, 0, ONE), (1, 0, 0, ONE, 0, ONE)],
                mode=1, stream=stream, draw=draw, risk=risk, routing=routing)
    for stream, draw, abstain in itertools.product(range(2), (0, ONE), (0, ONE)):
        add('deterministic-ignored-header', [(1, 0, -1, ONE, 0, ONE)],
            stream=stream, draw=draw, abstain=abstain)
    for confidence, ood, minimum, maximum in itertools.product(
            [0, ONE // 2 - 1, ONE // 2, ONE // 2 + 1, ONE],
            [0, ONE // 4 - 1, ONE // 4, ONE // 4 + 1, ONE],
            [0, ONE // 2, ONE], [0, ONE // 4, ONE]):
        add('inclusive-thresholds', [(1, 0, MIN_I64, confidence, ood, 0)],
            minimum=minimum, maximum=maximum)

    rng = random.Random(782519)
    for trial in range(700):
        count = rng.choice([1, 2, 3, 16, 127, 128])
        candidates = []
        for _ in range(count):
            candidates.append((rng.randrange(2), rng.randrange(2),
                               rng.choice(utilities + [rng.randrange(MIN_I64, 1 << 63)]),
                               rng.choice([0, ONE // 2 - 1, ONE // 2, ONE // 2 + 1, ONE]),
                               rng.choice([0, ONE // 4 - 1, ONE // 4, ONE // 4 + 1, ONE]),
                               rng.choice([0, 1, ONE // 2, ONE])))
        mode = rng.randrange(2)
        abstain = rng.choice([0, 1, ONE // 2, ONE])
        if trial % 2 == 0:
            eligible = [i for i, r in enumerate(candidates)
                        if r[0] and not r[1] and r[3] >= ONE // 2 and r[4] <= ONE // 4]
            probabilities = [0] * count
            remaining = ONE
            for i in eligible:
                probabilities[i] = rng.randrange(remaining + 1)
                remaining -= probabilities[i]
            candidates = [(*r[:5], probabilities[i]) for i, r in enumerate(candidates)]
            abstain = remaining
        add('generated', candidates, mode=mode, stream=rng.randrange(2),
            draw=rng.choice([0, ONE - 1, ONE, rng.randrange(ONE)]),
            abstain=abstain, risk=rng.randrange(3), routing=rng.randrange(2))

    valid = rule('inclusive-confidence-ood', [(1, 0, 0, ONE // 2, ONE // 4, 0)],
                 [1, 0, 0, 0, 0, 1, 0, 0])
    rule('canonical-first-exact-tie', [(1, 0, MAX_I64, ONE, 0, 0)] * 2,
         [1, 0, 0, 0, 0, 2, 0, 0])
    rule('signed-minimum-loses-to-maximum', [(1, 0, MIN_I64, ONE, 0, 0), (1, 0, MAX_I64, ONE, 0, 0)],
         [1, 0, 0, 0, 1, 2, 0, 0])
    rule('stream-before-draw-ineligible-mass-and-risk', [(0, 0, 0, ONE, 0, ONE)],
         [1, 1, 3, 0, MASK, 1, 0, 0], mode=1, draw=ONE, risk=2, routing=1)
    rule('draw-before-ineligible-mass-and-risk', [(0, 0, 0, ONE, 0, ONE)],
         [1, 2, 3, 0, MASK, 1, 0, 0], mode=1, stream=1, draw=ONE, risk=2)
    rule('first-ineligible-before-mass-and-risk', [(0, 0, 0, ONE, 0, ONE)] * 2,
         [1, 5, 3, 0, 0, 2, 0, 0], mode=1, stream=1, risk=2, routing=1)
    rule('mass-before-risk', [(1, 0, 0, ONE, 0, 0)],
         [1, 3, 3, 0, MASK, 1, 0, 0], mode=1, stream=1, risk=2)
    rule('risk-before-no-legal', [(0, 0, 0, ONE, 0, 0)],
         [1, 0, 1, 1, MASK, 1, 0, ONE], risk=2)
    rule('routing-before-no-legal', [(0, 0, 0, ONE, 0, 0)],
         [1, 0, 1, 1, MASK, 1, 0, ONE], routing=1)
    rule('no-legal-abstains', [(0, 0, 0, ONE, 0, 0)],
         [1, 0, 2, 1, MASK, 1, ONE, 0])
    rule('ood-before-low-confidence', [(1, 0, 0, 0, ONE, 0), (1, 0, 0, 0, 0, 0)],
         [1, 0, 1, 2, MASK, 2, 0, ONE])
    rule('low-confidence-slow', [(1, 0, 0, 0, 0, 0)],
         [1, 0, 1, 3, MASK, 1, 0, ONE])
    rule('draw-at-cumulative-boundary', [(1, 0, 0, ONE, 0, 1), (1, 0, 0, ONE, 0, ONE - 1)],
         [1, 0, 0, 0, 1, 2, 0, 0], mode=1, stream=1, draw=1)
    rule('counter-abstention-retains-distribution', [(1, 0, 0, ONE, 0, ONE // 2)],
         [1, 0, 2, 2, MASK, 1, ONE // 2, 0], mode=1, stream=1,
         draw=ONE - 1, abstain=ONE // 2)
    return rows, labels, precedence, valid


def malformed(valid):
    raw = request(valid)
    for length in range(len(raw)):
        yield f'truncated/{length}', raw[:length]
    for word, value in [(0, 0), (0, 2), (0, MASK), (1, 0), (1, 129), (1, MASK),
                        (2, ONE + 1), (3, ONE + 1), (4, 3), (5, 2), (6, 2),
                        (7, 2), (8, ONE + 1), (9, ONE + 1), (10, 2), (11, 2),
                        (13, ONE + 1), (14, ONE + 1), (15, ONE + 1)]:
        changed = bytearray(raw)
        struct.pack_into('<Q', changed, word * 8, value)
        yield f'word/{word}-{value}', bytes(changed)
    for suffix in [b'\0', b'\0' * 8, b'\xff' * 48]:
        yield f'trailing/{len(suffix)}', raw + suffix
    longest = request(make([(1, 0, MIN_I64, ONE, 0, 0)] * 128))
    for length in [79, 80, 127, len(longest) - 8, len(longest) - 1]:
        yield f'count128-truncated/{length}', longest[:length]
    yield 'maximum-input-plus-one', longest + b'\0'
    for row in [0, 127]:
        for field in [0, 1, 3, 4, 5]:
            changed = bytearray(longest)
            struct.pack_into('<Q', changed, (10 + 6 * row + field) * 8, MASK)
            yield f'count128-field/{row}-{field}', bytes(changed)
