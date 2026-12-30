"""Digit event to timed multi-stroke coordinates, derivatives and contact state."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import pen_motion as base
from . import refresh


HERE = Path(__file__).resolve().parent
PINS = {
    "PEN_MOTION_V2_PROTOCOL.md": "0b03cd05d8f8805bc6ce0a84520f2e294a6299b396619a873b621f8324369767",
    "pen_motion_v2_weights.json": "ed78b868d0817cb1594491294009cdad436579f53e44ce5f225c6243b59bb5ca",
}
for name, expected in PINS.items():
    if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
        raise ValueError("changed motion protocol or weights")
DELTA = json.loads((HERE / "pen_motion_v2_weights.json").read_bytes())
if DELTA["base_sha256"] != base.PINS["pen_motion_weights.json"]:
    raise ValueError("wrong base")


@dataclass(frozen=True)
class Command:
    size: float
    angle: float
    speed: float
    acceleration: float
    start: tuple
    bend: float

    def __post_init__(self):
        base.Motion(self.size, self.angle, self.speed, self.start, self.bend)
        if not (self.acceleration > 0 and math.isfinite(self.acceleration)):
            raise ValueError("acceleration")


def strokes(digit, previous=False):
    item = [base.POINTS[digit]]
    return item if previous else DELTA["strokes"].get(str(digit), item)


def _segments(stroke_list, command):
    # Coefficients in ascending power order. Keep air moves in the same stream.
    paths, contacts = [], []
    ca, sa = math.cos(command.angle), math.sin(command.angle)
    rot = command.size * np.array([[ca, sa], [-sa, ca]])
    for i, stroke in enumerate(stroke_list):
        p, m = base.geometry(np.array(stroke, dtype=float), command.bend)
        if not i:
            origin = p[0]
        p = (p - origin) @ rot + command.start
        m = m @ rot
        if i:
            last = previous_end
            paths.append(np.array([[last, p[0] - last, [0., 0.], [0., 0.]]]))
            contacts.append(False)
        delta = np.diff(p, axis=0)
        paths.append(np.stack([p[:-1], m[:-1], 3*delta - 2*m[:-1] - m[1:],
                               m[:-1] + m[1:] - 2*delta], axis=1))
        contacts.extend([True] * len(delta))
        previous_end = p[-1]
    return np.vstack(paths), contacts


def timings(coeff, command):
    b, c, d = (coeff[:, i] for i in (1, 2, 3))
    # Bernstein coefficients of the two derivatives of a cubic in power form.
    first = np.stack((b, b+c, b+2*c+3*d))
    second = np.stack((2*c, 2*c+6*d))
    d1 = np.linalg.norm(first, axis=2).max(axis=0)
    d2 = np.linalg.norm(second, axis=2).max(axis=0)
    duration = np.maximum(1.875*d1 / command.speed,
                          np.sqrt((1.875**2*d2 + 10/math.sqrt(3)*d1) / command.acceleration))
    if not (np.isfinite(duration).all() and (duration > 0).all()):
        raise ValueError("degenerate time scale")
    return duration


class Field:
    """Compile all ten rows for one set of continuous controls, independent of the cue."""
    def __init__(self, command, previous=False):
        self.command = command
        rows = [_segments(strokes(d, previous), command) for d in range(10)]
        lengths = np.array([len(row[1]) for row in rows])
        # Last coordinate of each row is the pen contact for the interval.
        table = np.zeros((10, max(lengths), 9))
        for i, (path, down) in enumerate(rows):
            table[i, :len(path), :8] = path.reshape(-1, 8)
            table[i, :len(path), 8] = down
        table.flags.writeable = False
        lengths.flags.writeable = False
        self.table, self.lengths = table, lengths


def rate(z, cubic=False):
    if cubic:
        return z*z*(3-2*z), 6*z*(1-z), 6-12*z
    return z**3*(10+z*(-15+6*z)), 30*z*z*(1-z)**2, 60*z*(1-z)*(1-2*z)


def evaluate(coef, z, duration, cubic=False):
    """One segment, also vectorized for analytic checks at adjacent knots."""
    u, du, ddu = rate(z, cubic)
    a, b, c, d = [coef[..., i, :] for i in range(4)]
    x = a + u*(b + u*(c + u*d))
    tangent = b + u*(2*c + 3*u*d)
    v = tangent * (du / duration)
    acc = ((2*c + 6*u*d)*du**2 + tangent*ddu) / duration**2
    return x, v, acc


class Writer:
    """A caller provides elapsed seconds, the ten HCSN channels select each segment."""
    def __init__(self, digit, field, mode="full"):
        if type(digit) is not int or digit not in range(10):
            raise ValueError("digit")
        if mode not in ("full", "direct", "missing", "passive", "cubic", "half", "stain"):
            raise ValueError("mode")
        self.field, self.mode = field, mode
        cue = [float(i == digit and mode != "missing") for i in range(10)]
        self.state = cue if mode == "direct" else [refresh.step(0., c) for c in cue]
        g = self.gate()
        n = int(g @ field.lengths)
        row = (g @ field.table.reshape(10, -1)).reshape(-1, 9)[:n]
        self.duration = timings(row[:, :8].reshape(n, 4, 2), field.command)
        if mode == "half":
            self.duration *= 0.5
        self.ends = np.r_[0., np.cumsum(self.duration)]
        if not (np.diff(self.ends) > 0).all():
            raise ValueError("time precision")
        self.last = None

    def gate(self):
        g = np.array([float(v > 0.2) for v in self.state])
        if sum(g) != 1.:
            raise base.Silent("one active command required")
        return g

    def sample(self, elapsed):
        if not 0 <= elapsed <= self.ends[-1] or self.last is not None and elapsed < self.last:
            raise ValueError("nonmonotone stroke")
        if self.last is not None and self.mode != "direct":
            if self.mode == "passive":
                self.state = [refresh.transition(v, 0., 0.2, feedback=False) for v in self.state]
            else:
                self.state = [refresh.step(v, 0.) for v in self.state]
        self.last = elapsed
        g = self.gate()
        done = elapsed == self.ends[-1]
        i = len(self.duration)-1 if done else int(self.ends.searchsorted(elapsed, "right")) - 1
        if i >= g @ self.field.lengths:
            raise base.Silent("incompatible segment")
        row = g @ self.field.table[:, i]
        z = 1.0 if done else (elapsed - self.ends[i]) / self.duration[i]
        down = not done and (self.mode == "stain" or row[-1] > 0.5)
        return (*evaluate(row[:8].reshape(4, 2), z, self.duration[i], self.mode == "cubic"), down)


@dataclass
class Trace:
    t: np.ndarray
    xy: np.ndarray
    velocity: np.ndarray
    acceleration: np.ndarray
    down: np.ndarray


def render(digit, field, mode="full", subdivisions=32):
    if type(subdivisions) is not int or subdivisions < 1:
        raise ValueError("subdivisions")
    w = Writer(digit, field, mode)
    pieces = np.linspace(w.ends[:-1], w.ends[1:], subdivisions, endpoint=False, axis=1)
    t = np.r_[pieces.ravel(), w.ends[-1]]
    samples = [w.sample(v) for v in t]
    return Trace(t, *(np.asarray(values) for values in zip(*samples)))


def eight(trace, undo_angle=0.0):
    """Give the recognizer equally spaced ink coordinates, excluding air travel."""
    ink = np.flatnonzero(trace.down[:-1])
    d = np.diff(trace.xy, axis=0)[ink]
    arc = np.r_[0., np.cumsum(np.linalg.norm(d, axis=1))]
    if len(ink) == 0 or not np.all(np.diff(arc) > 0):
        raise ValueError("no ink or zero-length ink interval")
    desired = np.linspace(0, arc[-1], 8)
    j = np.minimum(arc.searchsorted(desired, "right")-1, len(ink)-1)
    xy = trace.xy[ink[j]] + d[j] * ((desired - arc[j]) / np.diff(arc)[j])[:, None]
    c, s = math.cos(undo_angle), math.sin(undo_angle)
    return (xy - xy[0]) @ np.array([[c, -s], [s, c]])
