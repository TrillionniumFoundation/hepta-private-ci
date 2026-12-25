"""A two-step forward and one-step backward obstruction to a 66-tick reset."""
from fractions import Fraction as Q
from math import floor, ceil
from pathlib import Path
import json
import sys

from implicit import finite as F
from implicit import tube as T
from implicit.certify import bern, grid


RHO = 1-T.NU
U = Q(".53")
E = Q("1e-11")
RMIN, RMAX = Q("-1e-12"), Q("1.72")
GOAL = T.R0+T.REST_H
AGE = 31
SECOND, LAST = Q(".28"), Q(".131")
# Adjacent closed intervals cover [-.52, -.50]. The last column is a
# proposed upper bound on the first post-launch-reset midpoint, checked below.
CASES = [("-.52", "-.51", "-.0036"),
         ("-.51", "-.505", "-.0089"),
         ("-.505", "-.50", "-.0115")]


def text(x, upper=False, digits=12):
    """Display rational inequalities with directed rounding, including negatives."""
    scale = 10**digits
    value = (ceil if upper else floor)(x*scale)
    whole, part = divmod(abs(value), scale)
    return ("-" if value < 0 else "") + f"{whole}.{part:0{digits}d}"


def phi(x):
    c, r, _, _ = T.field(x)
    return x+T.A*c+T.MU*r


def psi(x):
    return 2*x-phi(x)


def risk(x):
    return T.field(x)[1]


def launch(left, right):
    # Same input set and additive coordinate errors as implicit.finite.
    cur = (Q(0), T.R0, [(T.integer(T.REST_S), 0), (0, T.integer(T.REST_H))])
    assert Q("-.52") <= left < right <= Q("-.48")
    cur = F.push(cur, (left+right)/2, (right-left)/2)
    for _ in range(1, AGE):
        cur = F.push(cur)
    s, h, v = cur
    rs = Q(sum(abs(x) for x, y in v), T.SCALE)
    rh = Q(sum(abs(y) for x, y in v), T.SCALE)
    return s-rs, s+rs, h-rh, h+rh


def advance(h, risk_lower=RMIN):
    return RHO*h+T.NU*risk_lower-E


def exclude(left, right, first):
    s0, s, h, top = launch(left, right)
    # Phi and Psi both increase on the whole table. The first two midpoints
    # are bounded from above even with perfect control and favorable errors.
    assert phi(first) > s+T.MU*top+T.A*U
    s1 = psi(first)+T.MU*top+T.A*U+E
    h1 = RHO*top+T.NU*RMAX+E
    assert phi(SECOND) > s1+T.MU*h1+T.A*U
    # All earlier times need excluding too. No assumption of a fixed hitting time.
    lower = [h, advance(h, risk(first))]
    lower.append(advance(lower[-1], risk(SECOND)))
    for _ in range(3, 66):
        lower.append(advance(lower[-1]))
    assert len(lower) == 66 and min(lower) > GOAL
    # At a putative time-66 hit, the fast projection implies a tight
    # backward bound on the final midpoint, hence positive terminal risk.
    target = T.REST_S+E-T.MU*lower[65]+T.A*U
    assert psi(LAST) > target
    forced = advance(lower[65], risk(LAST))
    assert forced > GOAL
    # Without the final fast projection, this particular argument stops at 66.
    ordinary = advance(lower[65])
    assert ordinary <= GOAL
    return dict(launch_interval=[str(left), str(right)],
                fast=[text(s0), text(s, True)], slow=[text(h), text(top, True)],
                first_mid_upper=str(first), first_risk_lower=text(risk(first)),
                first_fast_upper=text(s1, True), first_slow_upper=text(h1, True),
                min_h_0_through_65=text(min(lower)), h65_lower=text(lower[65]),
                h66_without_terminal=text(ordinary), h66_if_fast_in_target=text(forced),
                incompatibility_gap=text(forced-GOAL))


def proof():
    table = T.certificate()["sha256"]
    T.smooth()
    T.quiet()
    assert F.U_BOUND == U and F.LOCAL == E and T.NOISE == Q("5e-7")
    assert T.REST_S == Q(".0003") and T.REST_H == Q(".000055")
    assert T.A == Q(".225") and T.B == Q(".00675")
    assert RHO == (1-T.B)/(1+T.B)
    positive = Q(1)
    for i, (_, r, dc, dr) in enumerate(T.POLY):
        assert RMIN <= min(bern(r)) and max(bern(r)) <= RMAX
        # T.smooth() already checked Phi' > .895.
        positive = min(positive, 1-T.A*max(bern(dc))-T.MU*max(bern(dr)))
        if grid(i) <= SECOND:
            assert max(bern(dr)) < 0
    assert positive > Q(".70")
    assert LAST < SECOND and min(risk(LAST), risk(SECOND)) > 0
    results = []
    edge = Q("-.52")
    for a, b, c in CASES:
        assert edge == Q(a) and Q(c) < SECOND
        results.append(exclude(Q(a), Q(b), Q(c)))
        edge = Q(b)
    assert edge == Q("-.50")
    return dict(training_table=table, age=AGE, amplitude=str(U), coordinate_error=str(E),
                psi_slope_floor=text(positive), terminal_s_upper=str(T.REST_S),
                terminal_h_upper=text(GOAL, True), second_mid_upper=str(SECOND),
                second_risk_lower=text(risk(SECOND)), last_mid_upper=str(LAST),
                last_risk_lower=text(risk(LAST)), necessary_steps=67, cases=results)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable all rational checks")
    data = proof()
    file = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        file.write_text(json.dumps(data, indent=2)+"\n")
    assert json.loads(file.read_text()) == data
    print(json.dumps(data, indent=2))
