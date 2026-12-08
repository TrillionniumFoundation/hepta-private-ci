"""Exact finite-law full-vector Rao--Blackwell witnesses; standard library only."""

import argparse
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import itertools
import json
from pathlib import Path


ZERO = (Q(0), Q(0))
TEXT = tuple(itertools.product(range(2), repeat=2))
STATES = tuple(itertools.product(range(2), repeat=3))
TARGET = {
    (0, 0, 0): Q(1, 5),
    (0, 1, 1): Q(1, 5),
    (1, 0, 1): Q(2, 5),
    (1, 1, 0): Q(1, 5),
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def vadd(left, right):
    return tuple(a + b for a, b in zip(left, right, strict=True))


def vsub(left, right):
    return tuple(a - b for a, b in zip(left, right, strict=True))


def scale(number, vector):
    return tuple(number * item for item in vector)


def outer(left, right):
    return tuple(tuple(a * b for b in right) for a in left)


def madd(left, right):
    return tuple(vadd(a, b) for a, b in zip(left, right, strict=True))


def msub(left, right):
    return tuple(vsub(a, b) for a, b in zip(left, right, strict=True))


def mscale(number, matrix):
    return tuple(scale(number, row) for row in matrix)


def matrix_zero():
    return (ZERO, ZERO)


@dataclass(frozen=True)
class Jet:
    value: Q
    derivative: tuple = ZERO

    def __add__(self, other):
        other = jet(other)
        return Jet(self.value + other.value, vadd(self.derivative, other.derivative))

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.value, scale(-1, self.derivative))

    def __sub__(self, other):
        return self + (-jet(other))

    def __rsub__(self, other):
        return jet(other) - self

    def __mul__(self, other):
        other = jet(other)
        derivative = vadd(
            scale(other.value, self.derivative), scale(self.value, other.derivative)
        )
        return Jet(self.value * other.value, derivative)

    __rmul__ = __mul__


def jet(value):
    return value if isinstance(value, Jet) else Jet(Q(value))


def bernoulli(probability, value):
    return probability if value else 1 - probability


def core_law(h):
    return bernoulli(Jet(Q(2, 5), (Q(1), Q(0))), h)


def text_law(h):
    x, y = Jet(Q(2, 5), (Q(1), Q(0))), Jet(Q(1, 3), (Q(0), Q(1)))
    first = Q(1, 5) + x * Q(1, 5) + h * y * Q(1, 10)
    second = Q(1, 4) + y * Q(1, 4) + h * x * Q(1, 8)
    answer = {
        label: bernoulli(first, label[0]) * bernoulli(second, label[1])
        for label in TEXT
    }
    require(
        sum(answer.values(), jet(0)) == jet(1),
        "Conditional text law or derivative not normalized",
    )
    require(
        all(value.value > 0 for value in answer.values()),
        "Finite witness lost full text support",
    )
    return answer


def state_law(state):
    return core_law(state[0]) * text_law(state[0])[state[1:]]


def score(law):
    require(law.value > 0, "A scored event has zero probability")
    return scale(1 / law.value, law.derivative)


def kernel(left, right):
    value = Q(1) if left[0] == right[0] else Q(1, 2)
    for a, b in zip(left[1:], right[1:], strict=True):
        value *= 1 if a == b else Q(1, 3)
    return value


def expected_kernel(left_h, left, right_h, right):
    return sum(
        (
            left[a] * right[b] * kernel((left_h, *a), (right_h, *b))
            for a in TEXT
            for b in TEXT
        ),
        jet(0),
    )


def target_kernel(h, law, target):
    return sum((law[label] * kernel((h, *label), target) for label in TEXT), jet(0))


def qq():
    return sum(
        (
            p * q * kernel(left, right)
            for left, p in TARGET.items()
            for right, q in TARGET.items()
        ),
        Q(0),
    )


def observed(left, right, first, second):
    pair = kernel(left, right)
    cross_left = (kernel(left, first) + kernel(left, second)) / 2
    cross_right = (kernel(right, first) + kernel(right, second)) / 2
    coefficients = (pair - cross_left, pair - cross_right)
    risk = pair - cross_left - cross_right + kernel(first, second)
    gradient = vadd(
        scale(coefficients[0], score(state_law(left))),
        scale(coefficients[1], score(state_law(right))),
    )
    return risk, gradient


