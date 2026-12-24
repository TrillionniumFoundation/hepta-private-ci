"""Validated enclosures for tonic memory and a bounded transient burst."""

from functools import lru_cache
import argparse
import json
from pathlib import Path

from curve_box import Box, K, Q, span, exp, Curve

LAW = Curve()
ZERO = Q(0)
ONE = Q(1)
EDGE = Q(".34")
CAP = Q(".25")
INNER = Q(9, 16)


def between(a, b):
    return span(Q(a), Q(b))


def bounds(x):
    return [x.l / K, x.h / K]


def clip(x, a, b):
    return Box(max(x.l, a.l), min(x.h, b.h))


def tone(k):
    # tanh is odd and monotone; reduce -2|x| before exponentiation.
    if k < 0:
        return -tone(-k)
    e = exp(-Box(k, k) / 2)
    e = e * e
    e = e * e
    return (1 - e) / (1 + e)


def tanh(x):
    return span(tone(x.l), tone(x.h))


@lru_cache(None)
def fh(k):
    f, h, *_ = LAW.moments(Box(k, k))
    return f.v[0], h.v[0]


def tube(x, units=0):
    assert x.l >= Q(".1099").h and x.h <= Q(".2901").l
    a, b = fh(x.l)
    c, d = fh(x.h)
    # On the reachable interval both functions are strictly decreasing.
    return span(c, a) + units * between("-.00000002", ".00000002"), span(d, b) + units * between(
        "-.00000005", ".00000005"
    )


def center(units=0):
    f, h = tube(Q(".2"), units)
    return h / (1 + 2 * f)


def bifurcation():
    F, H, *_ = LAW.moments(Q(".2"))
    f, df, d2f, _ = F.v
    h, dh, d2h, _ = H.v
    a = 1 / (1 + 2 * f)
    u = -2 * df * a * a
    v = 8 * df * df * a * a * a - 2 * d2f * a * a
    slope = -Q(".09") * (u * h + a * dh)
    second = Q(".0081") * (v * h + 2 * u * dh + a * d2h)
    g = f - h * df / dh
    k = -Q(".65") * dh * a * Q(".09")
    beta = 1 / slope
    split = Q(".65") * f / (k * g)
    assert f.l > 0 and f.h < Q(".35").l and g.l > 0 and k.l > 0
    assert split.h < beta.l
    assert (Q(".35") - f + split * k + Q(".65") * f + Q(".35") * f + split * k * g).h < K
    assert (
        (k * beta * (1 + 2 * g) - Q(".65") * (1 + 2 * f)).l
        <= 0
        <= (k * beta * (1 + 2 * g) - Q(".65") * (1 + 2 * f)).h
    )
    assert second.l > 0 or second.h < 0
    return {
        k: bounds(v)
        for k, v in dict(slope=slope, second=second, critical=beta, split=split).items()
    }


def tail_chart(z):
    def point(t):
        if abs(t) <= 3 * K:
            return tone(t)
        h = tone(3 * K)
        x = 1 - (1 - h) / (1 + (1 + h) * (Box(abs(t), abs(t)) - 3))
        return x if t > 0 else -x

    return span(point(z.l), point(z.h))


def step(state, drive, units=1, adapt=0, tail=False):
    b, u, v, s = state
    z = drive + 9 * b
    if adapt:
        z = z - adapt * s - Q(".25")
    x = Q(".2") - Q(".09") * (tail_chart(z) if tail else tanh(z))
    f, h = tube(x, units)
    a = clip(1 - u - v, INNER, ONE)
    j = a * f
    new = Q(".35") * b + Q(".65") * tanh(a * h - center(units))
    if adapt:
        s = Q(".9") * s + Q(".1") * j
    return (clip(new, -EDGE, EDGE), v, clip(j, ZERO, CAP), s), j


def contains(domain, y):
    return all(x.l <= z.l <= z.h <= x.h for x, z in zip(domain, y))


FULL = (span(-EDGE, EDGE), span(ZERO, CAP), span(ZERO, CAP), ZERO)
POS = (between(".25", ".34"), between(".12", ".25"), between(".12", ".25"), ZERO)
NEG = (between("-.34", "-.22"), between("0", ".004"), between("0", ".004"), ZERO)


def memory(tail=False):
    noise = between("-.25", ".25")
    output = {}
    for name, target, sign in (("high", POS, 1), ("low", NEG, -1)):
        after, j = step(target, noise, tail=tail)
        assert contains(target, after)
        state = FULL
        report = []
        for t in range(1, 10):
            state, m = step(state, noise + sign * 7, tail=tail)
            report.append([*map(bounds, state[:3]), bounds(m)])
            if contains(target, state):
                break
        assert contains(target, state)
        assert len(report) == 4
        output[name] = dict(hold=list(map(bounds, after[:3])), flow=bounds(j), pulse=report)
    return output


