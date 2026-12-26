"""Direct profile masks from selected, same-date observations."""
from ..direct_flight.simulator import PROFILES, check, digest, requests, seconds

INITIAL = "2024-05-16"
DAYS = tuple(f"2024-05-{d:02}" for d in range(17, 30) if d != 23)
SIZE = 48
PAIRS = 128


def keys(held):
    labels = [(u, v) for a, b in held for u, v in ((a, b), (b, a))]
    check(len(labels) == len(set(labels)) == PAIRS, "held pair roster")
    return {k: i for i, k in enumerate(labels)}


def schedule(held, day):
    tasks = sorted(requests(held, [day]), key=lambda q: digest(
        ["forward-flight-v1", day, q.origin, q.dest, q.profile]))
    check(len(tasks) == len(set(tasks)) == 384, "daily roster")
    return tasks


def encode(values):
    bits = 0
    for i, value in values.items():
        check(0 <= i < PAIRS and 0 <= value < 8, "bitmap field")
        bits |= value << (3*i)
    return bits.to_bytes(SIZE, "little")


def mask(table, i):
    check(len(table) == SIZE and 0 <= i < PAIRS, "table index")
    j, off = divmod(i*3, 8)
    return (int.from_bytes(table[j:j+2], "little") >> off) & 7


def choose(table, code, q):
    i = code[q.origin, q.dest]
    return int(not (mask(table, i) & (1 << q.profile)))


def leg_mask(leg, day):
    if ((leg.date is not None and leg.date != day) or leg.status != "available"
            or leg.origin == leg.destination):
        return 0
    start, end = seconds(leg.scheduled_departure_time_est), seconds(leg.scheduled_arrival_time_est)
    if start is None or end is None or start >= end:
        return 0
    return sum((leg.available_seats[cabin] >= n) << p for p, (cabin, n) in enumerate(PROFILES))


def observe(code, q, arm, found):
    """A high bit asserts a complete direct answer, even when empty."""
    out = {}
    if arm == 0:
        i = code[q.origin, q.dest]
        out[i] = 8
        for leg in found:
            check((leg.origin, leg.destination) == (q.origin, q.dest), "direct endpoints")
            out[i] |= leg_mask(leg, q.date)
    else:
        for row in found:
            for leg in row:
                i = code.get((leg.origin, leg.destination))
                if i is not None and (m := leg_mask(leg, q.date)):
                    out[i] = out.get(i, 0) | m
    return out


def merge(reports):
    evidence = {}
    for report in reports:
        for i, value in report.items():
            check(0 <= i < PAIRS and 0 < value <= 15, "observation field")
            old = evidence.get(i, 0)
            both = old | value
            check((old < 8 or both == old) and (value < 8 or both == value), "inconsistent evidence")
            evidence[i] = both
    return evidence


def transition(table, seen, reports):
    incoming = merge(reports)
    same_day = merge([seen, incoming])
    old = int.from_bytes(table, "little")
    bits = old
    for i, v in incoming.items():
        if v & 8:
            bits &= ~(7 << (3*i))
        bits |= (v & 7) << (3*i)
    return bits.to_bytes(SIZE, "little"), same_day, (bits & ~old).bit_count(), (old & ~bits).bit_count()