def q_closed(left, right):
    pair = kernel(left, right)
    a = sum((weight * kernel(left, target) for target, weight in TARGET.items()), Q(0))
    b = sum((weight * kernel(right, target) for target, weight in TARGET.items()), Q(0))
    return vadd(
        scale(pair - a, score(state_law(left))),
        scale(pair - b, score(state_law(right))),
    )


def text_closed(left_h, right_h, first, second):
    left, right = text_law(left_h), text_law(right_h)
    pair = expected_kernel(left_h, left, right_h, right)
    a = (target_kernel(left_h, left, first) + target_kernel(left_h, left, second)) * Q(
        1, 2
    )
    b = (
        target_kernel(right_h, right, first) + target_kernel(right_h, right, second)
    ) * Q(1, 2)
    conditional = pair - a - b + kernel(first, second)
    nontext = vadd(
        scale(pair.value - a.value, score(core_law(left_h))),
        scale(pair.value - b.value, score(core_law(right_h))),
    )
    return vadd(nontext, conditional.derivative)


def combined_closed(left_h, right_h):
    left, right = text_law(left_h), text_law(right_h)
    pair = expected_kernel(left_h, left, right_h, right)
    a = sum(
        (
            weight * target_kernel(left_h, left, target)
            for target, weight in TARGET.items()
        ),
        jet(0),
    )
    b = sum(
        (
            weight * target_kernel(right_h, right, target)
            for target, weight in TARGET.items()
        ),
        jet(0),
    )
    conditional = pair - a - b + qq()
    nontext = vadd(
        scale(pair.value - a.value, score(core_law(left_h))),
        scale(pair.value - b.value, score(core_law(right_h))),
    )
    return vadd(nontext, conditional.derivative), nontext, conditional.derivative


def add_cell(table, key, probability, gradient):
    cell = table.setdefault(key, {"mass": Q(0), "first": ZERO, "second": matrix_zero()})
    cell["mass"] += probability
    cell["first"] = vadd(cell["first"], scale(probability, gradient))
    cell["second"] = madd(
        cell["second"], mscale(probability, outer(gradient, gradient))
    )


def mean_covariance(law):
    require(sum((p for p, _ in law), Q(0)) == 1, "Incomplete covariance population")
    mean = ZERO
    second = matrix_zero()
    for probability, gradient in law:
        mean = vadd(mean, scale(probability, gradient))
        second = madd(second, mscale(probability, outer(gradient, gradient)))
    return mean, msub(second, outer(mean, mean))


def conditional_law(cells):
    return [
        (cell["mass"], scale(1 / cell["mass"], cell["first"]))
        for cell in cells.values()
    ]


def residual_covariance(cells):
    result = matrix_zero()
    for cell in cells.values():
        result = madd(
            result,
            msub(
                cell["second"],
                mscale(1 / cell["mass"], outer(cell["first"], cell["first"])),
            ),
        )
    return result


def psd(matrix):
    require(matrix[0][1] == matrix[1][0], "Covariance matrix lost symmetry")
    determinant = matrix[0][0] * matrix[1][1] - matrix[0][1] ** 2
    require(
        matrix[0][0] >= 0 and matrix[1][1] >= 0 and determinant >= 0,
        "Exact covariance difference is not positive semidefinite",
    )
    return {
        "matrix": matrix,
        "determinant": determinant,
        "strict_positive_definite": matrix[0][0] > 0 and determinant > 0,
    }


def population_risk(target=TARGET):
    pp = sum(
        (
            state_law(left) * state_law(right) * kernel(left, right)
            for left in STATES
            for right in STATES
        ),
        jet(0),
    )
    pq = sum(
        (
            state_law(left) * weight * kernel(left, right)
            for left in STATES
            for right, weight in target.items()
        ),
        jet(0),
    )
    c = sum(
        (
            p * q * kernel(left, right)
            for left, p in target.items()
            for right, q in target.items()
        ),
        Q(0),
    )
    return pp - 2 * pq + c, pp, pq


def marginal_product_target():
    marginals = [
        [
            sum((weight for output, weight in TARGET.items() if output[j] == a), Q(0))
            for a in range(2)
        ]
        for j in range(3)
    ]
    return {
        state: marginals[0][state[0]] * marginals[1][state[1]] * marginals[2][state[2]]
        for state in STATES
    }


