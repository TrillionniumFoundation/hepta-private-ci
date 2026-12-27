"""All masks and short gaps. Each immutable appointment is indexed by real service order."""
from collections import Counter
from itertools import product
import json
from .ledger import Book


MODES = "QKSB"
FULL = tuple(range(1, 7))
IMMEDIATE = (1, 2, 3, 7, 5, 6)
DELAYED = (1, 2, 5, 7, 5, 6)


def one(values, times, mode, reverse=False):
    n = len(values)
    b = Book(mode)
    for j in range(n):
        b.choose(j)
        b.release(j, 0)
    loss = peak = tries = blocked = hits = 0
    pos = range(n-1, -1, -1) if reverse else range(n)
    for i in range(n+1):
        for j in pos:
            if times[j] == i:
                assert j < i
                b.release(n+j, values[j])
        if mode in "SB":
            # Independently recompute the amount at risk, ignoring unapproved values.
            debt = [int(values[j] == 0)-int(values[j] == rec.offer) if times[j] <= i else 1
                    for j in range(i) if (rec := b.issued[n+j][1]).borrowed]
            assert b.credits == (int(1 not in debt) if mode == "S" else 1-sum(debt))
            assert loss <= sum(debt) <= 1
        if i == n:
            break
        choice = b.choose(i)
        assert choice.local == 0
        tries += int(choice.offer != 0)
        blocked += int(choice.blocked)
        hits += int(choice.offer == values[i])
        loss += int(values[i] == 0)-int(choice.offer == values[i])
        peak = max(peak, loss)
    return hits, tries, blocked, peak, b.credits


def census(rows, both=False):
    result = {m: Counter() for m in MODES}
    for values, times in rows:
        for m in MODES:
            row = one(values, times, m)
            if both:
                assert one(values, times, m, True) == row
            hits, tries, blocked, peak, credits = row
            out = result[m]
            out.update(cases=1, hits=hits, substitutions=tries, blocked=blocked,
                       over=int(peak > 1), recent=values.count(0))
            out["worst"] = max(out["worst"], peak)
    return result


def exact():
    result = {}
    for name, gaps in (("full", FULL), ("immediate", IMMEDIATE), ("delay", DELAYED)):
        result[name] = census((row, gaps) for row in product(range(6), repeat=6))
        result["joint_"+name] = census(((z,)*6, gaps) for z in range(6))
    result["mask"] = census((v, t) for v in product(range(2), repeat=6)
                             for t in product(*[(i+1, 7) for i in range(6)]))
    result["order"] = census(((v, t) for v in product(range(2), repeat=4)
                              for t in product(*(range(i+1, 6) for i in range(4)))), both=True)
    for group in result.values():
        assert all(group[m]["worst"] <= 1 for m in "SB")
    assert result["mask"]["K"]["worst"] == result["mask"]["Q"]["worst"] == 5
    return result


if __name__ == "__main__":
    print(json.dumps(exact(), sort_keys=True))
