"""Exact Gaussian integration-by-parts check for a nonseparable tree proxy."""

from fractions import Fraction as F
from math import comb


def add(left, right):
    result = dict(left)
    for powers, coefficient in right.items():
        result[powers] = result.get(powers, F(0)) + coefficient
    return {powers: coefficient for powers, coefficient in result.items() if coefficient}


def multiply(left, right):
    result = {}
    for (i, j), a in left.items():
        for (k, l), b in right.items():
            powers = i + k, j + l
            result[powers] = result.get(powers, F(0)) + a * b
    return result


def derivative(poly, axis):
    result = {}
    for powers, coefficient in poly.items():
        if powers[axis]:
            target = list(powers)
            target[axis] -= 1
            result[tuple(target)] = coefficient * powers[axis]
    return result


def moment(order, mean, sigma):
    total = F(0)
    for even in range(0, order + 1, 2):
        double_factorial = 1
        for k in range(1, even, 2):
            double_factorial *= k
        total += comb(order, even) * mean ** (order - even) * sigma ** even * double_factorial
    return total


def expectation(poly, means, sigmas):
    return sum(coefficient * moment(i, means[0], sigmas[0]) * moment(j, means[1], sigmas[1])
               for (i, j), coefficient in poly.items())


def verify():
    results = []
    for theta in (F(1, 4), F(1, 3), F(1, 2), F(2, 3)):
        means, sigmas, mean_derivatives = (theta, 2 * theta + F(1, 3)), (F(1, 2), F(3, 4)), (F(1), F(2))
        q = {(1, 1): F(1), (1, 0): F(1), (0, 1): F(2)}
        proxy = add(multiply(q, q), {(2, 1): theta})
        score = {(1, 0): mean_derivatives[0] / sigmas[0] ** 2,
                 (0, 1): mean_derivatives[1] / sigmas[1] ** 2,
                 (0, 0): -sum(d * m / s ** 2 for d, m, s in zip(mean_derivatives, means, sigmas, strict=True))}
        score_side = expectation(multiply(proxy, score), means, sigmas)
        transport_difference = sum(mean_derivatives[axis] * expectation(derivative(proxy, axis), means, sigmas)
                                   for axis in (0, 1))
        explicit_fixed_derivative = expectation({(2, 1): F(1)}, means, sigmas)
        assert score_side == transport_difference
        assert explicit_fixed_derivative != 0
        assert transport_difference + explicit_fixed_derivative != score_side
        results.append({"theta": str(theta), "E_proxy_times_joint_Gaussian_score": str(score_side),
                        "E_D_transport_minus_D_fixed": str(transport_difference),
                        "E_D_fixed": str(explicit_fixed_derivative),
                        "wrong_transport_only_detected": True})
    return {"proxy": "(y1*y2+y1+2*y2)^2+theta*y1^2*y2", "profiles": results,
            "all_exact_components_passed": True,
            "scope": "Exact identity for nonseparable nonlinear proxy; no neural variance claim"}
