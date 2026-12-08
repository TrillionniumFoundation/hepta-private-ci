"""Independent exact peer of the finite law-control manuscript; no author imports."""

from fractions import Fraction as F
import argparse
import hashlib
import itertools
import json
from pathlib import Path


DOCUMENT_SHA = "e3e813d2896e9a5b7a89557453cb8d3866ae6264693ed5dde371dbc9b77d383e"
ORIGINAL_DOCUMENT_SHA = (
    "8632cb9e5c98af59718d157ae2a84101729a6daa5e61711c0f8f3db69af90fdd"
)
NVAR = 4


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def encode(value):
    if isinstance(value, F):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Polynomial:
    """Sparse formal polynomial with rational coefficients, four indeterminates."""

    def __init__(self, terms=None):
        self.terms = {m: F(c) for m, c in (terms or {}).items() if c}

    @classmethod
    def constant(cls, value):
        return cls({(0,) * NVAR: F(value)})

    @classmethod
    def variable(cls, index):
        exponents = [0] * NVAR
        exponents[index] = 1
        return cls({tuple(exponents): F(1)})

    @staticmethod
    def convert(value):
        return value if isinstance(value, Polynomial) else Polynomial.constant(value)

    def __add__(self, other):
        result = dict(self.terms)
        for powers, coefficient in self.convert(other).terms.items():
            result[powers] = result.get(powers, F()) + coefficient
        return Polynomial(result)

    __radd__ = __add__

    def __neg__(self):
        return Polynomial({m: -c for m, c in self.terms.items()})

    def __sub__(self, other):
        return self + (-self.convert(other))

    def __rsub__(self, other):
        return self.convert(other) - self

    def __mul__(self, other):
        result = {}
        for m, a in self.terms.items():
            for n, b in self.convert(other).terms.items():
                powers = tuple(x + y for x, y in zip(m, n, strict=True))
                result[powers] = result.get(powers, F()) + a * b
        return Polynomial(result)

    __rmul__ = __mul__

    def __pow__(self, exponent):
        require(type(exponent) is int and exponent >= 0, "Nonnegative power required")
        result = self.constant(1)
        for _ in range(exponent):
            result = result * self
        return result


def polynomial_identities():
    r, a, b, q = [Polynomial.variable(i) for i in range(4)]
    mean = r * a + (1 - r) * b
    rows = {}

    def check(name, left, right):
        difference = left - right
        require(not difference.terms, name)
        rows[name] = {"coefficient_difference": {}, "identically_zero": True}

    check(
        "shared_prefix_variance_identity_all_real_parameters",
        2 * r * (a - q) ** 2 + 2 * (1 - r) * (b - q) ** 2 - 2 * (mean - q) ** 2,
        2 * r * (1 - r) * (a - b) ** 2,
    )
    p = r
    cross = p * q + (1 - p) * (1 - q)
    target = q**2 + (1 - q) ** 2
    at_half = -1 + target
    check(
        "maximal_anticorrelation_left_global_optimum",
        1 - 2 * p - 2 * cross + target - at_half,
        4 * q * (F(1, 2) - p),
    )
    check(
        "maximal_anticorrelation_right_global_optimum",
        2 * p - 1 - 2 * cross + target - at_half,
        4 * (1 - q) * (p - F(1, 2)),
    )
    x, y, z = r, a, b
    p = x + (1 - x) * y - x * z
    cost = x + (1 - x) * y + x * z
    check("all_continuous_policies_cost_equals_p_plus_two_xz", cost, p + 2 * x * z)
    risk = 2 * (p - F(3, 4)) ** 2
    check(
        "penalized_global_certificate_all_continuous_policies",
        risk + F(1, 2) * cost - F(11, 32),
        2 * (p - F(5, 8)) ** 2 + x * z,
    )
    check(
        "budget_global_certificate_all_continuous_policies",
        risk - F(1, 8),
        2 * (p - F(1, 2)) ** 2 + F(1, 2) - p,
    )
    check(
        "budget_multiplier_certificate_all_continuous_policies",
        risk + cost - F(1, 2) - F(1, 8),
        2 * (p - F(1, 2)) ** 2 + 2 * x * z,
    )
    return rows


def bernoulli(probability):
    return (1 - probability, probability)


