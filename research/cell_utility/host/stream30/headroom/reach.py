"""Post-registration extension to the six possible modular method displacements."""
from collections import Counter

# A tuple records emitted, nonlocal, local-would-match, taken.
DUE = (1, 2, 5, 7, 5, 6)


def offer(steps, shift, cross):
    held = debt = 0
    for j, (sent, borrowed, local, used) in enumerate(steps):
        live = DUE[j] <= len(steps)
        held += sent-int(live and used)
        if borrowed:
            debt += local-used if live else 1
    assert 0 <= held <= 2 and debt <= 1
    if held == 2:
        return None
    return int(cross and shift and debt < 1)


def outcome(a, kind, room):
    if a is None:
        return (0, 0, 0, 0)
    return (1, a, int(kind == 0) if a else 0, int(kind == a and room == 2))


def solve(radix, cross):
    """Count paths by equality class, combining identical past receipt states."""
    assert 2 <= radix <= 6
    states = Counter({(False, (), ()): 1})
    checks = []
    for i in range(6):
        following, score = Counter(), Counter()
        for (shift, old, new), count in states.items():
            a, b = offer(old, shift, cross), offer(new, shift, cross)
            for room in range(3):
                # Type 0 is local, 1 is distinct and equal to the current shift,
                # 2 is any other nonzero offset (also includes all nonzero if shift is zero).
                for kind, weight in enumerate((1, int(shift), radix-1-int(shift))):
                    if not weight:
                        continue
                    new_shift = kind != 0 if i in (0, 1, 4) else shift
                    x = old + (outcome(a, kind, room),)
                    y = new + (outcome(b if room else None, kind, room),)
                    difference = sum(r[-1]-l[-1] for l, r in zip(x, y, strict=True))
                    score[difference] += weight*count
                    following[new_shift, x, y] += weight*count
        states = following
        assert sum(score.values()) == (3*radix)**(i+1)
        checks.append(dict(sorted(score.items())))
    return checks


if __name__ == "__main__":
    for size in (2, 3, 6):
        for choice in (False, True):
            print(size, choice, solve(size, choice))
