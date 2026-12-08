"""Independent exact checks of the failed-complete-root moment cone.

One already published H2 finite law is reused, with new score moments. No
model grid, PRNG, neural library, provider job or optimizer is invoked.
"""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


ZERO = (F(0), F(0))
ZM = ((F(0), F(0)), (F(0), F(0)))


def add(*vectors):
    return tuple(sum(values, F(0)) for values in zip(*vectors, strict=True))


def scale(k, vector):
    return tuple(k * value for value in vector)


def outer(a, b):
    return tuple(tuple(x * y for y in b) for x in a)


def madd(*matrices):
    return tuple(add(*rows) for rows in zip(*matrices, strict=True))


def mscale(k, matrix):
    return tuple(scale(k, row) for row in matrix)


def determinant(matrix):
    if len(matrix) == 1:
        return matrix[0][0]
    return sum(((-1) ** column * matrix[0][column] * determinant(tuple(
        tuple(value for j, value in enumerate(row) if j != column) for row in matrix[1:]))
        for column in range(len(matrix))), F(0))


def psd(matrix):
    assert all(matrix[i][j] == matrix[j][i] for i in range(len(matrix)) for j in range(len(matrix)))
    minors = []
    for n in range(1, len(matrix) + 1):
        for indices in itertools.combinations(range(len(matrix)), n):
            minor = determinant(tuple(tuple(matrix[i][j] for j in indices) for i in indices))
            assert minor >= 0
            minors.append(minor)
    return minors


def cone(row):
    q, d, total, failed = row
    lower = madd(mscale(F(1, 2), total), mscale(-1, failed))
    return psd(((q - F(1, 2), *d), *((d[i], *lower[i]) for i in range(2))))


def proposal(probability, direction, children):
    q, d, total, failed = F(0), ZERO, ZM, ZM
    for action, mass in enumerate((1 - probability, probability)):
        child_q, child_d, child_total, child_failed = children[action]
        score = tuple(F(action) - probability if j == direction else F(0) for j in range(2))
        q += mass * child_q
        d = add(d, scale(mass, add(scale(child_q, score), child_d)))
        total = madd(total, mscale(mass, madd(outer(score, score), child_total)))
        failed = madd(failed, mscale(mass, madd(mscale(1 - child_q, outer(score, score)),
            mscale(-1, outer(score, child_d)), mscale(-1, outer(child_d, score)), child_failed)))
    result = (q, d, total, failed)
    cone(result)
    return result


def renew(attempt, beta):
    q, d, total, failed = attempt
    c = 1 - beta; denominator = beta + c * q
    result = (q / denominator, scale(beta / denominator**2, d), mscale(1 / denominator, total),
        madd(mscale(beta / denominator**2, failed), mscale(2 * c * beta / denominator**3, outer(d, d))))
    cone(result)
    return result


def polynomial_add(*polynomials):
    result = {}
    for polynomial in polynomials:
        for exponent, coefficient in polynomial.items():
            result[exponent] = result.get(exponent, F(0)) + coefficient
    return {exponent: coefficient for exponent, coefficient in result.items() if coefficient}


def polynomial_scale(k, polynomial):
    return {exponent: k * coefficient for exponent, coefficient in polynomial.items() if k * coefficient}


def polynomial_multiply(a, b):
    result = {}
    for ea, ca in a.items():
        for eb, cb in b.items():
            exponent = tuple(x + y for x, y in zip(ea, eb, strict=True))
            result[exponent] = result.get(exponent, F(0)) + ca * cb
    return {exponent: coefficient for exponent, coefficient in result.items() if coefficient}


def symbolic_cone_identity():
    one, q, c = {(0, 0): F(1)}, {(1, 0): F(1)}, {(0, 1): F(1)}
    beta = polynomial_add(one, polynomial_scale(-1, c))
    denominator = polynomial_add(beta, polynomial_multiply(c, q))
    delta = polynomial_add(q, polynomial_scale(-F(1, 2), one))
    gamma = polynomial_add(q, polynomial_scale(-F(1, 2), denominator))
    left = polynomial_add(polynomial_multiply(polynomial_add(one, polynomial_scale(-1, polynomial_multiply(c, q))), gamma),
                          polynomial_scale(-1, polynomial_multiply(beta, delta)))
    right = polynomial_multiply(polynomial_multiply(c, polynomial_add(one, polynomial_scale(-F(1, 2), c))),
                                polynomial_multiply(q, polynomial_add(one, polynomial_scale(-1, q))))
    assert polynomial_add(left, polynomial_scale(-1, right)) == {}