def risk(p, q=F(3, 4), epsilon=F()):
    return 2 * (1 - epsilon) * (p - q) ** 2


def kernel(left, right, epsilon):
    return F(1) if left == right else epsilon


def observed_u(students, targets, epsilon):
    pp = kernel(students[0], students[1], epsilon)
    qq = kernel(targets[0], targets[1], epsilon)
    pq = sum((kernel(s, t, epsilon) for s in students for t in targets), F()) / 2
    return pp + qq - pq


def pair_expectation(student_pairs, q, epsilon):
    value, mass = F(), F()
    events = []
    target = bernoulli(q)
    for pair, pair_mass in student_pairs:
        for targets in itertools.product((0, 1), repeat=2):
            probability = pair_mass * target[targets[0]] * target[targets[1]]
            utility = observed_u(pair, targets, epsilon)
            mass += probability
            value += probability * utility
            events.append((pair, targets, probability, utility))
    require(mass == 1, "Complete joint mass differs")
    return value, events


def independent_pairs(p):
    law = bernoulli(p)
    return [(v, law[v[0]] * law[v[1]]) for v in itertools.product((0, 1), repeat=2)]


def shared_prefix_examples():
    profiles = [
        (F(1, 3), F(1, 4), F(3, 4), F(2, 3)),
        (F(1, 2), F(0), F(1), F(3, 4)),
        (F(2, 5), F(1, 5), F(2, 3), F(1, 2)),
    ]
    output = []
    for r, a, b, q in profiles:
        p = r * a + (1 - r) * b
        conditional_a, events_a = pair_expectation(independent_pairs(a), q, F())
        conditional_b, events_b = pair_expectation(independent_pairs(b), q, F())
        mixed, events_mixed = pair_expectation(independent_pairs(p), q, F())
        shared = r * conditional_a + (1 - r) * conditional_b
        variance = 2 * r * (1 - r) * (a - b) ** 2
        require(shared == mixed + variance, "Shared-prefix exact identity failed")
        output.append(
            {
                "r_a_b_q": (r, a, b, q),
                "p": p,
                "shared_risk": shared,
                "independent_mixture_risk": mixed,
                "conditional_embedding_variance": variance,
                "complete_events": len(events_a) + len(events_b) + len(events_mixed),
            }
        )
    return output


def coupling_examples():
    rows = []
    for p, q, epsilon in itertools.product(
        [F(i, 4) for i in range(5)], [F(1, 4), F(1, 2), F(3, 4)], [F(0), F(1, 3)]
    ):
        both_one = max(F(), 2 * p - 1)
        pairs = [
            ((0, 0), 1 - 2 * p + both_one),
            ((0, 1), p - both_one),
            ((1, 0), p - both_one),
            ((1, 1), both_one),
        ]
        require(all(w >= 0 for _, w in pairs), "Infeasible symmetric coupling")
        value, events = pair_expectation(pairs, q, epsilon)
        expected = (1 - epsilon) * (
            abs(2 * p - 1) - 2 * (p * q + (1 - p) * (1 - q)) + q * q + (1 - q) ** 2
        )
        require(value == expected, "Coupling formula differs from all complete events")
        rows.append(
            {
                "p": p,
                "q": q,
                "epsilon": epsilon,
                "risk": value,
                "complete_event_count_including_zero_mass": len(events),
            }
        )
    q = F(3, 4)
    wrong = next(
        r["risk"]
        for r in rows
        if r["p"] == F(1, 2) and r["q"] == q and not r["epsilon"]
    )
    right = next(
        r["risk"] for r in rows if r["p"] == q and r["q"] == q and not r["epsilon"]
    )
    require(wrong == -F(3, 8) and right == -F(1, 8), "Named coupling witnesses changed")
    require(1 / (3 + wrong) == F(8, 21) > F(1, 3), "Flat harmonic witness changed")
    return rows


