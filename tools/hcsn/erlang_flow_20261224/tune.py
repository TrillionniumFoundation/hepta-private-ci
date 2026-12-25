"""Bracket a physical clock rate using only forward crossings. Verify the full orbit separately."""

from functools import cache
import json
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from orbit import values, BEQ, AEQ, return_map


@cache
def period_at(rate):
    if not 0.06 <= rate <= 0.45:
        raise ValueError("outside measured stable branch")

    def section(t, v):
        return v[0] - BEQ

    section.direction = 1
    r = solve_ivp(
        lambda t, v: values(v, rate)[0],
        (0.0, 420.0),
        [BEQ + 0.075, AEQ, BEQ],
        events=section,
        method="DOP853",
        atol=1.0e-11,
        rtol=1.0e-10,
        max_step=0.7,
    )
    times = r.t_events[0]
    if not r.success or len(times) < 6 or abs(np.diff(times[-3:], 2)[0]) > 1.0e-6:
        raise ArithmeticError("transient not settled")
    return times[-1] - times[-2], r.y_events[0][-1]


def tune(period):
    rate, info = brentq(
        lambda k: period_at(k)[0] - period, 0.06, 0.45, xtol=1.0e-9, full_output=True
    )
    _, start = period_at(rate)
    point = np.r_[BEQ, start[1:], period]
    # Only this independent acceptance check computes variational derivatives.
    delta, _, variations = return_map(point, rate)
    multipliers = np.sort(np.abs(np.linalg.eigvals(variations[:, :3])))
    trajectory = return_map(point, rate, True)
    rising = np.count_nonzero(
        (trajectory[1:, 0] >= BEQ)
        & (trajectory[:-1, 0] < BEQ)
        & (np.arange(4096) < 4092)
    )
    amplitude = np.ptp(trajectory[:, 0])
    assert rising == 0 and values(point, rate)[0][0] > 0.001 and amplitude > 0.015
    assert (
        abs(delta).max() < 1.0e-7
        and abs(multipliers[-1] - 1) < 1.0e-5
        and multipliers[1] < 1
    )
    return dict(
        period=period,
        rate=rate,
        initial=point[:3].tolist(),
        residual=max(abs(delta)),
        forward_evaluations=info.function_calls,
        amplitude=amplitude,
        second_modulus=multipliers[1],
    )


if __name__ == "__main__":
    print(
        json.dumps(
            [tune(target) for target in (12.0, 15.0, 20.0, 30.0)],
            indent=2,
            allow_nan=False,
        )
    )
