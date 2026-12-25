"""Adversarial write/hold inequalities in interval arithmetic on the analytic model."""

from pathlib import Path
import json
from rate_bounds import (
    Jet,
    I,
    exp,
    log,
    barrier,
    hit,
    DIV,
    TAX,
    C,
    ALPHA,
    integral,
    ETA,
    GAMMA,
    D,
    bounds,
)


def motion(m, u, k):
    e = exp(2 * k * m)
    q = Jet(".09") + Jet(".009") * (e - 1) / (e + 1)
    b = barrier(q)
    x = Jet(".121") - Jet(".086") * u + log(barrier(Jet(".09")) / b)
    if not x.x > 0:
        raise ValueError("distance")

    def src(p):
        gap = 1 - C / q
        cost = (1 - TAX) * C + gap * (1 - exp(-q))
        return (
            DIV * b * (1 - exp((1 - p) * x)) / (p - 1)
            - cost * (1 - exp(-p * x)) / p
            - gap * exp(-q) * integral(p, Jet(0), x)
            - (C / q - ALPHA * b) * integral(p, q, x)
        )

    call = (exp(-GAMMA * x) * src(-GAMMA) - exp(ETA * x) * src(ETA)) / (
        D * (GAMMA + ETA) * b
    )
    g = hit(q, x)
    d = g * (2 - g) - call
    if not 0 < d.x < 1:
        raise ValueError("open branch")
    return m / 2 + d * d - Jet(".5")


def test():
    out = []
    for s in [-1, 1]:
        write = s * motion(Jet(0), s * Jet(".09"), 0).x
        for n in [4, 5, 6]:
            level = 2 * write - (1 + 2 * write) * I(2) ** (-n)
            out.append(dict(direction=s, mode="write", frames=n, lower=bounds(level)))
        for threshold in [
            ".045",
            ".05",
            ".06",
            ".075",
            ".10",
            ".12",
            ".15",
            ".2",
            ".25",
        ]:
            a = Jet(threshold)
            for noise in [".04", ".06", ".08", ".10", ".12", ".14"]:
                value = s * motion(s * a, -s * Jet(noise), 6).x
                out.append(
                    dict(
                        direction=s,
                        mode="hold",
                        threshold=threshold,
                        noise=noise,
                        slack=bounds(value - a.x),
                    )
                )
    return out


if __name__ == "__main__":
    rows = test()
    for r in rows:
        if r["mode"] == "write" or r["noise"] in [".06", ".1"]:
            print(r, flush=True)
    Path("invariant.json").write_text(
        json.dumps(rows, allow_nan=False, separators=(",", ":")) + "\n"
    )
