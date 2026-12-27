"""Finite support only. Independent binary clock masks, never presented as SDK events."""
from collections import Counter
from itertools import product
import json
from .receipt import UsedBook

DELAY = (1, 2, 5, 7, 5, 6)


def offered(values, times, clock, mode):
    n = len(values)
    b = UsedBook(mode)
    for i in range(n):
        b.choose(i)
        b.settle(i, 0, False)
    used, different = [], []
    for i in range(n+1):
        for j in range(i):
            if times[j] == i:
                b.settle(j+n, values[j], used[j])
        if i == n:
            break
        row = b.choose(i)
        assert row.local == 0
        used.append(row.offer == values[i] and bool(clock[i]))
        different.append(row.offer != row.local)
    return used, different


def extremes(values, used, different):
    low = top = low_all = top_all = 0
    peak = peak_all = 0
    for y, h, changed in zip(values, used, different, strict=True):
        low_all -= int(h)
        top_all += int(y == 0)-int(h)
        if changed:
            low -= int(h)
            top += int(y == 0)-int(h)
        peak = max(peak, top)
        peak_all = max(peak_all, top_all)
    return low, top, low_all, top_all, peak, peak_all


def verify(values, used, different, result):
    partial, whole = set(), set()
    n = len(values)
    for other in product(range(2), repeat=n):
        d = total = 0
        for i, ready in enumerate(other):
            diff = int(bool(ready) and not values[i])-int(used[i])
            total += diff
            if different[i]:
                d += diff
            assert d <= result[4] and total <= result[5]
        partial.add(d)
        whole.add(total)
    assert partial == set(range(result[0], result[1]+1))
    assert whole == set(range(result[2], result[3]+1))


def exact():
    out = {}
    for n in (4, 6):
        masks = list(product(range(2), repeat=n))
        orders = ([DELAY] if n == 6 else list(product(*(range(i+1, 6) for i in range(n)))))
        for mode in "BU":
            c = Counter()
            for values, times, clock in product(masks, orders, masks):
                used, different = offered(values, times, clock, mode)
                result = extremes(values, used, different)
                if n == 4:
                    verify(values, used, different, result)
                if mode == "U":
                    assert result[4] <= 1
                c.update(rows=1, used=sum(used), substitutions=sum(different),
                         exceed=int(result[4] > 1), any_exceed=int(result[5] > 1),
                         ambiguous=int(result[2] < 0 < result[3]))
                c["peak"] = max(c["peak"], result[4])
                c["all_peak"] = max(c["all_peak"], result[5])
            out[mode+str(n)] = dict(c)
    return out


if __name__ == "__main__":
    print(json.dumps(exact(), sort_keys=True))
