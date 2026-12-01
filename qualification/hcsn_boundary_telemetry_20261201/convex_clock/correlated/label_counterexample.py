"""Exact two-coordinate counterexamples to unmarked-exit convex likelihoods.

No discretized paths, neural training, or random sampling are used. The drift
is zero and covariance is the identity, a valid special case of fixed SPD noise.
"""

import hashlib
import json
from pathlib import Path
import platform

import mpmath as mp

mp.mp.dps = 60


def survival(x, time=mp.mpf(1)):
    return mp.erf(x / mp.sqrt(2 * time))


def first_hit(x, time=mp.mpf(1)):
    return x * mp.exp(-x * x / (2 * time)) / mp.sqrt(2 * mp.pi * time**3)


def probabilities(point):
    x, y = map(mp.mpf, point)
    sx, sy = survival(x), survival(y)
    face_x = first_hit(x) * sy
    face_y = first_hit(y) * sx
    return dict(marked_face_1=face_x, marked_face_2=face_y,
                unmarked_exit_time=face_x + face_y,
                right_survival=sx * sy, union_hit_bit=1 - sx * sy)


def main():
    left, right, middle = (1, 9), (9, 1), (5, 5)
    observations = {name: probabilities(point) for name, point in
                    (("left", left), ("right", right), ("middle", middle))}
    rows = {}
    for label in observations["left"]:
        logs = {key: -mp.log(value[label]) for key, value in observations.items()}
        gap = logs["middle"] - (logs["left"] + logs["right"]) / 2
        rows[label] = dict(probability_or_density={key: float(value[label]) for key, value in observations.items()},
                           negative_log={key: float(value) for key, value in logs.items()},
                           convex_midpoint_violation=float(gap),
                           high_precision_gap=mp.nstr(gap, 50))
    assert rows["unmarked_exit_time"]["convex_midpoint_violation"] > 9
    assert rows["union_hit_bit"]["convex_midpoint_violation"] > 10
    assert rows["marked_face_1"]["convex_midpoint_violation"] < 0
    assert rows["marked_face_2"]["convex_midpoint_violation"] < 0
    assert rows["right_survival"]["convex_midpoint_violation"] < 0

    # Even one-coordinate exact first-passage NLL is not convex in unknown variance.
    # At t=x=1 and zero drift: NLL(v)=.5 log(2 pi v)+.5/v.
    def unknown_variance_nll(variance):
        return mp.log(2 * mp.pi * variance) / 2 + 1 / (2 * variance)
    variance_gap = unknown_variance_nll(4) - (
        unknown_variance_nll(mp.mpf("3.8")) + unknown_variance_nll(mp.mpf("4.2"))) / 2
    variance_hessian = -mp.mpf(1) / 64
    assert variance_gap > 0 and variance_hessian < 0
    result = dict(scope="Unconditional exact-time/face observations and right censoring at t=1.",
                  covariance=[[1, 0], [0, 1]], drift=[0, 0],
                  initial_left=left, initial_right=right, initial_midpoint=middle,
                  labels=rows,
                  unknown_variance=dict(variance=4, exact_second_derivative=float(variance_hessian),
                                        left=3.8, right=4.2, midpoint_violation=float(variance_gap)),
                  environment=dict(python=platform.python_version(), mpmath=mp.__version__, decimal_precision=mp.mp.dps),
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    Path(__file__).with_name("label_counterexample_results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
