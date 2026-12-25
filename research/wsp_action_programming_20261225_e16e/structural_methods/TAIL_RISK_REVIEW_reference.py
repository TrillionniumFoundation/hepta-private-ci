import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import time


EXPECTED_REFERENCE_SHA256 = "12ae578f29b6e56daddd3ef16e59916250762007374bf7cd7385032f2f299e42"


def identity(path):
    payload = path.read_bytes()
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def load_module(path, name):
    specification = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def verify(reference_path, math_path):
    reference_identity = identity(reference_path)
    assert reference_identity["sha256"] == EXPECTED_REFERENCE_SHA256
    reference = load_module(reference_path, "tail_reference_under_review")
    independent = load_module(math_path, "independent_tail_arithmetic")
    fixtures = [
        ((Fraction(loss), Fraction(1)),) for loss in (-1, 0, Fraction(1, 3), 3)
    ] + [
        ((Fraction(-1), Fraction(40 - mass, 40)), (Fraction(3), Fraction(mass, 40)))
        for mass in (1, 2, 3, 20, 39)
    ]
    tail_checks = 0
    hinge_checks = 0
    for measure in fixtures:
        assert reference.tail_risk(measure) == independent.exact_tail_mean(measure)
        tail_checks += 1
        for threshold in (Fraction(-1), Fraction(0), Fraction(1, 3), Fraction(3)):
            assert reference.functional(measure, threshold) == independent.hinge_value(measure, threshold)
            hinge_checks += 1
    root_values = (
        Fraction(0), Fraction(1), Fraction(1, 4), Fraction(1, 9),
        Fraction(1, 2 ** 200), Fraction(7, 13), Fraction(2 ** 120 + 1, 37),
    )
    for value in root_values:
        rounded_root = reference.upward_root(value)
        assert rounded_root ** 2 >= value
        assert rounded_root == 0 or (rounded_root - Fraction(1, 2 ** 80)) ** 2 < value
    moment_vectors = [
        [Fraction(0), Fraction(0)],
        [Fraction(-4), Fraction(4)],
        [Fraction(1, 3), Fraction(2, 3), Fraction(1)],
        [Fraction(-1), Fraction(-1), Fraction(3), Fraction(3)],
    ]
    lower_checks = 0
    for values in moment_vectors:
        count = len(values)
        exact_mean = sum(values) / count
        pair_variance = sum(
            ((values[first] - values[second]) ** 2
             for first in range(count) for second in range(first + 1, count)), Fraction()
        ) / (count * (count - 1))
        assert reference.moments(values) == (exact_mean, pair_variance)
        support_lower, support_upper, logarithm = min(values), max(values), Fraction(76, 5)
        lower = reference.lower_bound(values, support_lower, support_upper, logarithm)
        linear = Fraction(7, 3) * (support_upper - support_lower) * logarithm / (count - 1)
        reconstructed_root = exact_mean - linear - lower
        root_square = 2 * pair_variance * logarithm / count
        assert reconstructed_root >= 0 and reconstructed_root ** 2 >= root_square
        if reconstructed_root:
            assert (reconstructed_root - Fraction(1, 2 ** 80)) ** 2 < root_square
        lower_checks += 1
    assert reference.lower_bound([Fraction(0)] * 2, Fraction(0), Fraction(0), Fraction(76, 5)) == 0
    parent = ((Fraction(0), Fraction(1)),)
    candidate = ((Fraction(1, 2), Fraction(1)),)
    parents, candidates = [parent] * 128, [candidate] * 128
    grid = [Fraction(index) for index in range(-1, 4)]
    values = [
        [
            independent.hinge_value(parent, threshold) -
            independent.hinge_value(candidate, Fraction(1, 2))
        ] * 128 for threshold in grid
    ]
    coordinate_bounds = []
    for threshold, observations in zip(grid, values, strict=True):
        width = 20 * (6 - threshold - Fraction(1, 2))
        coordinate_bounds.append(observations[0] - Fraction(7, 3) * width / 127)
    assert reference.risk_lower(parents, candidates, Fraction(1, 2), grid, Fraction(1), Fraction(1)) == min(coordinate_bounds) - 1
    malformed_grid_result = reference.risk_lower(
        parents, candidates, Fraction(1, 2), [Fraction(3)], Fraction(0), Fraction(1)
    )
    actual_risk_improvement = Fraction(-1, 2)
    assert malformed_grid_result > actual_risk_improvement
    rejects_one_observation = False
    rejects_outside_support = False
    try:
        reference.lower_bound([Fraction(0)], Fraction(0), Fraction(1), Fraction(1))
    except ValueError:
        rejects_one_observation = True
    try:
        reference.lower_bound([Fraction(-1), Fraction(0)], Fraction(0), Fraction(1), Fraction(1))
    except ValueError:
        rejects_outside_support = True
    assert rejects_one_observation and rejects_outside_support
    assert identity(reference_path) == reference_identity
    return {
        "completed": True,
        "reference": reference_identity,
        "independent_arithmetic_source": identity(math_path),
        "tail_checks": tail_checks, "hinge_checks": hinge_checks,
        "upward_root_checks": len(root_values), "moment_and_lower_bound_checks": lower_checks,
        "zero_width_checked": True, "valid_grid_lower_checked": True,
        "sample_count_and_support_rejections_checked": True,
        "helper_contract_gap": {
            "function": "reference.risk_lower",
            "missing_validation": "Grid coverage and spacing are caller preconditions, not checked here",
            "malformed_single_point_grid": "3",
            "malformed_spacing": "0",
            "returned_lower": str(malformed_grid_result),
            "true_risk_improvement": str(actual_risk_improvement),
            "actual_protocol_grid_is_valid": True,
            "main_caller_audit_pending": True,
        },
        "original_finite_tests_rerun": False,
        "original_scientific_pipeline_executed": False,
        "new_scientific_worlds": 0, "new_scientific_PMFS": 0, "new_fits": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--math-reference", type=Path, required=True)
    arguments = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    started = time.process_time()
    try:
        result = verify(arguments.reference, arguments.math_reference)
    except Exception as error:
        result = {"completed": False, "failure": {"type": type(error).__name__, "message": str(error)}}
    result["CPU_seconds"] = time.process_time() - started
    result["review_source"] = identity(Path(__file__))
    print(json.dumps(result, sort_keys=True, indent=2))
    if not result["completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

