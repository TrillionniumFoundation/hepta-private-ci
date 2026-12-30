"""Pinned second-version trajectory scoring. The reference uses Bézier control polygons."""
import argparse
from dataclasses import astuple
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from . import pen_motion_v2 as motor
from . import pen_motion_reader as native


FREEZE = "f3695f08990a0c2cd8021b99aba2347829e80adc"
TOL = 1e-8
N = 32


def commands(held_out):
    if not held_out:
        return [motor.Command(100, 0, 80, 400, (0, 0), 0)]
    values = np.random.Generator(np.random.PCG64(2026123002)).random((32, 7))
    lo = np.array([48, -.68, 32, 100, -101, -89, -.14])
    hi = np.array([175, .68, 200, 920, 155, 149, .14])
    return [motor.Command(s, r, v, a, (x, y), k) for s, r, v, a, x, y, k in lo + values*(hi-lo)]


def norm(a):
    return np.linalg.norm(a, axis=-1)


def maximum(x):
    return float(np.max(x))


def polygons(digit, c, previous=False):
    # Independent tangent construction and complex-plane rotation.
    before = None
    bezier, down = [], []
    paths = [motor.base.POINTS[digit]]
    if not previous and str(digit) in motor.DELTA["strokes"]:
        paths = motor.DELTA["strokes"][str(digit)]
    for stroke in paths:
        raw = [complex(x+c.bend*(1-(2*y-1)**2), y) for x, y in stroke]
        if before is None:
            anchor = raw[0]
        z = [complex(*c.start) + (w-anchor)*c.size*complex(math.cos(c.angle), math.sin(c.angle))
             for w in raw]
        if before is not None:
            bezier.append([before, (2*before+z[0])/3, (before+2*z[0])/3, z[0]])
            down.append(False)
        m = [z[1] - z[0]]
        for a, b, d in zip(z, z[1:], z[2:]):
            left, right = b-a, d-b
            cos = (right*left.conjugate()).real / (abs(left)*abs(right))
            m.append(0 if cos < -.75 else (d-a)/2)
        m.append(z[-1] - z[-2])
        for a, b, ma, mb in zip(z, z[1:], m, m[1:]):
            bezier.append([a, a+ma/3, b-mb/3, b])
            down.append(True)
        before = z[-1]
    coeff = np.asarray(bezier)
    return np.stack([coeff.real, coeff.imag], axis=-1), down


def bezier(points, u):
    result = points[:, None]
    for _ in range(points.shape[1]-1):
        result = (1-u)*result[:, :, :-1] + u*result[:, :, 1:]
    return result[:, :, 0]


def stream(arr):
    return np.vstack([arr[:, :-1].reshape(-1, 2), arr[-1, -1]])


def reference(digit, c, previous=False):
    b, down = polygons(digit, c, previous)
    d = 3*np.diff(b, axis=1)
    dd = 2*np.diff(d, axis=1)
    d1, d2 = norm(d).max(axis=1), norm(dd).max(axis=1)
    h = np.maximum((15/8)*d1 / c.speed,
                   np.sqrt(((225/64)*d2 + 10/math.sqrt(3)*d1) / c.acceleration))
    time = np.linspace(0., 1., N+1)
    clock = np.polynomial.Polynomial([0, 0, 0, 10, -15, 6])
    u = clock(time)[None, :, None, None]
    du = clock.deriv(1)(time)[None, :, None]/h[:, None, None]
    ddu = clock.deriv(2)(time)[None, :, None]/h[:, None, None]**2
    xy = bezier(b, u)
    tangent = bezier(d, u)
    v = tangent*du
    a = bezier(dd, u)*du**2 + tangent*ddu
    return float(h.sum()), stream(xy), stream(v), stream(a), np.r_[np.repeat(down, N), False]


def endpoints(field, digit, mode):
    # Evaluate the actual decoder polynomial from both sides, including the
    # previous segment's endpoint suppressed in the right-continuous stream.
    n = field.lengths[digit]
    rows = field.table[digit, :n, :8].reshape(n, 4, 2)
    h = motor.timings(rows, field.command)[:, None]
    if mode == "half":
        h *= .5
    p0, v0, a0 = motor.evaluate(rows, 0., h, mode == "cubic")
    p1, v1, a1 = motor.evaluate(rows, 1., h, mode == "cubic")
    c = field.command
    return (maximum(norm(p1[:-1]-p0[1:]))/c.size,
            maximum(norm(np.vstack([v0, v1])))/c.speed,
            maximum(norm(np.vstack([a0, a1])))/c.acceleration)


