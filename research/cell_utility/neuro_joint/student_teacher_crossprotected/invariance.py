"""Exact invariance classes without retained membership of protected slots."""
import json
from hashlib import sha256
from pathlib import Path
from time import process_time_ns, perf_counter_ns
import sys

ROOT = Path(__file__).parent


def require(value):
    if not value:
        raise ValueError("inadmissible projection or mismatch")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def clock():
    return process_time_ns(), perf_counter_ns()


def emit(t0, data):
    spent = [end-begin for end, begin in zip(clock(), t0)]
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=spent)), file=out)
    print(json.dumps(data, sort_keys=True, indent=2))


def contexts():
    for bit in range(6):
        gap = 1 << bit
        yield 63 ^ gap, gap
        pair = 3 << (bit//2*2)
        yield (21 << (bit%2)) & ~pair, pair


def quotient(protected):
    unseen = set(range(1, 64))
    parts = {}
    while unseen:
        member = min(unseen)
        frontier = [member]
        component = set()
        while frontier:
            m = frontier.pop()
            if m not in unseen:
                continue
            unseen.remove(m)
            component.add(m)
            frontier += [m ^ (1 << i) for i in range(6) if protected >> i & 1]
        key = member & ~protected
        require(key not in parts and all(m & ~protected == key for m in component))
        parts[key] = sorted(component)
    return parts


def certificate(protected):
    groups = quotient(protected)
    require(len(groups) == (63 if not protected else 1 << (6-protected.bit_count())))
    errors = ambiguous = counts = forced = 0
    for v, u in contexts():
        for letter, states in groups.items():
            for m in states:
                counts += 1
                matches = [q for q in states if q & v == m & v]
                require(len(matches) == (1 << (protected & ~v).bit_count()) - (not (letter | (m & v))))
                answers = {bool(q & u) for q in matches}
                require(bool(protected & u or letter & u) == (True in answers))
                ambiguous += len(answers) == 2
                forced += len(matches) == 1
                # A single invisible toggle disproves exactness for any protected gap.
                if protected & u and not m & u:
                    x = m | ((protected & u) & -(protected & u))
                    require(x in matches and x & u)
                    errors += 1
    return dict(protected=protected, keys=len(groups), decisions=counts,
                exact_memberships=forced, ambiguous=ambiguous, flips=errors)


if __name__ == "__main__":
    require(len(sys.argv) == 2)
    t = clock()
    require(len(set(contexts())) == 12)
    emit(t, dict(files={k:digest(ROOT/k) for k in ("PLAN.md", "invariance.py")},
                 certificates=[certificate(p) for p in range(64)]))
