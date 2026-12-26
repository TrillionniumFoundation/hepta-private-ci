"""Finite verification on small domains. No inventory access."""
from collections import Counter
from itertools import product

from ..direct_flight.simulator import check, encode
from ..direct_flight_credit.replay import update
from .rule import classify, Marker


def choices(x, p):
    # Own-bit decision and nonempty eligibility suffice for all responses.
    return ((x >> p) & 1, bool(x))


def apply(state, value):
    return update(state, {0: value}) if value else state


def words():
    seen = set()
    for args in product(range(128), range(3), range(8), ("equal", "late")):
        item = Marker(*args)
        n = item.word()
        check(n not in seen and Marker.read(n) == item, "distinct marker")
        seen.add(n)
    check(Marker.read(0) is None and max(seen) < 2**16, "empty marker")
    return len(seen)


def exhaustive():
    counts = Counter()
    for a, p, d in product(range(8), range(3), range(8)):
        disposition = classify("defer", a, p, d)
        counts["triples"] += 1
        if disposition is None:
            continue
        counts[disposition] += 1
        alphabet = [x for x in range(8) if (x | d) == d]+[8 | d]
        for v in ({a, d}):
            for y in alphabet:
                check(apply(v, y) in (a, d), "closure")
                counts["inductive_steps"] += 1
            for q in set(range(3))-{p}:
                check(choices(v, q) == choices(d, q), "distinct later profile")
                counts["observations"] += 1
        # Realize two intervals. x was already queued by the buyer
        # before P. u and v are other cells' reports and y is a later
        # same-key buyer report, shadowed in the suppressed path.
        for x, u, y, v in product(alphabet, repeat=4):
            prior = apply(a, x)
            if not prior or prior & (1 << p):
                continue
            baseline = apply(apply(prior, 8 | d), u)
            candidate = apply(prior, u)
            check(baseline == d and candidate in (a, d), "first sync")
            final0 = apply(apply(baseline, y), v)
            repair = disposition == "late" and candidate != d
            final1 = apply(apply(candidate, 8 | d if repair else 0), v)
            check(final0 == d == final1, "final repair")
            counts["two_intervals"] += 1
            counts["repairs"] += repair
            counts["overnight_without_repair"] += apply(candidate, v) != d
    return dict(counts, distinct_markers=words())


def counterexamples():
    # d=3 is truthful. p=1 has just been served. No other cell helps.
    a, p, d = 1, 1, 3
    check(classify("defer", a, p, d) == "late", "setup")
    check(choices(a, p) != choices(d, p), "same-day repeated or next-day query")
    check(choices(0, 2)[0] == choices(a, 2)[0] and choices(0, 2)[1] != choices(a, 2)[1],
          "nonempty matters even for matching arms")
    # A previous partial observation 1 was queued in the current
    # interval, the original P would overwrite the same record.
    check(apply(a, 1) == a and apply(a, 8 | d) == d, "queued partial")
    def down(changes):
        return 7*sum(min(48, 2*x) for x in changes)
    excess = down([24, 1])-down([25, 0])
    check(excess == 14, "clipped downlink")
    # No p nor other profile needs repeat to reach this example.
    # A complete D on a different supported profile can be held at
    # a buyer until the final repair by the shadow rule.
    return dict(before=a, full=d, repeated_profile=p, first_choice=[choices(a, p), choices(d, p)],
                queued_bytes=[2, 4], saturated_bytes=[down([25, 0]), down([24, 1])])


if __name__ == "__main__":
    print(encode(dict(finite=exhaustive(), counterexamples=counterexamples())).decode())
