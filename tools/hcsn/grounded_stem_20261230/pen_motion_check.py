"""Independent arc-length reference, control ablations and pinned Rust recognition."""
import argparse
from itertools import product
import json
import math
from pathlib import Path
import tempfile

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.interpolate import CubicHermiteSpline
from scipy.optimize import brentq

from . import pen_motion as motion
from . import pen_motion_reader as native


class Oracle:
    def __init__(self, digit, command):
        self.command = command
        p = np.array(motion.POINTS[digit])
        p[:, 0] += command.bend * (1 - (2 * p[:, 1] - 1)**2)
        v = [p[1] - p[0]]
        for a, b, c in zip(p[:-2], p[1:-1], p[2:]):
            cosine = (c - b) @ (b - a) / math.dist(b, c) / math.dist(a, b)
            v.append((c - a) / 2 if cosine >= -0.75 else np.zeros(2))
        v.append(p[-1] - p[-2])
        self.curve = CubicHermiteSpline(np.arange(len(p)), p, np.array(v))
        self.p0 = p[0]
        self.d = self.curve.derivative().c.tolist()
        self.n = len(p) - 1
        self.total = np.cumsum([0.] + [self.partial(i, 1.) for i in range(self.n)])
        self.duration = command.size * self.total[-1] / command.speed

    def partial(self, i, end):
        (a, b), (c, d), (e, f) = [j[i] for j in self.d]
        def norm(t):
            return math.hypot((a*t + c)*t + e, (b*t + d)*t + f)
        return quad(norm, 0., end, epsabs=1e-11, epsrel=1e-11, limit=100)[0]

    def inverse(self, target):
        if target <= 0:
            return 0.
        if target >= self.total[-1]:
            return float(self.n)
        i = int(np.searchsorted(self.total, target) - 1)
        return i + brentq(lambda u: self.total[i] + self.partial(i, u) - target,
                          0., 1., xtol=2e-13)

    def arc(self, t):
        i = min(int(t), self.n - 1)
        return self.total[i] + self.partial(i, t - i)

    def positions(self, count):
        ts = [self.inverse(v) for v in np.linspace(0, self.total[-1], count)]
        p = self.curve(ts) - self.p0
        theta = self.command.angle
        rot = np.array([[math.cos(theta), math.sin(theta)], [-math.sin(theta), math.cos(theta)]])
        return self.command.start + self.command.size * (p @ rot)


def cases(holdout):
    for digit in range(10):
        if not holdout:
            yield digit, motion.Motion(100, 0, 80, (0, 0), 0)
            continue
        combinations = product((63, 147), (-0.49, 0.37), (29, 143), ((17.25, 62.5), (-84, 42.125)))
        for i, fields in enumerate(combinations):
            yield digit, motion.Motion(*fields, 0.12 * math.sin(1.1 * (i + 1)))


def summary(metrics):
    measures = np.array(metrics)
    passed = measures <= np.array([0.001, 0.001, 1e-8, 0.01])
    return dict(n=len(measures), jointly_passed=int(passed.all(1).sum()),
                count_per_test=passed.sum(0).tolist(), worst=measures.max(0).tolist(),
                median= np.median(measures, axis=0).tolist())


def classify(reader, raw, labels):
    predictions = reader.read(raw)
    predicted = np.array([p[0] for p in predictions])
    cm = np.zeros((10, 10), dtype=int)
    np.add.at(cm, (labels, predicted), 1)
    return dict(total=len(raw), correct=int(np.trace(cm)), confusion=cm.tolist(),
                class_sequence="".join(map(str, predicted)), packet_sha256=native.sha(b"".join(raw)))


def run(reader, holdout):
    metrics = {name: [] for name in ("full", "linear", "uniform", "direct")}
    missing = {name: 0 for name in ("missing", "reset", "passive")}
    labels, rotated, canonical, samples, unique = [], [], [], [], set()
    for digit, c in cases(holdout):
        ref = Oracle(digit, c)
        target = ref.positions(41)
        for mode in metrics:
            times, positions, t = motion.render(digit, c, 41, mode)
            if mode == "full":
                first = positions
                unique.add(native.sha(positions.tobytes()))
                if len(samples) < 10 and digit == len(samples):
                    samples.append(dict(digit=digit, motion=c.__dict__,
                                        txy=np.column_stack([times, positions]).round(9).tolist()))
            elif mode == "direct" and not np.array_equal(positions, first):
                raise AssertionError("explicit command control disagrees")
            error = np.linalg.norm(positions - target, axis=1).max() / c.size
            duration = abs(times[-1] / ref.duration - 1)
            start = math.dist(positions[0], c.start)
            if mode == "linear":
                p = ref.curve(np.arange(ref.n + 1))
                lengths = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
                arc = np.interp(t, np.arange(ref.n + 1), lengths)
            else:
                arc = np.asarray([ref.arc(z) for z in t])
            speed_error = abs(np.diff(arc) * c.size / np.diff(times) / c.speed - 1).max()
            metrics[mode].append([error, duration, start, speed_error])
        for mode in missing:
            try:
                motion.render(digit, c, 41, mode)
            except motion.Silent:
                missing[mode] += 1
        _, points, _ = motion.render(digit, c, 8)
        labels.append(digit)
        rotated.append(native.normalize(points))
        a = c.angle
        inv = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        canonical.append(native.normalize((points - c.start) @ inv))
    report = dict(
        geometry={key: summary(records) for key, records in metrics.items()},
        incomplete=missing, distinct_coordinate_sequences=len(unique),
        observed_rotation=classify(reader, rotated, labels),
        known_rotation_removed=classify(reader, canonical, labels),
    )
    return report, samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--examples", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        reader = native.Reader(args.repo, Path(folder))
        canonical, _ = run(reader, False)
        held, examples = run(reader, True)
    if args.examples:
        with args.examples.open("x") as f:
            json.dump(examples, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            f.write("\n")
    report = dict(
        freeze_commit="db85083b138e21d7125345f657ef2b5465a6df54",
        numeric_environment=dict(numpy=np.__version__, scipy=scipy.__version__),
        source_sha256={p.name: native.sha(p.read_bytes()) for p in map(
            Path, (__file__, motion.__file__, motion.refresh.__file__, native.__file__))},
        protocol_sha256=motion.PINS, native=reader.proof,
        fields=["max_position_error_over_size", "relative_duration_error",
                "start_error", "max_relative_arc_speed_error"],
        canonical=canonical, held_out=held,
    )
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
