"""Signed memory as a local HCSN pulse and one analog feedback state.

Operational calls are functional. No discrete sign, prior label or address log
is retained. The caller owns the reset and validity of the elapsed-time clock.
"""
import math

import numpy as np

from .scale_replay import flow


class Conflict(ValueError):
    """The old state remains valid. Replacing it requires an explicit reset."""


def _drive_pair(cue):
    # Start both local HCSN transducers at ready = boundary = 0.5 each event.
    # Only the contrast survives the one-shot computation.
    drive = np.array([[[-7.175 + 64 * cue, -7.175 - 64 * cue]]], dtype=np.float64)
    clock = np.full_like(drive, math.log(0.15 / 0.80))
    boundary = flow(drive, clock)[0, 0]
    return 192.0 * float(boundary[0] - boundary[1])


ZERO_PULSE = _drive_pair(0.0)
if ZERO_PULSE != 0:
    raise ArithmeticError("zero drive must be exactly balanced")


def finite(x):
    return type(x) in (int, float) and -10 <= x <= 10


def pulse(cue):
    if not finite(cue) or (cue != 0 and not 0.25 <= abs(cue) <= 1):
        raise ValueError("cue contract")
    if cue == 0:
        return ZERO_PULSE
    q = _drive_pair(cue)
    if not math.isfinite(q) or not 9.9 <= abs(q) <= 192 or q * cue <= 0:
        raise ArithmeticError("local pulse")
    return q


def read(m):
    if not finite(m) or not (abs(m) <= 0.1 or 0.9 <= abs(m) <= 1.1):
        raise ValueError("unqualified state")
    return int(m > 0.2) - int(m < -0.2)


def reset():
    return 0.0


def transition(m, q, dt, feedback=True):
    """Numerical kernel. Feedback-off is only for the failure experiments."""
    beta = -math.expm1(-dt / 0.2)
    square = m * m
    previous = m - beta * m * ((square - 0.25) * (square - 1) if feedback else 1.0)
    if q == 0:
        return previous
    ratio = q * q / (1 + q * q)
    return previous + ratio * (q / math.sqrt(1 + q * q) - previous)


def step(m, cue, dt=0.2):
    """Consume a valid event. Return the new real state only on success."""
    read(m)
    if not finite(dt) or not 0.05 <= dt <= 0.2:
        raise ValueError("elapsed-time contract")
    q = pulse(cue)
    if abs(m) > 0.2 and m * q < 0:
        raise Conflict("opposing cue")
    new = transition(m, q, dt)
    read(new)
    return new
