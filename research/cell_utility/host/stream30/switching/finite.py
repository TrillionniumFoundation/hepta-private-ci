"""Exhaustive finite populations. Only hypothetical methods, no service or clock."""
from itertools import product, permutations
import json
from .policy import Gate
from ..shift.rule import Rule


ACTIVE = "RQKAP"


def score(blocks):
    # Relabel each entry's origin independently. Only equality and modular differences matter.
    rules = [Rule(m) if m in "RQ" else Gate(m) for m in ACTIVE]
    for entry in range(6):
        for rule in rules:
            assert rule.read(entry, ()) is None
            rule.confirmed(entry, entry, ())
    for offsets in blocks:
        assert len(offsets) == 6
        right, wrong = [0]*5, [0]*5
        for entry, delta in enumerate(offsets):
            answers = [r.read(entry, ()) for r in rules]
            truth = (entry+delta) % 6
            for i, (rule, value) in enumerate(zip(rules, answers, strict=True)):
                right[i] += value == truth
                wrong[i] += value is not None and value != truth
                rule.confirmed(entry, truth, ())
    return right, wrong  # Only the last block is scored.


def census(rows):
    count = 0
    hits, misses = [0]*5, [0]*5
    limits = {a+b: [7, -7] for a in "KAP" for b in "RQ"}
    for blocks in rows:
        h, m = score(blocks)
        count += 1
        for i in range(5):
            hits[i] += h[i]
            misses[i] += m[i]
        for (a, b), box in limits.items():
            d = h[ACTIVE.index(a)]-h[ACTIVE.index(b)]
            box[:] = min(box[0], d), max(box[1], d)
    return dict(count=count, ranges=limits, results={
        k: [h, m, 6*count-h-m] for k, h, m in zip(ACTIVE, hits, misses, strict=True)})


def exact():
    common = [(d,)*6 for d in range(6)]
    mixed = list(permutations(range(6)))
    out = dict(common=census((r,) for r in common),
               separate=census((r,) for r in product(range(6), repeat=6)),
               stable=census([((0,)*6,)]),
               lose=census(product(common, mixed)),
               recover=census(product(mixed, common)))
    for name, (ok, wrong, skip) in out["separate"]["results"].items():
        assert ok*5 == wrong and ok+wrong+skip == 6**7
        if name == "P":
            assert ok+wrong == sum(6**(7-j) for j in range(1, 6))
        else:
            assert skip == 0
    assert out["common"]["results"]["K"] == [31, 5, 0]
    assert out["common"]["results"]["A"] == [26, 10, 0]
    assert out["common"]["results"]["P"] == [30, 0, 6]
    return out


if __name__ == "__main__":
    print(json.dumps(exact(), sort_keys=True))
