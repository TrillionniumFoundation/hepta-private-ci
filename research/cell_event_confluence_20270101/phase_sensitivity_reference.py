"""One legal Phase model and one reachable state pair; no parameter sweep.

Fraction evaluates the real Taylor32 map and explicit binary64 rounding.
This is a source-derived arithmetic reference, not a Rust/HIA execution.
"""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct


def norm(values):
    total = sum(values, F(0))
    assert total > 0
    return [x / total for x in values]


def tv(left, right):
    return sum((abs(a - b) for a, b in zip(left, right)), F(0)) / 2


def binary64(value):
    """Exact round-to-nearest, ties-to-even for these nonnegative values."""
    assert value >= 0
    if not value:
        return F(0)
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    power = F(2) ** exponent
    if value < power:
        exponent -= 1
    spacing = F(2) ** max(exponent - 52, -1074)
    scaled = value / spacing
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = 2 * remainder
    if twice > scaled.denominator or (twice == scaled.denominator and integer % 2):
        integer += 1
    rounded = integer * spacing
    assert rounded <= F(2) ** 1023
    return rounded


def normalize64(values):
    total = F(0)
    for value in values:
        total = binary64(total + value)
    assert total > 0
    return [binary64(value / total) for value in values]


def weights32(a, rounded=False):
    assert 0 <= a <= F(1, 2)
    rounding = binary64 if rounded else lambda x: x
    weights = [F(1), F(0), F(0), F(0)]
    term = F(1)
    for n in range(1, 33):
        term = rounding(term * rounding(a / n))
        weights[n % 4] = rounding(weights[n % 4] + term)
    return normalize64(weights) if rounded else norm(weights)


def propagate(prior, elapsed_micros, rounded=False):
    if elapsed_micros == 0:
        return prior.copy()
    rounding = binary64 if rounded else lambda x: x
    a = rounding(rounding(F(1) * elapsed_micros) / 1_000_000)
    weights = weights32(a, rounded)
    prediction = [F(0)] * 4
    for j in range(4):
        for i in range(4):
            product = rounding(prior[i] * weights[(j + 4 - i) % 4])
            prediction[j] = rounding(prediction[j] + product)
    return normalize64(prediction) if rounded else norm(prediction)


def observed(prior, likelihood, rounded=False):
    values = [p * g for p, g in zip(prior, likelihood)]
    return normalize64([binary64(x) for x in values]) if rounded else norm(values)


def record_vector(values):
    return {"fractions": [str(x) for x in values],
            "decimal": [float(x) for x in values],
            "sum_as_exact_real": str(sum(values, F(0)))}


def f32_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


uniform = [F(1, 4)] * 4
emissions = [
    [[F(1, 4), F(1, 4), F(3, 4), F(3, 4)],
     [F(3, 4), F(3, 4), F(1, 4), F(1, 4)]],
    [[F(1, 8), F(1, 8), F(7, 8), F(7, 8)],
     [F(7, 8), F(7, 8), F(1, 8), F(1, 8)]],
]
floor = F(1, 2**24)
for sensor in emissions:
    assert all(floor <= x <= 1 - floor for row in sensor for x in row)
    assert all(sensor[0][i] + sensor[1][i] == 1 for i in range(4))
    assert sensor[0][0] == sensor[0][1] == sensor[1][2] == sensor[1][3]
    assert sensor[0][2] == sensor[0][3] == sensor[1][0] == sensor[1][1]

p = observed(uniform, emissions[0][0])
q = observed(uniform, emissions[1][0])
assert p == [F(1, 8), F(1, 8), F(3, 8), F(3, 8)]
assert q == [F(1, 16), F(1, 16), F(7, 16), F(7, 16)]
assert observed(uniform, emissions[0][0], True) == p
assert observed(uniform, emissions[1][0], True) == q
likelihood = emissions[0][1]
before = tv(p, q)
zero_after = tv(observed(p, likelihood), observed(q, likelihood))
assert before == F(1, 8) and zero_after == F(1, 5)
a = F(1, 1_000_000)
lower_bound = F(1, 5) - 6 * a
assert lower_bound > before
real_p = observed(propagate(p, 1), likelihood)
real_q = observed(propagate(q, 1), likelihood)
real_after = tv(real_p, real_q)
assert real_after >= lower_bound > before
w = weights32(a)
rows = [[w[(j - i) % 4] for j in range(4)] for i in range(4)]
tau = max(tv(left, right) for left in rows for right in rows)

rounded_cases = []
for elapsed in (0, 1):
    after_p = observed(propagate(p, elapsed, True), likelihood, True)
    after_q = observed(propagate(q, elapsed, True), likelihood, True)
    raw_distance = tv(after_p, after_q)
    renormalized_distance = tv(norm(after_p), norm(after_q))
    assert raw_distance > before and renormalized_distance > before
    rounded_cases.append({
        "elapsed_micros": elapsed,
        "owner_successor_legal": elapsed == 1,
        "p": record_vector(after_p), "q": record_vector(after_q),
        "raw_half_l1_exact": str(raw_distance),
        "exact_renormalized_tv": str(renormalized_distance),
        "gain_raw_half_l1": float(raw_distance / before),
        "expands": True,
    })

model = {
    "schema": "hepta.phase-belief.numeric.v1", "rate_bits": f32_bits(1.0),
    "emission_bits": [[[f32_bits(float(x)) for x in row] for row in sensor]
                      for sensor in emissions],
    "max_gap_micros": 1, "forecast_horizon_micros": 0,
}
result = {
    "schema": "hepta.phase-sensitivity.fixed-counterexample.v1",
    "baseline": "c163eab353dd98356bfe4a7c7d5dd99355f91943",
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "actual_rust_executed": False, "native_hia_executed": False,
    "parameter_sweep": False, "model_count": 1, "reachable_prior_pair_count": 1,
    "arithmetic_scope": "Exact real Taylor32 and source-order IEEE binary64 rounding reference; no machine binary called.",
    "model": model,
    "first_events": {"sequence": 1, "monotonic_micros": 1,
                     "left_drive_q24": [-2**24, 0, 0, 0],
                     "right_drive_q24": [0, -2**24, 0, 0]},
    "common_successor": {"sequence": 2, "monotonic_micros": 2,
                         "drive_q24": [2**24, 0, 0, 0]},
    "prior_p": record_vector(p), "prior_q": record_vector(q),
    "likelihood": [str(x) for x in likelihood], "prior_tv": str(before),
    "zero_elapsed_real_tv": str(zero_after),
    "positive_elapsed_real_tv": str(real_after),
    "positive_elapsed_real_tv_decimal": float(real_after),
    "positive_elapsed_real_gain": float(real_after / before),
    "positive_elapsed_analytic_lower_bound": str(lower_bound),
    "tau_real_taylor32": str(tau), "likelihood_ratio": 3,
    "tau_times_likelihood_ratio_decimal": float(3 * tau),
    "global_two_sensor_likelihood_ratio_bound": (2**24 - 1)**2,
    "rounded_reference_cases": rounded_cases,
}
destination = Path(__file__).with_name("PHASE_SENSITIVITY_REFERENCE.json")
destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"status": "PASSED", "result": destination.name,
                  "prior_tv": str(before), "lower_bound": str(lower_bound),
                  "real_tv": float(real_after), "gain": float(real_after / before),
                  "rounded_gains": [c["gain_raw_half_l1"] for c in rounded_cases]},
                 ensure_ascii=False))
