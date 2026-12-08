"""Independent formal-polynomial review of the recursive-properness families.

No author module is imported or executed. Polynomial coefficient identities
hold for indeterminates; positivity and logarithm monotonicity are reviewed
analytically, rather than inferred from a finite parameter grid.
"""

from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
VARIABLES = ("q", "A", "B", "p", "a", "b", "d", "x", "y", "beta", "i")
ZERO = (0,) * len(VARIABLES)


class Polynomial:
    def __init__(self, coefficients):
        if isinstance(coefficients, (int, Q)):
            coefficients = {ZERO: Q(coefficients)}
        self.terms = {key: Q(value) for key, value in coefficients.items() if value}

    @classmethod
    def variable(cls, name):
        powers = list(ZERO)
        powers[VARIABLES.index(name)] = 1
        return cls({tuple(powers): Q(1)})

    def __add__(self, other):
        if not isinstance(other, Polynomial):
            other = Polynomial(other)
        result = dict(self.terms)
        for key, value in other.terms.items():
            result[key] = result.get(key, Q(0)) + value
        return Polynomial(result)

    __radd__ = __add__

    def __neg__(self):
        return Polynomial({key: -value for key, value in self.terms.items()})

    def __sub__(self, other):
        return self + (-other if isinstance(other, Polynomial) else -Q(other))

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        if not isinstance(other, Polynomial):
            other = Polynomial(other)
        result = {}
        for left, x in self.terms.items():
            for right, y in other.terms.items():
                powers = tuple(a + b for a, b in zip(left, right, strict=True))
                result[powers] = result.get(powers, Q(0)) + x * y
        return Polynomial(result)

    __rmul__ = __mul__

    def __pow__(self, power):
        assert isinstance(power, int) and power >= 0
        result = Polynomial(1)
        for _ in range(power):
            result = result * self
        return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    pins = {
        "research/portfolio_control_v5/RECURSIVE_PROPERNESS_TWO_PARAMETER_FAMILIES.zh-CN.md":
            "bc65fe27065d725dd18a27a03c5caf11ad2b2a39d5c4e76c760bf99f0824f32e",
        "portfolio_math/verify_recursive_properness_parameter_families_v1.py":
            "8a6af0d9abeac836f664cd5070a49b2db0bc6d9758fb5e7ee542f8ac7834a321",
        "portfolio_math/RECURSIVE_PROPERNESS_PARAMETER_FAMILIES_EXACT_V1.json":
            "ecc88b3613435b948110fc3f9a1701a06e0d1a369fc123f86d2671253fc24a1d",
    }
    for path, expected in pins.items():
        assert digest(ROOT / path) == expected
    q, A, B, p, a, b, d, x, y, beta, instant = map(Polynomial.variable, VARIABLES)
    denominator = q * (A + B * (1 - q)) + (1 - q) * (A + B * q)
    numerator = q * (A + B * (1 - q))
    curvature = a - 2 * b + d
    objective = a * (1 - p) ** 2 + 2 * b * p * (1 - p) + d * p**2
    identities = {
        "g_difference_cross_multiplied": (
            x * (beta + instant * y) - y * (beta + instant * x),
            beta * (x - y),
        ),
        "gprime_difference_sign_factor": (
            beta * ((beta + instant * y) ** 2 - (beta + instant * x) ** 2),
            beta * instant * (y - x) * (2 * beta + instant * (x + y)),
        ),
        "Brier_derivative_at_truth_chain_rule_factor": (
            q * (q - 1) * d + (1 - q) * q * a,
            q * (1 - q) * (a - d),
        ),
        "Brier_argument_order": (q**2 - (1 - q)**2, 2 * q - 1),
        "particle_stationarity_denominator": (denominator, A + 2 * B * q * (1 - q)),
        "particle_shift_from_truth": (
            numerator - q * denominator,
            B * q * (1 - q) * (1 - 2 * q),
        ),
        "particle_shift_from_half": (2 * numerator - denominator, A * (2 * q - 1)),
        "particle_upper_probability_boundary": (
            denominator - numerator, (1 - q) * (A + B * q),
        ),
        "quadratic_continuous_domain_completion_of_square": (
            curvature * (objective - a) + (a - b)**2,
            (curvature * p - (a - b))**2,
        ),
    }
    checked = {}
    for name, (left, right) in identities.items():
        difference = left - right
        assert not difference.terms, name
        checked[name] = {"left_nonzero_monomials": len(left.terms),
                         "right_nonzero_monomials": len(right.terms),
                         "difference_nonzero_monomials": 0}
    g = lambda z: z / (Q(1, 10) + z)
    at_half = g(Q(1, 10) + Q(1, 4))
    at_endpoint = (g(Q(1, 10)) + g(Q(11, 10))) / 2
    assert at_half == Q(7, 9) and at_endpoint == Q(17, 24) < at_half
    current_q, current_A, current_B = Q(3, 4), Q(7, 8), Q(1, 8)
    current_optimum = (current_A * current_q + current_B * current_q * (1 - current_q)) / (
        current_A + 2 * current_B * current_q * (1 - current_q))
    assert current_optimum == Q(87, 118)
    author = json.loads((ROOT / "portfolio_math/RECURSIVE_PROPERNESS_PARAMETER_FAMILIES_EXACT_V1.json").read_bytes())
    assert author["complete_parameter_profiles"] == 486
    assert author["global_quadratic_gap_identities"] == 2968
    result = {
        "schema": "hepta.recursive-properness.parameter-families-root-peer.v1",
        "status": "analytic_proof_and_formal_polynomial_identities_passed",
        "reviewed_pins": pins,
        "reviewer_sha256": digest(Path(__file__)),
        "formal_polynomial_indeterminates": list(VARIABLES),
        "exact_polynomial_identities": checked,
        "manual_analytic_checks": {
            "Brier": "The chain rule yields equation (1). Positive denominators and the gprime difference factor establish a strictly negative derivative for i>0 and 1/2<q<1, and the reversed sign for 0<q<1/2; this is a local statement.",
            "log_score": "Differentiate the two log-loss terms before substituting p=q. Their report derivatives cancel q and 1-q, giving equation (2); log monotonicity and strictly decreasing gprime prove the same local direction. No rational-valued logarithm was asserted.",
            "particle_convexity": "For all q in [0,1], at least one of 2q/s and 2(1-q)/s is positive; strict monotonicity of g makes (a-b)+(d-b)>0, including q endpoints and i=0.",
            "particle_vertex": "g differences have factors 2beta/(sA), q/(A+Bq), and (1-q)/(A+B(1-q)). Cancelling the common positive factor yields the stated numerator/denominator. The coefficient identity proves the unique global minimum on the full continuous simplex.",
            "particle_direction": "A>0, B>=0 and q in [0,1] make the denominator positive. The truth and half shift identities establish strict movement toward but not across 1/2 when i>0 and q is interior away from 1/2. Degenerate cases have exactly zero shift and retain strict quadratic convexity.",
            "conditional_strictness": "A strict downstream improvement propagates to a specified root only with positive probability conditional on that root's information; unconditional positive probability is insufficient for every root state.",
        },
        "separate_exact_witnesses": {
            "Brier_half_stationary_value": str(at_half),
            "Brier_endpoint_value": str(at_endpoint),
            "current_bridge_parameter_vertex": str(current_optimum),
        },
        "author_receipt_observed_not_reexecuted": {"profiles": 486, "gap_identities": 2968},
        "scope": {"author_modules_imported": 0, "author_checker_executed": False,
                  "parameter_grid_reexecuted": False, "neural_calls": 0, "optimizer_steps": 0,
                  "random_draws": 0, "frozen_scientific_source_modified": False},
    }
    output = ROOT / "audit/RECURSIVE_PARAMETER_FAMILIES_ROOT_PEER_V1.json"
    with output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps({"path": str(output), "sha256": digest(output), "identities": len(checked)}))


if __name__ == "__main__":
    main()