def trajectory_flow(policy):
    """Enumerate actual two-step action paths; policy=(a00,a01,a10,a11)."""
    states = {(0, F(0)): F(1)}
    flows = []
    for time in range(2):
        next_states, action_flow = {}, {(s, a): F() for s in (0, 1) for a in (0, 1)}
        for (state, cost), probability in states.items():
            flip = policy[2 * time + state]
            for action, choice_probability in enumerate(bernoulli(flip)):
                transition_mass = probability * choice_probability
                new = (state ^ action, cost + action)
                next_states[new] = next_states.get(new, F()) + transition_mass
                action_flow[(state, action)] += transition_mass
        require(sum(next_states.values(), F()) == 1, "Transition mass lost")
        flows.append(action_flow)
        states = next_states
    p = sum((w for (s, _), w in states.items() if s), F())
    cost = sum((w * c for (_, c), w in states.items()), F())
    return p, cost, states, flows


def deterministic_population():
    rows = []
    for policy in itertools.product((F(0), F(1)), repeat=4):
        p, cost, _, _ = trajectory_flow(policy)
        rows.append(
            {
                "policy": policy,
                "p": p,
                "cost": cost,
                "risk": risk(p),
                "penalized": risk(p) + cost / 2,
            }
        )
    require(
        len(rows) == 16 and min(r["penalized"] for r in rows) == F(5, 8),
        "Complete deterministic population changed",
    )
    return rows


def linear_minimum(g, lam, deterministic):
    return min(
        g[0] * (1 - r["p"]) + g[1] * r["p"] + lam * r["cost"] for r in deterministic
    )


def two_step_bellman(g, lam):
    values = tuple(g)
    levels = [values]
    for _ in range(2):
        values = tuple(min(values[s], lam + values[1 - s]) for s in (0, 1))
        levels.append(values)
    return values[0], levels


def flow_certificates(deterministic):
    optimum_policy = (F(1, 4), F(2, 3), F(1, 2), F(0))
    p, cost, states, flows = trajectory_flow(optimum_policy)
    require(
        (p, cost, risk(p) + cost / 2) == (F(5, 8), F(5, 8), F(11, 32)),
        "Continuous policy optimum differs",
    )
    terminal_g = (2 * ((1 - p) - F(1, 4)), 2 * (p - F(3, 4)))
    lower_linear, levels = two_step_bellman(terminal_g, F(1, 2))
    require(
        lower_linear == F(1, 4) == linear_minimum(terminal_g, F(1, 2), deterministic),
        "Linear Bellman and all deterministic tables differ",
    )
    # Independently recover the same occupation flow by a root distribution over
    # all 16 deterministic policy tables. This is a law representation, not a
    # prescription to share one random table across MMD students.
    aggregate_p, aggregate_cost, mixture_mass = F(), F(), F()
    for row in deterministic:
        weight = F(1)
        for action, probability in zip(row["policy"], optimum_policy, strict=True):
            weight *= probability if action else 1 - probability
        mixture_mass += weight
        aggregate_p += weight * row["p"]
        aggregate_cost += weight * row["cost"]
    require(
        (mixture_mass, aggregate_p, aggregate_cost) == (F(1), p, cost),
        "Flow mixture failed",
    )
    gap_rows, reciprocal_rows = [], []
    candidates = [
        (x, F(2, 3), y, z)
        for x, y, z in itertools.product((F(0), F(1, 2), F(1)), repeat=3)
    ]
    candidates.append(optimum_policy)
    for policy in candidates:
        p, cost, _, _ = trajectory_flow(policy)
        value = risk(p) + cost / 2
        g = (2 * ((1 - p) - F(1, 4)), 2 * (p - F(3, 4)))
        current_linear = g[0] * (1 - p) + g[1] * p + cost / 2
        rho = current_linear - linear_minimum(g, F(1, 2), deterministic)
        require(rho >= 0 and value - rho <= F(11, 32) <= value, "Gap(8) failed")
        gap_rows.append(
            {"policy": policy, "p": p, "cost": cost, "F": value, "rho": rho}
        )
        lower = max(F(), value - rho)
        for c0 in (F(1, 2), F(3), F(7)):
            actual = 1 / (c0 + F(11, 32)) - 1 / (c0 + value)
            bound = (value - lower) / ((c0 + lower) * (c0 + value))
            require(0 <= actual <= bound, "Reciprocal gap(10) failed")
            reciprocal_rows.append(
                {"policy": policy, "c0": c0, "actual_gap": actual, "upper": bound}
            )
    feasible = [
        (F(0), F(0), F(0)),
        (F(0), F(1, 4), F(1)),
        (F(0), F(1, 2), F(1)),
        (F(1, 4), F(0), F(0)),
        (F(1, 4), F(1, 3), F(0)),
        (F(1, 8), F(1, 4), F(1, 4)),
    ]
    budget_rows = []
    for x, y, z in feasible:
        policy = (x, F(2, 3), y, z)
        p, cost, _, _ = trajectory_flow(policy)
        require(cost <= F(1, 2), "Declared candidate is not budget feasible")
        g = (2 * ((1 - p) - F(1, 4)), 2 * (p - F(3, 4)))
        for lam in (F(0), F(1, 2), F(1), F(2)):
            rho = (
                g[0] * (1 - p)
                + g[1] * p
                + lam * cost
                - linear_minimum(g, lam, deterministic)
            )
            bound = rho + lam * (F(1, 2) - cost)
            require(0 <= risk(p) - F(1, 8) <= bound, "Budget gap(9) failed")
            budget_rows.append(
                {
                    "policy": policy,
                    "p": p,
                    "cost": cost,
                    "lambda": lam,
                    "rho": rho,
                    "risk": risk(p),
                    "gap_upper": bound,
                }
            )
    zero = [
        r
        for r in budget_rows
        if r["policy"] == (F(1, 4), F(2, 3), F(1, 3), F(0)) and r["lambda"] == 1
    ]
    require(
        len(zero) == 1 and zero[0]["rho"] == 0 and zero[0]["risk"] == F(1, 8),
        "Budget optimal certificate missing",
    )
    require(1 / (3 + F(1, 8)) == F(8, 25), "Budget flat value changed")
    return {
        "optimal_policy": optimum_policy,
        "optimal_terminal_and_cost": (F(5, 8), F(5, 8)),
        "optimal_F": F(11, 32),
        "linear_bellman_levels": levels,
        "exact_path_law": list(states.items()),
        "occupation_flows": flows,
        "gap8_rows": gap_rows,
        "gap9_rows": budget_rows,
        "gap10_rows": reciprocal_rows,
    }


