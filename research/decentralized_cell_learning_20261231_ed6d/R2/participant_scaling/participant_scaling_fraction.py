#!/usr/bin/env python3
"""Finite synthetic controls for additive Gaussian learning information.

All mathematical inputs and matrix operations use exact Fraction arithmetic.
This is a research proof companion, not a Cell training or production runtime.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path


def matrix(rows):
    return tuple(tuple(F(v) for v in row) for row in rows)


def zeros(n, m):
    return matrix([[0] * m for _ in range(n)])


def eye(n):
    return matrix([[int(i == j) for j in range(n)] for i in range(n)])


def transpose(a):
    return tuple(zip(*a))


def add(a, b):
    assert len(a) == len(b) and len(a[0]) == len(b[0])
    return matrix([[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)])


def scale(a, c):
    c = F(c)
    return matrix([[c * v for v in row] for row in a])


def sub(a, b):
    return add(a, scale(b, -1))


def mul(a, b):
    assert len(a[0]) == len(b)
    bt = transpose(b)
    return matrix([[sum((x * y for x, y in zip(ar, bc)), F(0))
                    for bc in bt] for ar in a])


def col(v):
    return matrix([[x] for x in v])


def outer(v):
    v = col(v)
    return mul(v, transpose(v))


def inverse(a):
    n = len(a)
    assert all(len(r) == n for r in a)
    work = [list(a[i]) + list(eye(n)[i]) for i in range(n)]
    for j in range(n):
        pivot = next((i for i in range(j, n) if work[i][j]), None)
        if pivot is None:
            raise ValueError("singular matrix")
        work[j], work[pivot] = work[pivot], work[j]
        divisor = work[j][j]
        work[j] = [v / divisor for v in work[j]]
        for i in range(n):
            if i != j:
                factor = work[i][j]
                work[i] = [v - factor * w for v, w in zip(work[i], work[j])]
    return matrix([row[n:] for row in work])


def determinant(a):
    n = len(a)
    if n == 0:
        return F(1)
    work = [list(row) for row in a]
    result = F(1)
    for j in range(n):
        pivot = next((i for i in range(j, n) if work[i][j]), None)
        if pivot is None:
            return F(0)
        if pivot != j:
            work[j], work[pivot] = work[pivot], work[j]
            result = -result
        divisor = work[j][j]
        result *= divisor
        for i in range(j + 1, n):
            factor = work[i][j] / divisor
            for k in range(j + 1, n):
                work[i][k] -= factor * work[j][k]
    return result


def principal_minors(a):
    assert a == transpose(a)
    return [determinant(matrix([[a[i][j] for j in ids] for i in ids]))
            for k in range(1, len(a) + 1)
            for ids in combinations(range(len(a)), k)]


def assert_psd(a):
    minors = principal_minors(a)
    assert all(v >= 0 for v in minors)
    return minors


def assert_spd(a):
    assert a == transpose(a)
    assert all(determinant(matrix([row[:k] for row in a[:k]])) > 0
               for k in range(1, len(a) + 1))


def rank(a):
    work = [list(row) for row in a]
    row = 0
    for j in range(len(work[0])):
        pivot = next((i for i in range(row, len(work)) if work[i][j]), None)
        if pivot is None:
            continue
        work[row], work[pivot] = work[pivot], work[row]
        divisor = work[row][j]
        work[row] = [v / divisor for v in work[row]]
        for i in range(row + 1, len(work)):
            factor = work[i][j]
            work[i] = [v - factor * w for v, w in zip(work[i], work[row])]
        row += 1
        if row == len(work):
            break
    return row


def quadratic(a, v):
    return mul(mul(transpose(col(v)), a), col(v))[0][0]


def posterior(precision, natural):
    assert_spd(precision)
    covariance = inverse(precision)
    return {"precision": precision, "natural": natural,
            "covariance": covariance, "mean": mul(covariance, natural)}


@dataclass(frozen=True)
class Contract:
    actions: tuple[str, ...] = ("read", "search")
    width: int = 2
    basis: str = "synthetic-common-e0-e1-v1"
    normalization: str = "identity-rational-v1"
    target_units: str = "synthetic-score-unit-v1"


@dataclass(frozen=True)
class Observation:
    event: str
    action: str
    feature: tuple[F, ...]
    target: F
    noise_variance: F
    noise_unit: str
    contract: Contract = Contract()

    @property
    def key(self):
        return self.event, self.action


def observation(event, action, feature, target, variance=1, *, noise_unit=None,
                contract=Contract()):
    return Observation(event, action, tuple(F(x) for x in feature), F(target),
                       F(variance), noise_unit or event + "/" + action, contract)


def design(o, contract):
    if o.contract != contract:
        raise ValueError("basis/action/normalization/target-unit contract mismatch")
    if o.action not in contract.actions or len(o.feature) != contract.width:
        raise ValueError("invalid observed-action design")
    if o.noise_variance <= 0:
        raise ValueError("noise variance must be positive")
    result = [F(0)] * (len(contract.actions) * contract.width)
    start = contract.actions.index(o.action) * contract.width
    result[start:start + contract.width] = o.feature
    return tuple(result)


def unique_independent_rows(cells, contract):
    """Dedup full synthetic records before forming likelihood increments.

    Shared noise_unit is an explicit fixture warning, not a general inference
    of statistical independence from metadata. The theorem assumes independence.
    """
    seen = {}
    noise_owners = {}
    result = [[] for _ in cells]
    duplicates = 0
    for i, cell in enumerate(cells):
        for o in cell:
            design(o, contract)
            if o.key in seen:
                if seen[o.key] != o:
                    raise ValueError("conflicting duplicate event/action")
                duplicates += 1
                continue
            if o.noise_unit in noise_owners:
                raise ValueError("shared noise unit violates independent-row contract")
            seen[o.key] = o
            noise_owners[o.noise_unit] = o.key
            result[i].append(o)
    return result, duplicates


def likelihood_statistics(rows, contract):
    p = len(contract.actions) * contract.width
    information, natural = zeros(p, p), zeros(p, 1)
    for o in rows:
        z = design(o, contract)
        information = add(information, scale(outer(z), 1 / o.noise_variance))
        natural = add(natural, scale(col(z), o.target / o.noise_variance))
    return information, natural


def merged_posterior(cells, contract=Contract(), prior_precision=None,
                     prior_mean=None):
    p = len(contract.actions) * contract.width
    precision = eye(p) if prior_precision is None else prior_precision
    mean = zeros(p, 1) if prior_mean is None else prior_mean
    natural = mul(precision, mean)
    unique, duplicates = unique_independent_rows(cells, contract)
    for cell in unique:
        info, h = likelihood_statistics(cell, contract)
        precision, natural = add(precision, info), add(natural, h)
    value = posterior(precision, natural)
    value["unique_observations"] = sum(map(len, unique))
    value["duplicate_copies_removed"] = duplicates
    return value


def reject(call, expected):
    try:
        call()
    except ValueError as error:
        assert expected in str(error)
        return str(error)
    raise AssertionError("the invalid synthetic input was not rejected")


def encode(value):
    if isinstance(value, F):
        return str(value)
    if hasattr(value, "__dataclass_fields__"):
        return encode(asdict(value))
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def run_controls():
    contract = Contract()
    rows = [observation("event-1", "read", (1, 0), 1),
            observation("event-2", "read", (1, 1), 2, 2),
            observation("event-3", "search", (0, 1), -1),
            observation("event-4", "search", (1, -1), F(1, 2), F(1, 2))]
    controls = []

    def record(name, detail):
        controls.append({"name": name, "status": "PASS", "exact": detail})

    central = merged_posterior([rows])
    for k in (1, 2, 4, 7):
        shards = [rows[i::k] for i in range(k)]
        assert merged_posterior(shards) == central
    assert central["covariance"] == matrix([[F(3, 7), F(-1, 7), 0, 0],
                                            [F(-1, 7), F(5, 7), 0, 0],
                                            [0, 0, F(1, 2), F(1, 4)],
                                            [0, 0, F(1, 4), F(3, 8)]])
    assert central["mean"] == col((F(5, 7), F(3, 7), 0, F(-1, 2)))
    record("central_equals_disjoint_shards", {"cells": [1, 2, 4, 7],
           "posterior": central, "input_rows": rows})

    assert merged_posterior([[], [], []])["covariance"] == eye(4)
    falsely_repeated_prior = inverse(scale(eye(4), 3))
    assert falsely_repeated_prior[0][0] == F(1, 3)
    record("common_prior_counted_once", {"empty_cells": 3,
           "correct_variance": F(1), "wrong_prior_sum_variance": F(1, 3)})

    prior_mean = col((0, 0, 1, 0))
    read_only = observation("read-only", "read", (1, 0), 2)
    missing = merged_posterior([[read_only]], prior_mean=prior_mean)
    zero_fabrication = observation("fabricated", "search", (1, 0), 0)
    wrong = merged_posterior([[read_only, zero_fabrication]], prior_mean=prior_mean)
    assert missing["covariance"][2][2] == 1 and missing["mean"][2][0] == 1
    assert wrong["covariance"][2][2] == F(1, 2) and wrong["mean"][2][0] == F(1, 2)
    record("missing_action_is_not_zero_target", {
        "correct_search_mean_variance": (missing["mean"][2][0], missing["covariance"][2][2]),
        "fabricated_zero_mean_variance": (wrong["mean"][2][0], wrong["covariance"][2][2])})

    q_read, q_search = (1, 0, 0, 0), (0, 0, 0, 1)
    covariance = eye(4)
    updates = []
    for i, o in enumerate(rows):
        z = design(o, contract)
        before = covariance
        after = merged_posterior([rows[:i + 1]])["covariance"]
        v = mul(before, col(z))
        denominator = o.noise_variance + quadratic(before, z)
        rank_one = scale(mul(v, transpose(v)), 1 / denominator)
        assert sub(before, after) == rank_one
        minors = assert_psd(rank_one)
        gains = []
        for q in (q_read, q_search):
            numerator = mul(transpose(col(q)), v)[0][0] ** 2
            gain = numerator / denominator
            assert quadratic(before, q) - quadratic(after, q) == gain
            gains.append(gain)
        updates.append({"event": o.event, "variance_gains": gains,
                        "denominator": denominator,
                        "difference": rank_one, "all_principal_minors": minors})
        covariance = after
    final_average_risk = (quadratic(covariance, q_read) + quadratic(covariance, q_search)) / 2
    assert final_average_risk == F(45, 112)
    record("rank_one_variance_formula_and_loewner_order", {
        "updates": updates, "prior_average_risk": F(1),
        "posterior_average_risk": final_average_risk, "gain": F(67, 112)})

    o = observation("same-event", "read", (1, 0), 1)
    single = merged_posterior([[o]])
    duplicate = merged_posterior([[o], [o], [o]])
    assert duplicate["covariance"] == single["covariance"]
    assert duplicate["mean"] == single["mean"]
    assert duplicate["duplicate_copies_removed"] == 2
    naive = inverse(add(eye(4), scale(outer(design(o, contract)), 2)))
    assert single["covariance"][0][0] == F(1, 2) and naive[0][0] == F(1, 3)
    record("duplicate_event_dedup_and_false_precision", {
        "copies_received": 3, "independent_observations": 1,
        "correct_variance": F(1, 2), "two_copies_naively_treated_independent": F(1, 3),
        "false_claimed_gain": F(1, 6),
        "reason": "Identical random variable copies generate the same observation sigma-algebra."})

    conflict = observation("same-event", "read", (1, 0), 2)
    record("conflicting_duplicate_rejected", {"error": reject(
        lambda: merged_posterior([[o], [conflict]]), "conflicting duplicate")})

    independent = observation("different-event", "read", (1, 0), 1)
    two = merged_posterior([[o], [independent]])
    i1 = sub(single["precision"], eye(4))
    i2 = sub(two["precision"], eye(4))
    assert rank(i1) == rank(i2) == 1 and two["covariance"][0][0] == F(1, 3)
    record("independent_same_direction_reduces_variance_without_new_span", {
        "likelihood_information_ranks": (rank(i1), rank(i2)),
        "variances": (F(1, 2), F(1, 3)), "gain": F(1, 6)})

    orthogonal = observation("orthogonal", "read", (0, 1), 1)
    new_direction = merged_posterior([[o], [orthogonal]])
    assert new_direction["covariance"][0][0] == single["covariance"][0][0] == F(1, 2)
    assert rank(sub(new_direction["precision"], eye(4))) == 2
    record("new_direction_can_have_zero_query_gain", {
        "query": q_read, "before_after_query_variances": (F(1, 2), F(1, 2)),
        "likelihood_information_ranks": (1, 2),
        "other_direction_variances": (F(1), new_direction["covariance"][1][1])})

    zero_feature = observation("zero-feature", "read", (0, 0), 100)
    zpost = merged_posterior([[zero_feature]])
    assert zpost["precision"] == eye(4) and zpost["mean"] == zeros(4, 1)
    record("zero_feature_adds_no_parameter_information", {
        "posterior_precision": zpost["precision"], "target": F(100)})

    alias = observation("renamed-copy", "read", (1, 0), 1, noise_unit=o.noise_unit)
    record("shared_noise_alias_rejected_by_independent_contract", {"error": reject(
        lambda: merged_posterior([[o], [alias]]), "shared noise unit"),
        "limitation": "Distinct IDs cannot by themselves establish statistical independence."})

    rho = F(1, 2)
    noise = matrix([[1, rho], [rho, 1]])
    joint_info = quadratic(inverse(noise), (1, 1))
    correct_variance = 1 / (1 + joint_info)
    innovation_info = (1 - rho) ** 2 / (1 - rho ** 2)
    assert joint_info == F(4, 3) and correct_variance == F(3, 7)
    assert 1 + innovation_info == joint_info
    record("correlated_pair_requires_joint_covariance", {
        "rho": rho, "noise_covariance": noise, "joint_information": joint_info,
        "conditional_new_information": innovation_info,
        "correct_variance": correct_variance, "incorrect_independent_variance": F(1, 3),
        "exact_copy_rho_one_variance_by_dedup": F(1, 2)})

    saturation = []
    for n in (1, 2, 4, 8):
        noise = matrix([[1 if i == j else rho for j in range(n)] for i in range(n)])
        assert_spd(noise)
        info = quadratic(inverse(noise), (1,) * n)
        expected = F(n) / (1 + (n - 1) * rho)
        assert info == expected
        saturation.append({"n": n, "information": info,
                           "posterior_variance": 1 / (1 + info),
                           "independent_variance": F(1, n + 1)})
    record("equicorrelated_observations_saturate_information", {
        "rho": rho, "rows": saturation,
        "information_limit": F(2), "posterior_variance_limit": F(1, 3)})

    swapped = Contract(basis="synthetic-swapped-e1-e0-v1")
    local_b = observation("basis-b", "read", (0, 1), 1, contract=swapped)
    error = reject(lambda: merged_posterior([[o], [local_b]]), "contract mismatch")
    transform = matrix([[0, 1], [1, 0]])
    transformed_feature = tuple(v[0] for v in mul(inverse(transform), col(local_b.feature)))
    aligned = observation("basis-b", "read", transformed_feature, 1)
    aligned_post = merged_posterior([[o], [aligned]])
    wrong_basis = observation("basis-b", "read", (0, 1), 1)
    wrong_post = merged_posterior([[o], [wrong_basis]])
    assert aligned_post["covariance"][0][0] == F(1, 3)
    assert aligned_post["covariance"][1][1] == 1
    assert wrong_post["covariance"][0][0] == wrong_post["covariance"][1][1] == F(1, 2)
    record("basis_mismatch_rejected_and_aligned_merge_recovers", {
        "error": error, "local_to_global_feature": transformed_feature,
        "correct_first_action_covariance": tuple(row[:2] for row in aligned_post["covariance"][:2]),
        "incorrect_unaligned_covariance": tuple(row[:2] for row in wrong_post["covariance"][:2])})

    changed_norm = observation("norm", "read", (1, 0), 1,
                               contract=Contract(normalization="different-scale"))
    changed_units = observation("units", "read", (1, 0), 1,
                                contract=Contract(target_units="different-units"))
    record("normalization_and_units_mismatch_rejected", {
        "errors": [reject(lambda: merged_posterior([[x]]), "contract mismatch")
                   for x in (changed_norm, changed_units)]})

    gain, comm, evaluation = F(1, 6), F(1, 8), F(1, 8)
    net = gain - comm - evaluation
    assert net == F(-1, 12)
    record("communication_and_evaluation_cost_can_exceed_gain", {
        "risk_gain": gain, "communication_cost_in_synthetic_risk_units": comm,
        "evaluation_cost_in_synthetic_risk_units": evaluation,
        "net": net, "measured_real_cost": False})

    true_parameter, before_mean, observation_value = F(0), F(0), F(2)
    after_mean = observation_value / 2
    before_error = (before_mean - true_parameter) ** 2
    after_error = (after_mean - true_parameter) ** 2
    assert before_error == 0 and after_error == 1
    record("realized_frequentist_squared_error_can_increase", {
        "true_parameter": true_parameter, "observed_y": observation_value,
        "realized_squared_errors": (before_error, after_error),
        "Bayesian_posterior_variances": (F(1), F(1, 2)),
        "note": "The rational y is a deterministic control; an open neighborhood also worsens error under Gaussian noise."})

    decision_prior = col((1, 0, 0, 0))
    misleading = observation("noisy-search", "search", (1, 0), 4)
    decision_post = merged_posterior([[misleading]], prior_mean=decision_prior)
    assert decision_post["mean"][0][0] == 1 and decision_post["mean"][2][0] == 2
    true_scores, prior_scores = (F(1), F(0)), (F(1), F(0))
    posterior_scores = (decision_post["mean"][0][0], decision_post["mean"][2][0])
    best = lambda scores: max(range(len(scores)), key=scores.__getitem__)
    correctness = (int(best(prior_scores) == best(true_scores)),
                   int(best(posterior_scores) == best(true_scores)))
    variance_sum = decision_post["covariance"][0][0] + decision_post["covariance"][2][2]
    assert correctness == (1, 0) and variance_sum == F(3, 2)
    record("realized_classification_utility_can_decrease", {
        "true_action_scores": true_scores, "prior_mean_scores": prior_scores,
        "posterior_mean_scores": posterior_scores, "argmax_correctness": correctness,
        "latent_query_sum_of_posterior_variances": (F(2), variance_sum)})

    actual_zero = observation("actual-zero", "search", (1, 0), 0)
    actual = merged_posterior([[actual_zero]], prior_mean=prior_mean)
    assert actual["mean"][2][0] == F(1, 2) and actual["covariance"][2][2] == F(1, 2)
    record("explicitly_observed_zero_remains_a_valid_observation", {
        "observed_target": F(0), "posterior_mean": F(1, 2),
        "posterior_variance": F(1, 2), "missing_value_imputation": False})

    return {"schema": "participant-scaling-exact-results-v1", "model_calls": 0,
            "real_users": 0, "real_operator_evidence": 0,
            "production_activation": False, "arithmetic": "fractions.Fraction",
            "controls_passed": len(controls), "controls_failed": 0,
            "controls": controls}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run_controls()
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_text())
    assert [c["name"] for c in result["controls"]] == protocol["planned_controls"]
    assert result["controls_passed"] == 18
    args.output.write_text(json.dumps(encode(result), ensure_ascii=False, indent=2) + "\n")
    print("PASS: 18 exact Fraction controls; 0 model calls; 0 real users; production=false")


if __name__ == "__main__":
    main()
