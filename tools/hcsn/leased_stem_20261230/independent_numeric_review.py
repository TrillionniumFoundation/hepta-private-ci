"""Independent ODE review of the frozen-input HCSN coefficient map.

The high-precision oracle exponentiates an augmented generator. It does not
reuse the implementation's divided-difference or steady-offset formula.
SciPy is diagnostic because its near-repeated-root result can be inaccurate.
This tests real-number formulas and finite samples, not universal FP proofs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.linalg import expm
from scipy.optimize import brentq

from .model import affine_coefficients


KEYS = ("db", "g", "rb", "da", "ra")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generator_mp(call, put, hit):
    c, p, h = map(mp.mpf, (float(call), float(put), float(hit)))
    return mp.matrix([
        [-mp.mpf(3)/4, mp.mpf(3)*h/16, mp.mpf(3)*(3*c+9*p)/64],
        [0, -(mp.mpf(1)/2+h), mp.mpf(1)/2],
        [0, 0, 0],
    ])


def select_coefficients(matrix):
    return np.array([float(matrix[i, j]) for i, j in
                     ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2))])


def review():
    started = time.monotonic()
    model_path = Path(__file__).with_name("model.py")
    model_sha = sha256(model_path)
    mp.mp.dps = 100
    root = brentq(lambda y: (.625+.5*y)*np.exp(-2*y)-.25, 0, 5, xtol=5e-15)
    near = .825-root
    near_drives = near + np.array([-1e-12, -1e-15, -2e-16, -1e-16, 0,
                                   1e-16, 2e-16, 1e-15, 1e-12])
    drives = np.unique(np.r_[np.linspace(-50, 50, 101),
                            [-1e3, -.5, 0, .824999999999, .825, .825000000001, 1, 1e3],
                            near_drives])
    durations = np.array([np.nextafter(0., 1.), 1e-320, 1e-300, 1e-200, 1e-100,
                          1e-20, 1e-16, 1e-12, 1e-8, .05, .1, 1, 10, 100, 1e3,
                          1e6, 1e300])
    minimum = {key: 1. for key in KEYS}
    row_excess = dict(boundary=-1., ready=-1.)
    scipy_worst = dict(absolute_error=0.)
    scipy_count = 0
    for duration in durations:
        q = affine_coefficients(drives, np.zeros_like(drives), duration, duration)
        assert all(np.isfinite(value).all() for value in q.values())
        for key in KEYS:
            minimum[key] = min(minimum[key], float(np.min(q[key])))
        row_excess["boundary"] = max(row_excess["boundary"],
                                     float(np.max(q["db"]+q["g"]+q["rb"]-1)))
        row_excess["ready"] = max(row_excess["ready"],
                                  float(np.max(q["da"]+q["ra"]-1)))
        if 1e-12 <= duration <= 1e3:
            for index, drive in enumerate(drives):
                generator = np.array(generator_mp(q["call"][index], q["put"][index],
                                                   q["hit"][index]).tolist(), dtype=float)
                reference = select_coefficients(expm(float(duration)*generator))
                actual = np.array([q[key][index] for key in KEYS])
                error = float(np.max(abs(actual-reference)))
                if error > scipy_worst["absolute_error"]:
                    scipy_worst = dict(absolute_error=error, drive=float(drive),
                                       duration=float(duration), actual=actual.tolist(),
                                       scipy=reference.tolist())
                scipy_count += 1
    assert min(minimum.values()) >= 0
    assert max(row_excess.values()) <= 4*np.finfo(float).eps

    # Independently resolve repeated roots, tiny steps, saturation and extremes.
    oracle_drives = np.unique(np.r_[near_drives, [-1e3, -5, 0, .825, 2, 1e3]])
    oracle_durations = [np.nextafter(0., 1.), 1e-320, 1e-300, 1e-16, 1e-12,
                        1e-8, .05, 1, 10, 100, 1e3]
    mp_worst = dict(absolute_error=0.)
    mp_count = 0
    for duration in oracle_durations:
        q = affine_coefficients(oracle_drives, np.zeros_like(oracle_drives), duration, duration)
        for index, drive in enumerate(oracle_drives):
            matrix = mp.expm(mp.mpf(float(duration))*generator_mp(
                q["call"][index], q["put"][index], q["hit"][index]))
            reference = select_coefficients(matrix)
            actual = np.array([q[key][index] for key in KEYS])
            error = float(np.max(abs(actual-reference)))
            if error > mp_worst["absolute_error"]:
                mp_worst = dict(absolute_error=error, drive=float(drive),
                                duration=float(duration), actual=actual.tolist(),
                                high_precision=reference.tolist())
            mp_count += 1
    assert mp_worst["absolute_error"] <= 8*np.finfo(float).eps

    # RK4 operates on the original differential equations, with corner states.
    rk_drives = np.unique(np.r_[np.linspace(-8, 8, 33), near_drives])
    corners = np.array([[0., 0.], [0., 1.], [1., 0.], [1., 1.], [.237, .821]])
    rk_worst = 0.
    rk_cases = 0
    for duration in (.05, 1., 10.):
        q = affine_coefficients(rk_drives, np.zeros_like(rk_drives), duration, duration)
        c, p, h = (q[key][:, None] for key in ("call", "put", "hit"))

        def derivative(value):
            boundary, ready = value[..., 0], value[..., 1]
            return np.stack((.75*((3*c+9*p)/16+.25*h*ready-boundary),
                             .5*(1-ready)-h*ready), axis=-1)

        state = np.broadcast_to(corners, (len(rk_drives), *corners.shape)).copy()
        dt = duration/4096
        for _ in range(4096):
            k1 = derivative(state)
            k2 = derivative(state+dt*k1/2)
            k3 = derivative(state+dt*k2/2)
            k4 = derivative(state+dt*k3)
            state += dt*(k1+2*k2+2*k3+k4)/6
        expected = np.stack((q["db"][:, None]*corners[:, 0]
                             + q["g"][:, None]*corners[:, 1]+q["rb"][:, None],
                             q["da"][:, None]*corners[:, 1]+q["ra"][:, None]), axis=-1)
        rk_worst = max(rk_worst, float(np.max(abs(state-expected))))
        rk_cases += len(rk_drives)*len(corners)
    assert rk_worst <= 5e-12
    assert model_sha == sha256(model_path), "model changed during independent review"
    return dict(
        schema="hepta.hcsn.affine-independent-numerics.v1",
        reviewed_model_sha256=model_sha, review_source_sha256=sha256(Path(__file__)),
        environment=dict(numpy=np.__version__, scipy=scipy.__version__, mpmath=mp.__version__),
        coefficients=dict(cases=len(drives)*len(durations), drives=len(drives),
                          duration_min=float(durations[0]), duration_max=float(durations[-1]),
                          minimum=minimum, max_row_sum_excess=row_excess),
        high_precision_matrix_exponential=dict(decimal_digits=100, cases=mp_count, worst=mp_worst),
        independent_rk4=dict(cases=rk_cases, substeps=4096, max_absolute_error=rk_worst),
        scipy_diagnostic=dict(cases=scipy_count, worst=scipy_worst,
                              used_as_acceptance_oracle=False,
                              limitation="near-repeated-root SciPy result requires high-precision arbitration"),
        passed=True, wall_seconds=time.monotonic()-started,
        scope="frozen scalar gates; finite samples; no global network or universal FP theorem",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path,
                        default=Path(__file__).with_name("INDEPENDENT_NUMERICS.json"))
    args = parser.parse_args()
    receipt = review()
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