def perturbed_model(policy, delta0, errors, decoder_error, cost_errors):
    probability = delta0
    distributions = [probability]
    cost = F()
    for time in range(2):
        a0, a1 = policy[2 * time : 2 * time + 2]
        cost += (1 - probability) * a0 + probability * a1 + cost_errors[time]
        e = errors[time]
        flip0 = e + (1 - 2 * e) * a0
        flip1 = e + (1 - 2 * e) * a1
        probability = (1 - probability) * flip0 + probability * (1 - flip1)
        distributions.append(probability)
    output = decoder_error + (1 - 2 * decoder_error) * probability
    return output, cost, distributions


def tv_examples():
    profiles = [
        (
            F(1, 64),
            (F(1, 128), F(1, 64)),
            F(1, 128),
            F(1, 32),
            F(1, 64),
            (F(1, 128), F(1, 256)),
        ),
        (F(0), (F(0), F(1, 16)), F(0), F(0), F(0), (F(0), F(0))),
        (F(1, 8), (F(1, 4), F(1, 4)), F(1, 8), F(1, 8), F(1, 8), (F(1, 16), F(1, 16))),
    ]
    policies = [
        (F(0),) * 4,
        (F(1),) * 4,
        (F(1, 4), F(2, 3), F(1, 2), F(0)),
        (F(1, 4), F(2, 3), F(1, 3), F(0)),
        (F(1, 2),) * 4,
    ]
    rows = []
    for profile, policy in itertools.product(profiles, policies):
        d0, errors, ed, eta, ek, ec = profile
        p, c, states = perturbed_model(policy, F(0), (F(0), F(0)), F(0), (F(0), F(0)))
        pp, cc, ss = perturbed_model(policy, d0, errors, ed, ec)
        deltas = [min(F(1), d0 + sum(errors[:t], F())) for t in range(3)]
        require(
            all(abs(a - b) <= d for a, b, d in zip(states, ss, deltas, strict=True)),
            "TV propagation failed",
        )
        output_bound = min(F(1), deltas[2] + ed)
        require(abs(p - pp) <= output_bound, "Decoder TV failed")
        H = risk(p)
        Htilde = 2 * (1 - 2 * ek) * (pp - (F(3, 4) + eta)) ** 2
        risk_bound = 4 * output_bound + 4 * eta + 4 * ek
        cost_bound = sum((deltas[t] + ec[t] for t in range(2)), F())
        require(
            abs(H - Htilde) <= risk_bound and abs(c - cc) <= cost_bound,
            "Risk/cost transfer failed",
        )
        Ferror = abs(H + c / 2 - Htilde - cc / 2)
        require(
            Ferror <= risk_bound + cost_bound / 2, "Complete objective transfer failed"
        )
        rows.append(
            {
                "profile": profile,
                "policy": policy,
                "actual_TV": abs(p - pp),
                "output_TV_bound": output_bound,
                "risk_error": abs(H - Htilde),
                "risk_bound": risk_bound,
                "cost_error": abs(c - cc),
                "cost_bound": cost_bound,
                "objective_error": Ferror,
                "objective_bound": risk_bound + cost_bound / 2,
            }
        )
    restriction = []
    for epsilon in (F(1, 10), F(1, 4), F(1)):
        w = 1 / (1 + epsilon)
        gap = 2 * (1 - w) ** 2
        require(
            w <= 1
            and (1 + epsilon) * w == 1
            and gap == 2 * (epsilon / (1 + epsilon)) ** 2
            and gap > 0,
            "Feasible-set contraction counterexample failed",
        )
        restriction.append(
            {
                "epsilon": epsilon,
                "approximate_optimal_w": w,
                "true_feasible": True,
                "pointwise_objective_error": F(0),
                "approximate_gap": F(0),
                "true_gap": gap,
            }
        )
    return rows, restriction


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--document", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(
        sha(args.document) == DOCUMENT_SHA,
        "Peer document is not the revised frozen bytes",
    )
    polynomial = polynomial_identities()
    shared = shared_prefix_examples()
    coupled = coupling_examples()
    deterministic = deterministic_population()
    certificates = flow_certificates(deterministic)
    tv, restriction = tv_examples()
    result = {
        "schema": "hepta.law-state-control.independent-peer.v1",
        "status": "passed",
        "document_sha256": DOCUMENT_SHA,
        "original_document_sha256": ORIGINAL_DOCUMENT_SHA,
        "checker_sha256": sha(__file__),
        "author_checker_imported_or_executed": False,
        "formal_polynomial_identities": polynomial,
        "shared_prefix_cases": shared,
        "arbitrary_coupling_cases": coupled,
        "all_deterministic_policies": deterministic,
        "flow_and_gap_certificates": certificates,
        "TV_transfer_cases": tv,
        "constraint_set_contraction_counterexamples": restriction,
        "counts": {
            "universal_polynomial_identities": len(polynomial),
            "shared_prefix_profiles": len(shared),
            "shared_prefix_and_marginal_complete_events": sum(
                r["complete_events"] for r in shared
            ),
            "coupling_profiles": len(coupled),
            "coupling_complete_events_including_zero_mass": sum(
                r["complete_event_count_including_zero_mass"] for r in coupled
            ),
            "complete_deterministic_Markov_policies": len(deterministic),
            "gap8_candidates": len(certificates["gap8_rows"]),
            "gap9_candidate_multiplier_pairs": len(certificates["gap9_rows"]),
            "gap10_candidate_shift_pairs": len(certificates["gap10_rows"]),
            "TV_same_policy_profiles": len(tv),
            "constraint_set_counterexamples": len(restriction),
        },
        "scope": "Exact finite witnesses and formal all-parameter polynomial identities plus manual theorem proof review; no neural model, actual policy performance, or all-world approximation certificate.",
        "Torch_imports": 0,
        "neural_calls": 0,
        "autograd_calls": 0,
        "optimizer_steps": 0,
        "media_created_or_decoded": 0,
    }
    require(
        sha(args.document) == DOCUMENT_SHA, "Document changed during the exact peer"
    )
    with args.output.open("x") as handle:
        json.dump(encode(result), handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(
        json.dumps(
            {
                "status": "passed",
                "counts": result["counts"],
                "result_sha256": sha(args.output),
            }
        )
    )


if __name__ == "__main__":
    main()
