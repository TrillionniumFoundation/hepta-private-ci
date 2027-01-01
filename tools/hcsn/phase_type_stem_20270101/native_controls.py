"""Independent arithmetic and probability-contract controls for the HIA kernel."""

import argparse
import importlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


def run(source_root, build_directory):
    sys.path.insert(0, str(Path(source_root).resolve(strict=True)))
    module = importlib.import_module("tools.hcsn.phase_type_stem_20270101.native")
    kernel = module.NativePhaseStep(build_directory)
    start = time.perf_counter()
    rng = np.random.default_rng(2027010107)
    boundaries = [0, 1, 2, 3, 7, (1 << 52) - 1, 1 << 52, (1 << 52) + 1,
                  0x001fffffffffffff, 0x3fd0000000000000, 0x3ff0000000000000,
                  0x4000000000000000, 0x7fefffffffffffff]
    pairs = [(a, b) for a in boundaries for b in boundaries if 0 < b and a <= b]
    for _ in range(20000):
        a, b = map(int, rng.integers(0, 0x7ff0000000000000, size=2, dtype=np.uint64))
        a, b = min(a, b), max(a, b)
        if b:
            pairs.append((a, b))
    for index, (a, b) in enumerate(pairs):
        expected = module.scalar_bits(module.scalar_value(a) / module.scalar_value(b))
        actual = kernel.divide_positive64(a, b)
        if actual != expected:
            raise AssertionError(("division", index, a, b, actual, expected))
    bits = module.scalar_bits
    invalid_division = [(0, 0), (bits(-1.), bits(1.)), (bits(-0.), bits(1.)),
                        (bits(2.), bits(1.)), (0, bits(float("inf"))),
                        (bits(float("nan")), bits(1.))]
    for a, b in invalid_division:
        if not math.isnan(module.scalar_value(kernel.divide_positive64(a, b))):
            raise AssertionError("invalid native division was accepted")
    for _ in range(5000):
        a, b = rng.random(2)
        for name, expected in (("add64", a + b), ("mul64", a * b)):
            if getattr(kernel, name)(bits(a), bits(b)) != bits(expected):
                raise AssertionError(name)
    errors = {"posterior": 0., "evidence": 0.}
    for index in range(1000):
        prior = rng.dirichlet(np.full(4, .2))
        transition = np.stack([rng.dirichlet(np.full(4, .2)) for _ in range(4)])
        likelihood = rng.random(4)
        if index % 4 == 0:
            likelihood[index % 4] = 0
        originals = [value.copy() for value in (prior, transition, likelihood)]
        actual, evidence = kernel.advance(prior, transition, likelihood)
        unnormalized = (prior @ transition) * likelihood
        expected = unnormalized / unnormalized.sum()
        errors["posterior"] = max(errors["posterior"], float(np.max(np.abs(actual - expected))))
        errors["evidence"] = max(errors["evidence"], abs(evidence - float(unnormalized.sum())))
        if not np.allclose(actual, expected, rtol=0, atol=1e-14):
            raise AssertionError("native forward differs from independent matrix oracle")
        if not all(np.array_equal(a, b) for a, b in zip((prior, transition, likelihood), originals)):
            raise AssertionError("forward changed an input")
    prior, transition, likelihood = np.array([.1, .2, .3, .4]), np.eye(4), np.ones(4)
    invalid = [
        (prior[:3], transition, likelihood),
        (prior, transition[:3], likelihood),
        (prior, transition, likelihood[:3]),
        ([-1., 0., 1., 1.], transition, likelihood),
        ([np.nan, 0., 0., 1.], transition, likelihood),
        ([np.inf, 0., 0., 1.], transition, likelihood),
        ([.1, .2, .3, .3], transition, likelihood),
        (prior, transition * .9, likelihood),
        (prior, transition, [1., 1., 1., 1.0001]),
        (prior, transition, [1., 1., 1., -.1]),
        (prior.astype(complex), transition, likelihood),
        (prior, transition, ["1", "1", "1", "1"]),
    ]
    for arguments in invalid:
        before = kernel.calls
        try:
            kernel.advance(*arguments)
        except ValueError:
            pass
        else:
            raise AssertionError("illegal probability input was accepted")
        if kernel.calls != before:
            raise AssertionError("illegal input reached native code")
    try:
        kernel.advance(prior, transition, np.zeros(4))
    except ValueError:
        pass
    else:
        raise AssertionError("impossible observation was accepted")
    minimum = np.nextafter(0., 1.)
    actual, evidence = kernel.advance([1., 0., 0., 0.], np.eye(4), [minimum, 0., 0., 0.])
    if actual.tolist() != [1., 0., 0., 0.] or evidence != minimum:
        raise AssertionError("minimum-subnormal evidence control failed")
    return {
        "schema": "hepta.phase4-native-controls.v1", "seed": 2027010107,
        "division_bitwise_cases": len(pairs), "invalid_native_division_cases": len(invalid_division),
        "add_multiply_bitwise_cases": 10000, "array_forward_cases": 1000,
        "host_invalid_probability_cases": len(invalid), "zero_evidence_rejected": True,
        "minimum_subnormal_evidence_passed": True, "maximum_numpy_errors": errors,
        "native_updates": kernel.updates, "native_calls": kernel.calls,
        "seconds": time.perf_counter() - start,
        "build_source_sha256": kernel.receipt["source_sha256"],
        "build_artifact_sha256": kernel.receipt["build"]["artifact_sha256"], "ok": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--build", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    result = run(arguments.source_root, arguments.build)
    Path(arguments.output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
