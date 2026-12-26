"""Inverse-CDF boundaries, invalid laws and actual confirmation serialization.

The scalar reference is independent of the vectorized implementation. Native
crate tests cover the corresponding Rust method; this script makes no claim
that it executes Rust or evaluates a trained model.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import zipfile

import numpy as np

from categorical_sampling import sample_tokens
import confirm_qvi_study as confirmation


def scalar_reference(probability, uniform):
    cumulative = 0.
    last_positive = None
    for index, value in enumerate(probability):
        if value > 0:
            last_positive = index
        cumulative += float(value)
        if uniform < cumulative:
            return index
    return last_positive


def run_checks():
    below_one = np.nextafter(1., 0.)
    row = np.array([0., .25, 0., .25, .5, 0., 0., 0., 0., 0.])
    uniforms = np.array([0., .25, .5, below_one])
    laws = np.tile(row, (4, 1))
    fixed = sample_tokens(laws, uniforms)
    if not np.array_equal(fixed, [1, 3, 4, 4]):
        raise AssertionError("half-open CDF boundaries or zero-mass intervals differ")
    original = np.minimum((uniforms[:, None] > np.cumsum(laws, axis=1)).sum(1), 9)
    if not np.array_equal(original, [0, 1, 3, 4]):
        raise AssertionError("the original boundary defect was not reproduced")
    gap = np.zeros(10)
    gap[1], gap[3] = .5, np.nextafter(np.nextafter(.5, 0.), 0.)
    if np.cumsum(gap)[-1] != below_one or sample_tokens(gap[None], [below_one])[0] != 3:
        raise AssertionError("rounding tail selected a zero-probability token")
    for index in range(10):
        point = np.zeros((2, 10))
        point[:, index] = 1.
        if not np.array_equal(sample_tokens(point, [0., below_one]), [index, index]):
            raise AssertionError("point-mass sampling changed support")
    rng = np.random.default_rng(20261225)
    rows, values = [], []
    for _ in range(128):
        probability = rng.uniform(size=10)
        probability[rng.random(10) < .4] = 0.
        if not probability.any():
            probability[4] = 1.
        probability /= probability.sum()
        boundaries = np.cumsum(probability)
        probes = [0., below_one, float(rng.random())]
        for boundary in boundaries:
            probes.extend((np.nextafter(boundary, 0.), boundary, np.nextafter(boundary, 1.)))
        for value in probes:
            if 0 <= value < 1:
                rows.append(probability.copy())
                values.append(value)
    rows, values = np.array(rows), np.array(values)
    before = rows.tobytes(), values.tobytes()
    vector = sample_tokens(rows, values)
    expected = np.array([scalar_reference(p, u) for p, u in zip(rows, values)])
    if (not np.array_equal(vector, expected) or np.any(rows[np.arange(len(rows)), vector] <= 0)
            or before != (rows.tobytes(), values.tobytes())):
        raise AssertionError("scalar/vector quantiles differ, support is empty, or input mutated")
    dyadic = 0
    for _ in range(64):
        counts = rng.multinomial(16, [.1]*10)
        probability = counts.astype(float)/16
        probes = np.arange(32)/32
        sampled = sample_tokens(np.tile(probability, (32, 1)), probes)
        for value, actual in zip(probes, sampled):
            cumulative = Fraction(0)
            for index, count in enumerate(counts):
                cumulative += Fraction(int(count), 16)
                if Fraction.from_float(float(value)) < cumulative:
                    if actual != index:
                        raise AssertionError("exact rational quantile differs")
                    break
            dyadic += 1
    invalid = []
    cases = (
        ("zero_mass", np.zeros((1, 10)), [0.]),
        ("too_much_mass", np.full((1, 10), .2), [0.]),
        ("too_little_mass", np.full((1, 10), .05), [0.]),
        ("negative_probability", np.array([[-.1, 1.1]+[0.]*8]), [0.]),
        ("nan_probability", np.full((1, 10), np.nan), [0.]),
        ("infinite_probability", np.full((1, 10), np.inf), [0.]),
        ("probability_over_one", np.array([[np.nextafter(1., 2.)]+[0.]*9]), [0.]),
        ("unnormalized_beyond_roundoff", np.array([[.5, .5+32*np.finfo(float).eps]+[0.]*8]), [0.]),
        ("wrong_probability_width", np.ones((1, 9))/9, [0.]),
        ("empty_batch", np.zeros((0, 10)), []),
        ("uniform_one", row[None], [1.]),
        ("negative_uniform", row[None], [-np.finfo(float).eps]),
        ("nan_uniform", row[None], [np.nan]),
        ("infinite_uniform", row[None], [np.inf]),
        ("wrong_uniform_shape", row[None], [[.5]]),
        ("boolean_uniform", row[None], [False]),
        ("complex_probability", np.ones((1, 10), dtype=complex)/10, [.5]),
    )
    for name, probability, variate in cases:
        try:
            sample_tokens(probability, variate)
        except ValueError:
            invalid.append(name)
        else:
            raise AssertionError("invalid categorical input admitted: "+name)
    execution = {"outputs": np.zeros((4, 42)), "charged_work": np.full(4, 4),
        "exit_depth": np.zeros(4, dtype=np.int64), "controller_calls": np.ones(4, dtype=np.int64),
        "qvi_tick_examples": 0, "wall_seconds": 0., "maximum_mass_error": 0.,
        "expected_first_passage_events": 0.}
    class FixedUniforms:
        def uniform(self, size):
            if size != 4:
                raise AssertionError("serialization changed the fixed request count")
            return uniforms.copy()
    with tempfile.TemporaryDirectory(prefix="hepta-categorical-serialization-") as temporary:
        output = Path(temporary)/"synthetic"
        with patch.object(confirmation.model, "probabilities", return_value=(laws[:, None], np.full((4, 1, 32), .5))), \
                patch.object(confirmation.np.random, "default_rng", return_value=FixedUniforms()):
            summary, _ = confirmation.serialize_and_score(execution, np.zeros((4, 64)),
                np.zeros((4, 64)), np.array([1, 3, 4, 4]), np.arange(4), output, 17)
        with zipfile.ZipFile(output.with_suffix(".outputs.zip")) as archive:
            tokens = [int(archive.read(f"{index:04d}.txt")) for index in range(4)]
        with np.load(output.with_suffix(".atoms.npz"), allow_pickle=False) as archive:
            if not np.array_equal(archive["sampled_tokens"], fixed):
                raise AssertionError("saved atom evidence differs from serialized token outputs")
        if tokens != [1, 3, 4, 4] or summary["png_roundtrip_exact"] is not True:
            raise AssertionError("confirmation did not use the checked sampler")
    return {"passed": True, "synthetic_only": True, "fixed_boundary_tokens": fixed.tolist(),
        "original_boundary_tokens": original.tolist(), "rounding_gap_last_positive_token": 3,
        "random_scalar_comparisons": len(rows), "exact_dyadic_comparisons": dyadic,
        "invalid_inputs_rejected": invalid, "actual_serialized_token_and_png_cases": 4,
        "native_rust_executed_by_this_script": False, "historical_results_changed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_checks()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result))
