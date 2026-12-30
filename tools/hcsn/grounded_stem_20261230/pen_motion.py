"""One-shot HCSN-conditioned continuous pen motion, numeric coordinates only."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from . import refresh


HERE = Path(__file__).resolve().parent
PINS = {
    "PEN_MOTION_PROTOCOL.md": "e47ec0718adf0d0f592554656a6a3289fff5053a3c45e0e38e18c229b8aba45e",
    "pen_motion_weights.json": "bb70387395103d19f8d4b6e5597da843cb6245af6ccfd1100d3a34b35e01fa5c",
}
for name, expected in PINS.items():
    if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != expected:
        raise ValueError("changed protocol or control-point weights")
POINTS = json.loads((HERE / "pen_motion_weights.json").read_bytes())["points"]
LENGTHS = np.array([len(row) for row in POINTS])
FIELD = np.zeros((10, int(max(LENGTHS)), 2), dtype=np.float64)
for index, row in enumerate(POINTS):
    FIELD[index, :len(row)] = row
FIELD.flags.writeable = False
LENGTHS.flags.writeable = False


@dataclass(frozen=True)
class Motion:
    size: float
    angle: float
    speed: float
    start: tuple
    bend: float

    def __post_init__(self):
        if not (len(self.start) == 2 and self.size > 0 and self.speed > 0 and
                np.isfinite([self.size, self.angle, self.speed, *self.start, self.bend]).all()):
            raise ValueError("kinematics")


class Silent(ValueError):
    """No unambiguous command was retained on this tick."""


def bank_read(state):
    weights = np.array([int(x > 0.2) for x in state])
    if np.sum(weights) != 1:
        raise Silent("one active command required")
    n = int(weights @ LENGTHS)
    return (weights @ FIELD.reshape(10, -1)).reshape(-1, 2)[:n]


def geometry(points, bend):
    p = points.copy()
    y = p[:, 1]
    p[:, 0] += 4 * bend * y * (1 - y)
    d = np.diff(p, axis=0)
    tangents = np.empty_like(p)
    tangents[0], tangents[-1] = d[0], d[-1]
    turn = (d[:-1] * d[1:]).sum(1)
    threshold = -0.75 * np.linalg.norm(d[:-1], axis=1) * np.linalg.norm(d[1:], axis=1)
    tangents[1:-1] = np.where((turn < threshold)[:, None], 0, (d[:-1] + d[1:]) * 0.5)
    return p, tangents


def cubic(p, slopes, t):
    i = np.minimum(np.floor(t).astype(int), len(p) - 2)
    v = np.asarray(t - i)[..., None]
    # Horner form of each Hermite cubic.
    a = p[i]
    b = slopes[i]
    delta = p[i + 1] - a
    c = 3 * delta - 2 * b - slopes[i + 1]
    d = -2 * delta + b + slopes[i + 1]
    return a + v * (b + v * (c + v * d))


class Writer:
    """The command is consumed once. The running HCSN state selects each frame."""

    def __init__(self, digit, motion, mode="full"):
        if type(digit) is not int or not 0 <= digit <= 9:
            raise ValueError("digit")
        if mode not in ("full", "linear", "uniform", "direct", "missing", "reset", "passive"):
            raise ValueError("mode")
        self.mode = mode
        self.motion = motion
        onehot = [float(i == digit and mode != "missing") for i in range(10)]
        self.state = (onehot if mode == "direct" else
                      [refresh.step(0.0, pulse) for pulse in onehot])
        p, m = geometry(bank_read(self.state), motion.bend)
        self.end = len(p) - 1
        self.parameters = np.linspace(0, self.end, self.end * 512 + 1)
        if mode == "linear":
            self.parameters = np.arange(len(p), dtype=float)
            positions = p
        else:
            positions = cubic(p, m, self.parameters)
        ds = np.linalg.norm(np.diff(positions, axis=0), axis=1)
        self.distance = np.r_[0, np.cumsum(ds)]
        self.seconds = float(self.distance[-1] * motion.size / motion.speed)
        self.ticks = 0
        self.last_t = 0.0

    def sample(self, elapsed):
        if not self.last_t <= elapsed <= self.seconds:
            raise ValueError("time outside monotone stroke")
        if self.ticks and self.mode != "direct":
            if self.mode == "reset":
                self.state = [0.0] * 10
            elif self.mode == "passive":
                self.state = [refresh.transition(v, 0.0, 0.2, feedback=False) for v in self.state]
            else:
                self.state = [refresh.step(v, 0.0) for v in self.state]
        self.ticks += 1
        self.last_t = elapsed
        p, slopes = geometry(bank_read(self.state), self.motion.bend)
        f = elapsed / self.seconds
        t = (f * self.end if self.mode == "uniform" else
             np.interp(f * self.distance[-1], self.distance, self.parameters))
        if self.mode == "linear":
            i = min(int(t), self.end - 1)
            pos = p[i] + (p[i + 1] - p[i]) * (t - i)
        else:
            pos = cubic(p, slopes, np.asarray(t))
        x, y = (pos - p[0]) * self.motion.size
        c, s = math.cos(self.motion.angle), math.sin(self.motion.angle)
        absolute = np.array([x * c - y * s, y * c + x * s]) + self.motion.start
        return absolute, float(t)


def render(digit, motion, count=41, mode="full"):
    if type(count) is not int or count < 2:
        raise ValueError("sample count")
    writer = Writer(digit, motion, mode)
    times = np.linspace(0.0, writer.seconds, count)
    trajectory, parameters = zip(*(writer.sample(t) for t in times))
    return times, np.stack(trajectory), np.array(parameters)
