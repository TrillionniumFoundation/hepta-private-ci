"""Exact offline four-head decision example. Standard library only."""

from fractions import Fraction as F
from itertools import product
import json
import math

Q = F(4, 5)
ETA = -8 * math.log(float(Q))
PRIOR = {0: F(1, 4), 1: F(3, 4)}
HEADS = range(4)


def moment(policy):
    value = F(0)
    for u in HEADS:
        draft = [int(j != u) for j in HEADS]
        action = policy[u]
        draft[action] = 1
        for truth, prob in PRIOR.items():
            matches = draft.count(truth)
            value += prob * Q ** (matches + 4 * (matches == 4)) / 4
    return value


def solve():
    open_loop = [moment((a,) * 4) for a in HEADS]
    plans = {p: moment(p) for p in product(HEADS, repeat=4)}
    full = min(plans.values())
    blind = min(open_loop)
    hit = F(3, 4) * Q**8 + F(1, 4)
    miss = F(3, 4) * Q**3 + F(1, 4) * Q
    winners = [p for p, m in plans.items() if m == full]
    if not (full == hit < blind == (hit+3*miss)/4 and len(set(open_loop)) == 1
            and winners == [(0, 1, 2, 3)]):
        raise ArithmeticError("policy enumeration failed")
    # Every action is evaluated on the same realized tape when available.
    # If generation randomness is public, an open-loop compiler can copy it.
    if full != moment(tuple(HEADS)):
        raise ArithmeticError("public seed gap")
    if not (full * F(11, 10) < blind < full * F(3, 2)):
        raise ArithmeticError("diagnostic cost brackets failed")
    return dict(eta=ETA, blind_moment=str(blind), feedback_moment=str(full),
                missed_moment=str(miss), plans=len(plans), blind_plans=len(open_loop),
                unique_best=winners[0], feedback_ce=-math.log(float(full))/ETA,
                blind_ce=-math.log(float(blind))/ETA,
                information_value=math.log(float(blind/full))/ETA,
                switching_multiplier=str(blind/full), public_seed_advantage=0)


if __name__ == "__main__":
    print(json.dumps(solve(), indent=2, allow_nan=False))
