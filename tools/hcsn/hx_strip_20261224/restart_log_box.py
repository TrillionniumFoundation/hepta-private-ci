"""Input-independent forward and inverse slope bounds for unbounded signed log prices."""

from pathlib import Path
import argparse
import json
from curve_box import K, Q, span, Box
from restart_box import WIDTH, CENTER, SPAN, REST, GAIN, Contract, hull, bounds


def proof(n=512):
    c = Contract()
    h = (c.center - c.minimum) / c.scale
    y0 = (2 * c.minimum * WIDTH).sqrt()
    b = c.k
    assert Q(".497").h < h.l < h.h <= Q(".5").h

    def point(i):
        return y0 + (WIDTH - y0) * i / n

    slopes = []
    for i in range(n):
        y = span(point(i), point(i + 1))
        mix = y + y0
        a = y - b * y * y / (2 * WIDTH)
        t = (a - CENTER) / SPAN
        slope = h * (1 - t) * y * (2 * WIDTH - b * mix) / ((WIDTH - b * y) * mix)
        slopes.append(slope)
    partial = Box(min(v.l for v in slopes), max(v.h for v in slopes))
    switch = (WIDTH * (1 - b / 2) - CENTER) / SPAN
    assert (h + switch).l > 0 and switch.h < 0
    mid = h / (h + switch)
    assert mid.h < 2 * K
    assert partial.l > 0 and partial.h < 2 * K
    lower = Box(min(K, partial.l), min(K, partial.l))
    # Elementwise upper bound is 2. The middle segment has minimum 1.
    channel = hull(128)
    H = REST * channel[0][1] + GAIN * channel[1][1]
    assert H.h < Q(".518").l
    forward = 2 / (1 - H)
    inverse = 1 / lower + H
    out = dict(
        h=h,
        y0=y0,
        partial=partial,
        join=switch,
        middle_upper=mid,
        lower=lower,
        forward=forward,
        inverse=inverse,
    )
    return dict(
        parts=n,
        bits=128,
        values={k: bounds(v) for k, v in out.items()},
        integer={k: [v.l, v.h] for k, v in out.items()},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    d = proof()
    print(d["values"])
    file = Path("restart_log_box.json")
    if p.parse_args().save:
        file.write_text(json.dumps(d, indent=2, allow_nan=False) + "\n")
    else:
        assert json.loads(file.read_text()) == d
