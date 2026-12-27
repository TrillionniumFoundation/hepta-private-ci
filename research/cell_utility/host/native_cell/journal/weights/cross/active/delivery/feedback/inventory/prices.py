"""Every integer budget, indivisible deliveries, no reordering after prices are known."""
from bisect import bisect_right
from itertools import accumulate

from stream_owner import require
from .codec import ARMS


def compare(current, other):
    """Integrate constant runs of the two cumulative step functions, including ties at zero."""
    boundaries = sorted({0, *current, *other})
    result = dict(win=0, tie=0, loss=0, best=0, worst=0, through=boundaries[-1])
    for a, b in zip(boundaries, boundaries[1:]+[boundaries[-1]+1]):
        gap = bisect_right(current, a)-bisect_right(other, a)
        result["win" if gap > 0 else "loss" if gap < 0 else "tie"] += b-a
        result["best"] = max(result["best"], gap)
        result["worst"] = min(result["worst"], gap)
    require(sum(result[k] for k in ("win", "tie", "loss")) == boundaries[-1]+1, "coverage")
    return result


def budgets(costs, primary):
    result = {}
    for label, n, price in (("distinct", primary, 4096), ("combined", None, 16384)):
        curves = {}
        for arm in ARMS:
            fixed, fees = costs[arm]
            require(fixed > 0 and all(x > 0 for x in fees), "fees")
            curves[arm] = [fixed+x for x in accumulate(fees[:n])]
        require(len({len(x) for x in curves.values()}) == 1, "unpaired")
        result[label] = dict(budget=price,
                             paid={k: x[-1] for k, x in curves.items()},
                             capacity={k: bisect_right(x, price) for k, x in curves.items()},
                             versus={k: compare(curves["H"], x) for k, x in curves.items() if k != "H"})
    return result