def compare(trace, ref, field, digit, mode):
    c = field.command
    duration, xy, v, a, contact = ref
    jump, end_v, end_a = endpoints(field, digit, mode)
    return dict(start=float(norm(trace.xy[0] - c.start)),
                position=maximum(norm(trace.xy - xy))/c.size,
                duration=float(abs(trace.t[-1]/duration-1)),
                velocity=maximum(norm(trace.velocity - v))/c.speed,
                acceleration=maximum(norm(trace.acceleration - a))/c.acceleration,
                speed_ratio=maximum(norm(trace.velocity))/c.speed,
                acceleration_ratio=maximum(norm(trace.acceleration))/c.acceleration,
                junction_position=jump, junction_velocity=end_v, junction_acceleration=end_a,
                contact_errors=int(np.sum(contact != trace.down)))


def geometry(rows):
    limits = {k: TOL + int(k in ("speed_ratio", "acceleration_ratio")) for k in rows[0]}
    errors = {k: int(sum(row[k] > bound for row in rows)) for k, bound in limits.items()}
    return dict(n=len(rows),
                joint=sum(all(row[k] <= bound for k, bound in limits.items()) for row in rows),
                worst={k: max(row[k] for row in rows) for k in limits}, failed=errors)


def recognition(rows, labels, reader):
    results, hits = {}, {}
    for mode, packets in rows.items():
        y = np.asarray([pred[0] for pred in reader.read(packets)])
        hits[mode] = y == labels
        cm = np.zeros((10, 10), int)
        np.add.at(cm, (labels, y), 1)
        results[mode] = dict(n=len(y), correct=int(np.trace(cm)),
                             per_digit=np.diag(cm).tolist(), confusion=cm.tolist(),
                             prediction_sequence="".join(map(str, y)),
                             packet_sha256=native.sha(b"".join(packets)))
    pairs = {}
    for mode in ("previous", "stain"):
        new, other = hits["full"], hits[mode]
        pairs[mode] = dict(both=int(sum(new & other)), neither=int(sum(~new & ~other)),
                           v2_only=int(sum(new & ~other)), control_only=int(sum(~new & other)))
    return dict(results=results, full_against=pairs)


def run(reader, held):
    labels = []
    rows = {mode: [] for mode in ("full", "previous", "half", "cubic", "stain")}
    fails = dict(missing=0, passive=0)
    packets = {view: {mode: [] for mode in ("full", "previous", "stain")}
               for view in ("observed", "known_angle")}
    identical = 0
    durations = []
    frame_count = 0
    tests = commands(held)
    for c in tests:
        field, old = motor.Field(c), motor.Field(c, previous=True)
        for digit in range(10):
            labels.append(digit)
            oracle = reference(digit, c)
            for mode, records in rows.items():
                prior = mode == "previous"
                use = old if prior else field
                trace = motor.render(digit, use, "full" if prior else mode)
                truth = reference(digit, c, True) if prior else oracle
                records.append(compare(trace, truth, use, digit, mode))
                if mode == "full":
                    durations.append(float(trace.t[-1]))
                    frame_count += len(trace.t)
                    direct = motor.render(digit, use, "direct")
                    same = all(np.array_equal(x, y) for x, y in zip(astuple(trace), astuple(direct)))
                    if not same:
                        raise AssertionError("direct storage diverged")
                    identical += 1
                if mode in packets["observed"]:
                    for view, angle in (("observed", 0.), ("known_angle", c.angle)):
                        packets[view][mode].append(native.normalize(motor.eight(trace, angle)))
            for mode in fails:
                try:
                    motor.render(digit, field, mode)
                except motor.base.Silent:
                    fails[mode] += 1
    truth = np.array(labels)
    return dict(case_order="condition index, then digit 0 to 9",
                conditions=[astuple(c) for c in tests], frames=frame_count,
                duration_seconds=dict(min=min(durations), median=float(np.median(durations)),
                                      max=max(durations)),
                geometry={k: geometry(v) for k, v in rows.items()}, direct_equal=identical,
                incomplete=fails,
                recognition={k: recognition(v, truth, reader) for k, v in packets.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        reader = native.Reader(args.repo, Path(folder))
        canonical, held = run(reader, False), run(reader, True)
    report = dict(freeze_commit=FREEZE, numpy=np.__version__,
                  source_sha256={p.name: native.sha(p.read_bytes()) for p in map(
                      Path, (__file__, motor.__file__, motor.base.__file__, motor.refresh.__file__,
                             native.__file__))},
                  protocol_sha256={**motor.PINS, **motor.base.PINS}, native=reader.proof,
                  canonical=canonical, held_out=held)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
