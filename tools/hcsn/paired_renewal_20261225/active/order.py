"""Interval checks of conservative constants for the monotonicity lemma."""

import json
from pathlib import Path
from rate_bounds import Jet, I, D, ETA, GAMMA, A, moment, hit, barrier, exp, sqrt


def K(x):
    return (exp(ETA * x) - exp(-GAMMA * x)) / (D * (ETA + GAMMA))


def integral(x):
    return ((exp(ETA * x) - 1) / ETA + (exp(-GAMMA * x) - 1) / GAMMA) / (
        D * (ETA + GAMMA)
    )


def verify():
    results = {}

    def bound(name, a, lower, upper):
        r = a.x
        if not I(lower) < r or not I(upper) > r:
            raise ValueError((name, str(r), lower, upper))
        results[name] = [str(r.a), str(r.b)]

    q0 = Jet(0)
    bound("eta", ETA, "1.216", "1.217")
    bound("J0", moment(q0), ".143", ".144")
    bound("b_low", barrier(Jet(".081")), "1.065", "1.066")
    bound("b_high", barrier(Jet(".099")), "1.134", "1.135")
    bound(
        "relative_slope_floor",
        exp(Jet("-.099"))
        * (1 / ETA - moment(q0))
        / (Jet(".02") / (ETA - 1) + Jet(".6") * moment(q0))
        / Jet("1.135"),
        "3",
        "3.2",
    )
    bound("hit_exponent", A + sqrt(A * A + Jet(".081") / D), "2", "3")
    bound(
        "baseline",
        Jet(".73") * Jet(".09")
        - Jet(".009")
        - Jet(".02") * Jet("1.135") * exp(Jet(".35")),
        ".019",
        ".03",
    )
    bound(
        "survival",
        Jet(".09") / Jet(".081") * (1 - exp(Jet("-.081"))) + exp(Jet("-.081")),
        "1",
        "1.009",
    )
    bound(
        "recovery_gain",
        Jet("1.009") - Jet(".6") * Jet("1.135") - Jet(".09"),
        ".237",
        ".24",
    )
    xs = list(map(Jet, ["0", ".1", ".2", ".3", ".35"]))
    fs = list(map(Jet, [".60", ".31", ".14", ".09"]))
    for i, (x, f) in enumerate(zip(xs[1:], fs, strict=True)):
        bound("hit_" + str(i), hit(q0, x), f.x, ".102" if i == 3 else "1")
    t = xs[-1]
    bound(
        "k_second",
        ETA * ETA * exp(ETA * t) - GAMMA * GAMMA * exp(-GAMMA * t),
        "-1",
        "0",
    )
    bound(
        "min_kprime_times_D",
        (ETA * exp(ETA * t) + GAMMA * exp(-GAMMA * t)) / (ETA + GAMMA),
        ".75",
        ".80",
    )
    floor = (
        Jet(".019") * integral(t)
        + Jet(".237")
        * sum(
            f * (integral(t - a) - integral(t - b))
            for f, a, b in zip(fs, xs[:-1], xs[1:], strict=True)
        )
    ) / Jet("1.135")
    bound("call_floor", floor, ".21", ".22")
    bound("adverse", Jet("1.045") * integral(t) / t, "6", "6.2")
    bound(
        "benefit",
        Jet(".75") / D * 3 * (Jet(".019") + Jet(".237") * Jet(".1095") / t),
        "7.9",
        "8",
    )
    return results


if __name__ == "__main__":
    Path("order.json").write_text(json.dumps(verify(), indent=2) + "\n")