def full_size_joint_text_identity():
    rows, columns = 63, 17
    u = [Q(a + 1, rows * (rows + 1) // 2) for a in range(rows)]
    v = [Q(b + 1, columns * (columns + 1) // 2) for b in range(columns)]
    other_u = list(reversed(u))
    other_v = [v[(3 * b) % columns] for b in range(columns)]
    left = {(a, b): u[a] * v[b] for a in range(rows) for b in range(columns)}
    right = {
        (a, b): other_u[a] * other_v[b] for a in range(rows) for b in range(columns)
    }
    require(
        sum(left.values()) == sum(right.values()) == 1
        and len(left) == len(right) == 1071,
        "Full 63 by 17 support changed",
    )
    match_first = sum((u[a] * other_u[a] for a in range(rows)), Q(0))
    match_second = sum((v[b] * other_v[b] for b in range(columns)), Q(0))
    match_both = sum((left[key] * right[key] for key in left), Q(0))
    require(
        match_both == match_first * match_second, "Independent heads did not factorize"
    )
    constants = (Q(1), Q(1, 3), Q(1, 5), Q(1, 7))
    k00, k01, k10, k11 = constants
    compact = (
        k00 * match_both
        + k01 * (match_first - match_both)
        + k10 * (match_second - match_both)
        + k11 * (1 - match_first - match_second + match_both)
    )
    expanded = Q(0)
    for (a, b), probability in left.items():
        both, first, second = right[a, b], other_u[a], other_v[b]
        expanded += probability * (
            k00 * both
            + k01 * (first - both)
            + k10 * (second - both)
            + k11 * (1 - first - second + both)
        )
    require(compact == expanded, "Full joint-table equality-pattern contraction failed")
    correlated = {(0, 0): Q(1, 2), (0, 1): Q(0), (1, 0): Q(0), (1, 1): Q(1, 2)}
    independent = {key: Q(1, 4) for key in correlated}
    exact = sum(
        (
            mass * (1 if a == 0 else Q(1, 3)) * (1 if b == 0 else Q(1, 3))
            for (a, b), mass in correlated.items()
        ),
        Q(0),
    )
    wrong = sum(
        (
            mass * (1 if a == 0 else Q(1, 3)) * (1 if b == 0 else Q(1, 3))
            for (a, b), mass in independent.items()
        ),
        Q(0),
    )
    require(
        exact != wrong, "Correlated-head negative control did not distinguish the laws"
    )
    return {
        "classes": [rows, columns],
        "joint_support_per_law": len(left),
        "explicit_left_label_contractions": len(left),
        "Cartesian_pair_enumeration_claimed": False,
        "four_pattern_constants": constants,
        "compact_equals_expanded": compact,
        "correlated_head_target_expectation": exact,
        "wrong_independent_head_expectation": wrong,
    }


def verify():
    risk, pp, pq = population_risk()
    require(
        sum((state_law(state) for state in STATES), jet(0)) == jet(1),
        "Student complete law differs",
    )
    raw, target_cells, text_cells, combined_cells = [], {}, {}, {}
    risk_mean, count = Q(0), 0
    digest = hashlib.sha256()
    for left, right in itertools.product(STATES, repeat=2):
        student_mass = state_law(left).value * state_law(right).value
        for first, second in itertools.product(TARGET, repeat=2):
            probability = student_mass * TARGET[first] * TARGET[second]
            value, gradient = observed(left, right, first, second)
            require(probability > 0 and -2 <= value <= 2, "Invalid complete raw event")
            raw.append((probability, gradient))
            risk_mean += probability * value
            count += 1
            add_cell(target_cells, (left, right), probability, gradient)
            add_cell(
                text_cells, (left[0], right[0], first, second), probability, gradient
            )
            add_cell(combined_cells, (left[0], right[0]), probability, gradient)
            digest.update(
                json.dumps(
                    encode([left, right, first, second, probability, value, gradient]),
                    separators=(",", ":"),
                ).encode()
                + b"\n"
            )
    require(
        count == 1024
        and len(target_cells) == len(text_cells) == 64
        and len(combined_cells) == 4,
        "The frozen finite population changed",
    )
    require(
        risk_mean == risk.value,
        "Raw U-statistic expectation is not the population risk",
    )
    raw_mean, raw_covariance = mean_covariance(raw)
    require(
        raw_mean == risk.derivative,
        "Full complete-path gradient expectation is incorrect",
    )
    for (left, right), cell in target_cells.items():
        require(
            scale(1 / cell["mass"], cell["first"]) == q_closed(left, right),
            "Full target RB gradient differs",
        )
    for (left, right, first, second), cell in text_cells.items():
        require(
            scale(1 / cell["mass"], cell["first"])
            == text_closed(left, right, first, second),
            "Full text RB derivative lost a score or shared-parameter path",
        )
    wrong_missing_text, wrong_missing_nontext = ZERO, ZERO
    combined_rows = []
    for (left, right), cell in combined_cells.items():
        correct, nontext, text = combined_closed(left, right)
        require(
            scale(1 / cell["mass"], cell["first"]) == correct,
            "Combined conditioning does not equal the full vector mean",
        )
        wrong_missing_text = vadd(wrong_missing_text, scale(cell["mass"], nontext))
        wrong_missing_nontext = vadd(wrong_missing_nontext, scale(cell["mass"], text))
        combined_rows.append(
            {
                "nontext_states": [left, right],
                "probability": cell["mass"],
                "gradient": correct,
            }
        )
    matrices = {"raw": raw_covariance}
    differences = {}
    for label, cells in (
        ("target", target_cells),
        ("text", text_cells),
        ("combined", combined_cells),
    ):
        mean, covariance = mean_covariance(conditional_law(cells))
        require(
            mean == raw_mean, "Rao--Blackwellization changed the vector expectation"
        )
        difference = msub(raw_covariance, covariance)
        require(
            difference == residual_covariance(cells),
            "Full law-of-total-covariance identity failed",
        )
        matrices[label] = covariance
        differences["raw_minus_" + label] = psd(difference)
    differences["target_minus_combined"] = psd(
        msub(matrices["target"], matrices["combined"])
    )
    differences["text_minus_combined"] = psd(
        msub(matrices["text"], matrices["combined"])
    )
    wrong_half_pp = (pp * Q(1, 2) - 2 * pq + qq()).derivative
    wrong_factorized_target = population_risk(marginal_product_target())[0].derivative
    negatives = {
        "conditional_mean_coefficient_without_direct_text_derivative": wrong_missing_text,
        "conditional_mean_payoff_derivative_without_nontext_score": wrong_missing_nontext,
        "omit_one_shared_parameter_endpoint_of_pp_without_factor_two": wrong_half_pp,
        "replace_full_joint_target_by_product_of_marginals": wrong_factorized_target,
    }
    for label, candidate in negatives.items():
        require(
            candidate != raw_mean,
            "Negative control failed to reveal nonzero bias: " + label,
        )
    return {
        "schema": "hepta.proper-joint.full-vector-rao-blackwell.finite-result.v1",
        "status": "passed",
        "complete_raw_events": count,
        "complete_event_payload_sha256": digest.hexdigest(),
        "conditioning_cells": {
            "target": len(target_cells),
            "text": len(text_cells),
            "combined": len(combined_cells),
        },
        "population_risk": risk.value,
        "exact_two_parameter_gradient": risk.derivative,
        "all_complete_conditional_vector_means_match_closed_forms": True,
        "covariances": matrices,
        "exact_covariance_reductions": differences,
        "four_combined_cells": combined_rows,
        "negative_controls": {
            name: {"mean": value, "bias": vsub(value, raw_mean)}
            for name, value in negatives.items()
        },
        "full_size_joint_text_table": full_size_joint_text_identity(),
        "new_Torch_imports": 0,
        "new_neural_calls": 0,
        "new_autograd_calls": 0,
        "new_optimizer_steps": 0,
        "real_Hepta_transport_or_floating_point_gradient_qualification_claimed": False,
    }


def encode(value):
    if isinstance(value, Q):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = verify()
    result["checker_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["plan_sha256"] = hashlib.sha256(
        (Path(__file__).parent / "PLAN.json").read_bytes()
    ).hexdigest()
    path = Path(args.output)
    raw = (
        json.dumps(encode(result), indent=2, sort_keys=True, allow_nan=False) + "\n"
    ).encode()
    with path.open("xb") as handle:
        handle.write(raw)
    print(
        json.dumps(
            {
                "status": result["status"],
                "complete_raw_events": result["complete_raw_events"],
                "result_sha256": hashlib.sha256(raw).hexdigest(),
                "neural_calls": 0,
            }
        )
    )


if __name__ == "__main__":
    main()
