"""Shortest uniform write followed by infinite robust hold at a fixed noise budget."""

import json
from pathlib import Path
from invariant import motion
from rate_bounds import Jet, I, bounds


def next_state(z, s, gain, drive):
    # Use outward enclosures. Monotone composition at the interval endpoints
    # avoids dependency blowup on repeated application of the price formula.
    a = s * motion(s * Jet(z.a), s * Jet(drive), gain).x
    if z.a == z.b:
        return a
    b = s * motion(s * Jet(z.b), s * Jet(drive), gain).x
    return I([a.a, b.b])


def choose(z):
    if z < 0:
        return 0
    if z > 0:
        return 6
    raise ArithmeticError("ambiguous sign")


def solve():
    out = []
    for s in [-1, 1]:
        z = I(-1)
        levels = [z]
        gains = []
        for n in range(1, 8):
            gain = choose(z)
            gains.append(gain)
            z = next_state(z, s, gain, ".09")
            levels.append(z)
        assert gains == [0, 0, 0, 0, 6, 6, 6]
        cases = []
        for noise, threshold in [
            (".04", ".05"),
            (".06", ".06"),
            (".08", ".075"),
            (".10", ".12"),
        ]:
            a = I(threshold)
            slack = next_state(a, s, 6, -I(noise)) - a
            assert slack > 0
            steps = next(i for i, v in enumerate(levels) if v > a)
            bound = levels[steps - 1]
            bad = [bounds(bound)]
            while bound > 0 and len(bad) < 50:
                bound = next_state(bound, s, 6, -I(noise))
                bad.append(bounds(bound))
            if not bound < 0:
                raise ValueError((s, noise, steps, bad))
            cases.append(
                dict(
                    noise=noise,
                    threshold=threshold,
                    slack=bounds(slack),
                    minimal=steps,
                    previous_write_adverse=bad,
                )
            )
            print(s, noise, steps, len(bad) - 1, bounds(slack), flush=True)
        out.append(
            dict(side=s, gains=gains, levels=list(map(bounds, levels)), cases=cases)
        )
    return out


if __name__ == "__main__":
    Path("robust.json").write_text(
        json.dumps(solve(), indent=2, allow_nan=False) + "\n"
    )
