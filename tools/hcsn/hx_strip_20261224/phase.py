"""Hopf calculation for the actual cubic, then independent crossing diagnostics."""

import hashlib
import json

import mpmath as mp
import numpy as np
from scipy.integrate import solve_ivp
from scipy.interpolate import BPoly

from strip import Strip


def enclosure(slow):
    # Regard control ordinates as exact binary64 numbers and cell gains as rationals.
    iv = mp.iv
    iv.dps = 45
    r = iv.mpf
    ctrl = Strip().table()
    y, b, a = [-iv.log(r(v)) for v in (".35", ".2", ".94" if slow else ".78")]
    u, h = r(".24") * 256 - 61, r(".48")
    k = r("2.2") if slow else r("1.3")

    # Evaluate y derivatives of the fields at x(y)=.24+.48*tanh(y), y=0.
    def jets(j):
        p = [r(float(val)) for val in ctrl[61, :, j]]
        d = [3 * 256 * (v - w) for w, v in zip(p, p[1:])]
        e = [2 * 256 * (v - w) for w, v in zip(d, d[1:])]
        d1 = h * ((1 - u) ** 2 * d[0] + 2 * u * (1 - u) * d[1] + u**2 * d[2])
        return d1, h**2 * ((1 - u) * e[0] + u * e[1]), h**3 * 256 * (e[1] - e[0]) - 2 * d1

    c, p = jets(0), jets(1)
    T = [r(".24") * x + r(".55") * v for x, v in zip(c, p)]
    K = [k * x for x in p]
    trace = y + b + a
    gh = (trace * (y * b + y * a + b * a - y * a * K[0]) - y * b * a * (1 - K[0])) / (
        -y * b * T[0] * (trace - a)
    )
    omega = iv.sqrt(y * b * a * (1 + gh * T[0] - K[0]) / trace)
    iw = iv.mpc(0, omega)

    def z(i, v):
        return -y * gh * b * T[i] / (v + b) + y * a * K[i] / (v + a)

    def second(v):
        return z(1, v) / (v + y - z(0, v))

    norm = 1 - y * gh * b * T[0] / (iw + b) ** 2 + y * a * K[0] / (iw + a) ** 2
    l1 = ((z(2, iw) + (2 * second(0) + second(2 * iw)) * z(1, iw)) / norm).real / (2 * omega)
    if not (T[0] < 0 and omega > 0 and gh > 2 and l1 < 0):
        raise ArithmeticError("Hopf conditions not resolved")
    return dict(
        hopf=str(gh),
        omega=str(omega),
        first_lyapunov=str(l1),
        control_sha256=hashlib.sha256(ctrl.astype("<f8").tobytes()).hexdigest(),
    )


def cascade(gain, max_step, clamp):
    # Continuous-time sender drives an otherwise silent receiver, via b only.
    y, b, a = -np.log([0.35, 0.2, 0.94])
    fields = BPoly(Strip().table().transpose(1, 0, 2), np.arange(257) / 256)
    resting = fields(0.24)

    def ode(_, state):
        v, boundary, recovery = state.reshape(3, 2)
        margin = 0.24 + 0.48 * np.tanh(v)
        c, p = (fields(np.maximum(margin, 0)) - resting).T
        drive = np.array([0.0, 0.0 if clamp else -6.0 * boundary[0]])
        return np.concatenate(
            (
                y * (drive - v - np.array([gain, 2.0]) * boundary + recovery),
                b * (0.24 * c + 0.55 * p - boundary),
                a * (2.2 * p - recovery),
            )
        )

    def sender(_, state):
        return 0.24 + 0.48 * np.tanh(state[0])

    def receiver(_, state):
        return 0.24 + 0.48 * np.tanh(state[1])

    sender.direction = receiver.direction = -1
    res = solve_ivp(
        ode,
        [0.0, 380.0],
        [0.02, 0.0, 0.0, 0.0, 0.0, 0.0],
        method="DOP853",
        events=[sender, receiver],
        rtol=2e-10,
        atol=1e-12,
        max_step=max_step,
    )
    if not res.success:
        raise ArithmeticError(res.message)
    return dict(
        receiver_gain=2.0,
        gain=gain,
        max_step=max_step,
        clamp=clamp,
        minima=(0.24 + 0.48 * np.tanh(res.y[:2])).min(1).tolist(),
        crossings=[t.tolist() for t in res.t_events],
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                fast=enclosure(False),
                slow=enclosure(True),
                runs=[
                    cascade(g, d, c)
                    for g, d, c in [
                        (2.0, 0.25, False),
                        (5.0, 0.25, False),
                        (5.0, 0.125, False),
                        (5.0, 0.25, True),
                    ]
                ],
            ),
            indent=2,
        )
    )
