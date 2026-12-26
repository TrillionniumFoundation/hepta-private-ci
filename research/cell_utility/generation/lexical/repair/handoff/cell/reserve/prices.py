"""H + p F, using exact totals across the same 32 paired permutations."""
from fractions import Fraction


def intervals(costs):
    winners = {}
    # H and F are scaled by the same 2*N, including both withdrawal directions.
    for key, (h, f) in costs.items():
        lo, hi = Fraction(0), Fraction(1)
        for a, b in costs.values():
            if f == b and h > a:
                hi = Fraction(-1)
                break
            if f > b:
                hi = min(hi, Fraction(a-h, f-b))
            if f < b:
                lo = max(lo, Fraction(h-a, b-f))
        if lo <= hi:
            winners[key] = [str(lo), str(hi)]
    return winners