def encode(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def decode(value):
    return F(value["numerator"], value["denominator"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).parent / "scheduled_flow_native_candidate/SCHEDULED_FLOW_FRACTION_RESULTS.json"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == "d7d2a12ee4adcaa1c7e730bbadd19764f095e219e802fe610c5b3d174d03ada3"
    previous = json.loads(source.read_bytes())["rows"][0]
    symbolic_cone_identity()
    weights = (F(2, 5), F(3, 5))
    policies = ((F(1, 3), (F(2, 5), F(3, 5))), (F(2, 3), (F(1, 4), F(3, 4))))
    terminal = ((F(1), F(2)), (F(3, 2), F(4, 3)))
    classes = []
    for p, rs in policies:
        children = [renew(proposal(r, 1, [(1 / utility, ZERO, ZM, ZM) for utility in utilities]), F(1, 2))
                    for r, utilities in zip(rs, terminal, strict=True)]
        classes.append(renew(proposal(p, 0, children), F(1, 2)))
    q = sum((w * row[0] for w, row in zip(weights, classes, strict=True)), F(0))
    d = add(*(scale(w, row[1]) for w, row in zip(weights, classes, strict=True)))
    total = madd(*(mscale(w, row[2]) for w, row in zip(weights, classes, strict=True)))
    failed = madd(*(mscale(w, row[3]) for w, row in zip(weights, classes, strict=True)))
    root_minors = cone((q, d, total, failed))
    expected_gradient = tuple(decode(value) for value in previous["direct_global_logU_gradient"])
    assert q == decode(previous["global_q"]) and scale(-1 / q, d) == expected_gradient
    success = madd(total, mscale(-1, failed))
    cycle_second = madd(mscale(1 / q, failed), mscale(2 / q**2, outer(d, d)))
    difference = madd(mscale(1 / q, success), mscale(-1, cycle_second))
    uncapped_minors = psd(difference)
    cap_rows, moment, coefficient = [], ZM, F(0)
    for n in range(1, 9):
        moment = madd(failed, mscale(1 - q, moment), mscale(2 * coefficient, outer(d, d)))
        coefficient = (1 - (1 - q)**n) / q
        closed = madd(mscale(coefficient, failed),
                      mscale(2 / q * (coefficient - n * (1 - q)**(n - 1)), outer(d, d)))
        assert moment == closed
        minor = psd(madd(mscale(coefficient, success), mscale(-1, closed)))
        if n in (1, 8):
            cap_rows.append({"whole_root_cap": n, "second_moment": moment, "raw_success_minus_cycle_minors": minor})
    # Derive failure-K moments directly from the single H2 rational PGF.
    denominator, derivative, second_derivative = F(5), F(-14), F(44)
    failure_k_second = 2 * derivative**2 / denominator**3 - (second_derivative + derivative) / denominator**2
    assert failure_k_second == F(242, 125)
    general_black_box = {"q": F(3, 4), "d": F(3, 4), "V": F(9, 4), "W": F(3, 4)}
    cq, cd = general_black_box["q"], general_black_box["d"]
    assert general_black_box["W"] / cq - cd**2 / cq**2 == 0
    assert general_black_box["V"] / cq + cd**2 / cq**2 == 4
    result = {"status": "passed", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "One existing H2 law, two public classes and two actor directions; zero random/neural/provider calls",
        "symbolic_retry_cone_coefficient_identity": True, "global_q": q, "global_gradient_matches_old_exact_result": expected_gradient,
        "global_query_cone_all_principal_minors": root_minors,
        "uncapped_raw_success_minus_cycle_covariance": difference,
        "uncapped_difference_all_principal_minors": uncapped_minors, "whole_root_caps": cap_rows,
        "all_N1_through_N8_recurrences_match_closed_form": True,
        "fixed_half_H2_failure_K_second": failure_k_second, "general_black_box_counterexample": general_black_box,
        "primitive_cap_covariance_dominance_claimed": False}
    with args.output.open("x") as stream:
        json.dump(encode(result), stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps({"status": "passed", "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
