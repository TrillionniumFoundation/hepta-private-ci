"""Independent high-precision checks of binary64 passage primitive repairs."""

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import mpmath as mp
import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    raise FileExistsError("preserve prior evidence; choose a fresh output path")
sys.path.insert(0, str(ROOT))
import moving_boundary as nb
import torch_boundary as tb

mp.mp.dps = 120
torch.set_num_threads(1)
started = time.perf_counter()


def reference(x, a, s, t, q):
    root = mp.sqrt(a * a + 2 * q * s * s)
    scale = s * mp.sqrt(t)
    f = mp.ncdf(-(x + a * t) / scale) + mp.exp(-2 * a * x / (s * s)) * mp.ncdf(
        -(x - a * t) / scale
    )
    g = mp.exp(-(a + root) * x / (s * s)) * mp.ncdf(-(x - root * t) / scale) + mp.exp(
        (root - a) * x / (s * s)
    ) * mp.ncdf(-(x + root * t) / scale)
    return f, g


records = []
cases = [(0.2, -0.2, s, 1.0, 0.7) for s in [1e-3, 1e-5, 1e-7, 1e-9, 1e-10]]
cases += [
    (0.3, -0.1, 0.2, 2.0, 0.7),
    (0.06, 0.4, 0.3, 0.5, 0.7),
    (1.0, -0.8, 0.5, 0.8, 0.7),
    (0.2, 0.0, 0.1, 4.0, 0.7),
]
for case in cases:
    xx, aa, ss = [
        torch.tensor(v, dtype=torch.float64, requires_grad=True) for v in case[:3]
    ]
    tt = torch.tensor(case[3], dtype=torch.float64)
    observed = [
        tb.hit_and_survival(xx, aa, ss, tt)[0],
        tb.discounted_hit(xx, aa, ss, tt, case[4]),
    ]
    gradients = [
        torch.autograd.grad(v, (xx, aa, ss), retain_graph=True) for v in observed
    ]
    args = list(map(mp.mpf, case))
    expected = reference(*args)
    expected_gradient = []
    for channel in [0, 1]:
        row = []
        for j in range(3):

            def evaluate(v):
                parameters = args.copy()
                parameters[j] = v
                return reference(*parameters)[channel]

            row.append(mp.diff(evaluate, args[j]))
        expected_gradient.append(row)
    record = {
        "inputs": case,
        "torch_values": [v.item() for v in observed],
        "numpy_values": [
            float(nb.hit_and_survival(*case[:4])[0]),
            float(nb.discounted_hit(*case)),
        ],
        "reference_values": [mp.nstr(v, 100) for v in expected],
        "torch_gradients": [[v.item() for v in row] for row in gradients],
        "reference_gradients": [
            [mp.nstr(v, 100) for v in row] for row in expected_gradient
        ],
        "maximum_value_absolute_error": max(
            abs(v.item() - float(e)) for v, e in zip(observed, expected)
        ),
        "maximum_gradient_scaled_error": max(
            abs(v.item() - float(e)) / (1 + abs(float(e)))
            for row, erow in zip(gradients, expected_gradient)
            for v, e in zip(row, erow)
        ),
    }
    records.append(record)

special = []
for z in np.r_[
    np.linspace(0, 15.9, 20), [15.999999, 16.0, 16.000001], np.geomspace(16.1, 1e12, 24)
]:
    v = torch.tensor(z, dtype=torch.float64, requires_grad=True)
    observed = tb._log_erfcx_nonnegative(v)
    derivative = torch.autograd.grad(observed, v)[0]
    expected = mp.log(mp.exp(mp.mpf(float(z)) ** 2) * mp.erfc(mp.mpf(float(z))))
    expected_d = mp.diff(lambda x: mp.log(mp.exp(x * x) * mp.erfc(x)), mp.mpf(float(z)))
    special.append(
        {
            "argument": float(z),
            "value_absolute_error": abs(observed.item() - float(expected)),
            "derivative_absolute_error": abs(derivative.item() - float(expected_d)),
            "derivative_relative_error": abs(
                (derivative.item() - float(expected_d)) / float(expected_d)
            ),
        }
    )

rejections = []
for sigma in [1e-100, 1e-200]:
    for name, call in [
        (
            "numpy",
            lambda: nb.first_passage([0, 1], [0, 0], 0.2, -0.2, sigma, discount=0.7),
        ),
        (
            "torch",
            lambda: tb.MovingBoundary([0, 1], discount=0.7)(
                torch.zeros(2, dtype=torch.float64), 0.2, -0.2, sigma
            ),
        ),
    ]:
        try:
            call()
            rejections.append(
                {"implementation": name, "sigma": sigma, "rejected": False}
            )
        except ArithmeticError as error:
            rejections.append(
                {
                    "implementation": name,
                    "sigma": sigma,
                    "rejected": True,
                    "message": str(error),
                }
            )

report = {
    "schema": "hepta.hcsn.extreme-diffusion-repair-review.v1",
    "source_sha256": {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in [
            "moving_boundary.py",
            "torch_boundary.py",
            "test_moving_boundary.py",
            "test_torch_boundary.py",
        ]
    },
    "mpmath_decimal_digits": mp.mp.dps,
    "arithmetic_guard": {
        "min_sigma_and_diffusion_scale": nb.MIN_DIFFUSION_SCALE,
        "max_sigma_scale_and_standardized_arguments": nb.MAX_STANDARDIZED_ARGUMENT,
        "meaning": "Arithmetic guard only, not a uniform error theorem. No diffusion clamping.",
    },
    "primitive_checks": records,
    "log_erfcx_checks": special,
    "rejections": rejections,
    "maximum_value_absolute_error": max(
        r["maximum_value_absolute_error"] for r in records
    ),
    "maximum_gradient_scaled_error": max(
        r["maximum_gradient_scaled_error"] for r in records
    ),
    "maximum_log_erfcx_derivative_relative_error": max(
        r["derivative_relative_error"] for r in special
    ),
    "wall_seconds": time.perf_counter() - started,
}
report["passed"] = (
    report["maximum_value_absolute_error"] < 2e-14
    and report["maximum_gradient_scaled_error"] < 2e-12
    and report["maximum_log_erfcx_derivative_relative_error"] < 1e-11
    and all(r["rejected"] for r in rejections)
)
out = args.output
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
print(
    json.dumps(
        {
            k: v
            for k, v in report.items()
            if k not in ["primitive_checks", "log_erfcx_checks", "rejections"]
        },
        indent=2,
    )
)
if not report["passed"]:
    raise SystemExit(1)
