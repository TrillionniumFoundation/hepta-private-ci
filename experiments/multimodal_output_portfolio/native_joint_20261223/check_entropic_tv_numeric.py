"""Independent high-precision review of the proposed F64 algorithm.
Rust compilation and crate tests are a separate verification step.
"""

import argparse
import itertools
import json
import math
from pathlib import Path
import random
import mpmath as mp

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
mp.mp.dps = 150


def candidate(eta, width, delta):
    if width == 0 or delta == 0:
        return 0.0
    if delta == 1:
        return width
    scaled = eta * width
    if math.isinf(scaled):
        value = width
    elif scaled <= 1e-6:
        correction = (1 - delta) * scaled * (0.5 + (1 - 2 * delta) * scaled / 6)
        leading = delta * width
        if leading == 0:
            units = (delta * 2.0**512) * (width * 2.0**562)
            value = math.ulp(0.0) if units * (1 + correction) >= 0.5 else 0.0
        else:
            value = leading * (1 + correction)
    else:
        log_excess = (
            math.log(math.expm1(scaled))
            if scaled <= math.log(2)
            else scaled + math.log1p(-math.exp(-scaled))
        )
        weighted = math.log(delta) + log_excess
        if weighted < -37:
            value = math.exp(weighted - math.log(eta))
        elif weighted <= 0:
            value = math.log1p(math.exp(weighted)) / eta
        else:
            value = (weighted + math.log1p(math.exp(-weighted))) / eta
    if not math.isfinite(value) or value <= 0:
        raise ValueError("unrepresentable")
    return min(value, width)


def reference(eta, width, delta):
    eta, width, delta = map(mp.mpf, (eta, width, delta))
    scaled = eta * width
    if scaled > 100000:
        # Neglected relative correction is below exp(-100000)/delta; every
        # input delta is a positive F64, so this is far beyond 150 digits.
        return width + mp.log(delta) / eta
    return mp.log1p(delta * mp.expm1(scaled)) / eta


smallest = math.ulp(0.0)
scales = [
    smallest,
    1e-300,
    1e-200,
    1e-100,
    1e-10,
    1e-6,
    1.0,
    1e6,
    1e100,
    1e200,
    1e300,
    float.fromhex("0x1.fffffffffffffp1023"),
]
deltas = [
    smallest,
    1e-300,
    1e-200,
    1e-100,
    1e-20,
    1e-6,
    0.001,
    0.1,
    0.5,
    math.nextafter(1.0, 0.0),
]
rows = list(itertools.product(scales, scales, deltas))
rng = random.Random(270626)
for _ in range(3000):
    rows.append(
        (
            10.0 ** rng.uniform(-300, 300),
            10.0 ** rng.uniform(-300, 300),
            10.0 ** rng.uniform(-300, 0),
        )
    )
for transition in [1e-6, math.log(2), 37.0, 700.0]:
    for point in [
        math.nextafter(transition, 0),
        transition,
        math.nextafter(transition, math.inf),
    ]:
        for delta in deltas:
            rows.append((1.0, point, delta))

failures = []
max_relative = 0.0
worst = None
rejections = 0
subnormal_results = 0
for eta, width, delta in rows:
    exact = reference(eta, width, delta)
    rounded = float(exact)
    try:
        actual = candidate(eta, width, delta)
    except (ValueError, OverflowError):
        rejections += 1
        if rounded > 0:
            failures.append(
                dict(
                    kind="rejection",
                    eta=eta,
                    width=width,
                    delta=delta,
                    reference=rounded,
                )
            )
        continue
    if rounded == 0:
        if actual > smallest:
            failures.append(
                dict(kind="underflow", eta=eta, width=width, delta=delta, actual=actual)
            )
        continue
    if rounded < float.fromhex("0x1.0p-1022"):
        subnormal_results += 1
        if abs(actual - rounded) > math.ulp(rounded):
            failures.append(
                dict(
                    kind="subnormal",
                    eta=eta,
                    width=width,
                    delta=delta,
                    actual=actual,
                    reference=rounded,
                )
            )
        continue
    relative = float(abs(mp.mpf(actual) - exact) / abs(exact))
    if relative > max_relative:
        max_relative = relative
        worst = dict(
            eta=eta, width=width, delta=delta, actual=actual, reference=str(exact)
        )
    if relative > 2e-12:
        failures.append(
            dict(
                kind="relative_error", error=relative, eta=eta, width=width, delta=delta
            )
        )

result = dict(
    kind="high_precision_check_of_F64_algorithm_before_Rust_execution",
    cases=len(rows),
    reference_precision_decimal_digits=mp.mp.dps,
    max_relative_error_normal_results=max_relative,
    underflow_rejections=rejections,
    subnormal_results=subnormal_results,
    failure_count=len(failures),
    failures=failures[:20],
    worst_normal_case=worst,
)
args.output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
if failures:
    raise SystemExit(1)