def burst(eps=".002", width=5, adapt=16, show=False, tail=False):
    quiet = (between("-.265", "-.247"), *([between(".002", ".0028")] * 3))
    noise = span(-Q(eps), Q(eps))
    initial, _ = step(quiet, noise, adapt=adapt, tail=tail)
    if show:
        print("quiet", list(map(bounds, initial)))
    assert contains(quiet, initial)
    state = quiet
    rows = []
    for i in range(1, 151):
        state, j = step(state, noise + (8 if i <= width else 0), adapt=adapt, tail=tail)
        rows.append([*map(bounds, state), bounds(j)])
        if show and (i <= 20 or i % 20 == 0):
            print(i, *[tuple(round(v, 5) for v in bounds(x)) for x in (state[0], j, state[3])])
        if contains(quiet, state):
            break
    assert contains(quiet, state)
    return rows


def stable():
    # For gamma=9, |drive|<=1/4. Use exact derivative bounds and
    # the error of the corrected 256-control-interval table.
    results = {}
    for name, z, p, q in [("high", "2", ".9", ".8"), ("low", "1.73", ".48", ".42")]:
        b = tanh(Q(z))
        gain = Q(".81") * (1 - b * b)
        dp, dq = Q(p), Q(q)
        if name == "high":
            x = Q(".2") - Q(".09") * b
            h = -tube(x, 1)[1]
            f = Q(".25")
            df = Q("4.321")
        else:
            x = Q(".2") + Q(".09") * b
            h = Q(".744")
            f = tube(x, 1)[0]
            # Mean value inequality from x=.29. The exact |F''| is at most 53.
            df = -LAW.moments(Q(".29"))[0].v[1] + 53 * (Q(".29") - x) + Q(".000053")
        rows = [
            Q(".35") + Q(".65") * (Q("2.931") * gain + (dp + dq) * h),
            dq / dp,
            (df * gain + (dp + dq) * f) / dq,
        ]
        assert max(m.h for m in rows) * 100 < 98 * K
        results[name] = dict(abs_message=bounds(b), row_sums=[m.h / K for m in rows])
    return results


def protocol():
    from fractions import Fraction as R

    # Input perturbations at a fixed sequence of write signs. Steps start with a write.
    for z, r in (("3.69", ".0025"), ("1.73", ".12")):
        y = tanh(Q(z))
        assert (1 - y * y).h < Q(r).l
    v = R(".81") * R(".0025")
    rows = [
        R(".35") + R(".65") * (R("2.931") * v + R(".795") * R(".744")),
        R(".345") / R(".45"),
        (R("4.321") * v + R(".795") / 4) / R(".345"),
    ]
    rho = max(rows)
    assert rho == R(23, 30)
    change = R(".8") / R(".345")
    assert change * rho**4 < 1
    k = R(".09") * R("4.321")
    hold = k * R(".12") / R(".42")
    write = k * R(".0025") / R(".345")
    assert hold < R(".112") and write < R(".003")
    cap = R("5.6")
    assert R(".98") * cap + hold < cap
    y = cap * change
    assert y < 13
    for _ in range(4):
        y = rho * y + write
    assert y < cap
    forward = max(R(".12") * (1 + 9 * cap), R(".0025") * (1 + 9 * 13))
    dj = R(".09") * R("4.321") * 2
    db = R(".09") * R("2.931") + 2 * dj * R(".744")
    assert 9 * db + 16 * dj < R("25.3")
    assert forward < R("6.2")
    return dict(
        write_rows=list(map(float, rows)),
        block=float(change * rho**4),
        after_four=float(y),
        message=float(forward),
        inverse_extra=float(9 * db + 16 * dj),
    )


def proof():
    saved = json.loads(Path("curve_boxes.json").read_text())
    v = saved["results"]["corrected_256_32"]
    assert saved["profile"]["second"] == [53, 16]
    assert v["value"][0] < 2e-8 and v["value"][1] < 5e-8
    assert v["slope"][0] < 0.000053 and v["slope"][1] < 0.000129
    data = dict(local=bifurcation(), regions=memory(), stability=stable(), protocol=protocol())
    pulses = {}
    for width in (1, 2, 5):
        trace = burst(width=width)
        assert len(trace) == (43 if width == 1 else 59)
        if width == 1:
            assert max(row[0][1] for row in trace) < 0.074
        else:
            assert min(row[0][0] for row in trace[1:9]) > 0.1
            assert min(row[4][0] for row in trace[3:7]) > 0.1
            assert trace[11][0][1] < 0
            assert max(row[0][1] for row in trace[12:]) < -0.1
        pulses[str(width)] = dict(steps=len(trace), trace=trace)
    data["pulse"] = pulses
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    obj = proof()
    print(obj["local"], obj["stability"])
    if args.save:
        args.save.write_text(json.dumps(obj, allow_nan=False) + "\n")
    else:
        assert obj == json.loads(Path("roll_phase.json").read_text())
