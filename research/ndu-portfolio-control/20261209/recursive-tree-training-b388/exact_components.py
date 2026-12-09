"""Exact whole-tree score/pathwise identities and negative controls.

Finite rational enumeration is a mathematical component check, not a neural
training experiment. Both adaptive conditional probabilities and a nonzero
explicit payoff derivative are exercised.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json

from tree_objective import Node, ScoreTerm, build_surrogate, root_inverse
from gaussian_component import verify as verify_gaussian_proxy
from error_bounds import value_bias, planning_table


@dataclass(frozen=True)
class Dual:
    value: F
    derivative: F = F(0)

    def __add__(self, other):
        other = as_dual(other)
        return Dual(self.value + other.value, self.derivative + other.derivative)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, -self.derivative)

    def __sub__(self, other):
        return self + -as_dual(other)

    def __rsub__(self, other):
        return as_dual(other) - self

    def __mul__(self, other):
        other = as_dual(other)
        return Dual(self.value * other.value,
                    self.derivative * other.value + self.value * other.derivative)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = as_dual(other)
        return Dual(self.value / other.value,
                    (self.derivative * other.value - self.value * other.derivative) / other.value ** 2)

    def __rtruediv__(self, other):
        return as_dual(other) / self

    def detach(self):
        return Dual(self.value)


def as_dual(value):
    return value if isinstance(value, Dual) else Dual(F(value))


def transform(value):
    return value / (1 + value / 16)


def transform_derivative(value):
    return 1 / (1 + value / 16) ** 2


def branch_probability(theta, first_bit):
    return theta if first_bit == 0 else (1 + theta) / 2


def leaf(theta, first_bit, second_bit, slope):
    return ((F(1, 2), F(3, 4)), (F(5, 8), F(15, 16)))[first_bit][second_bit] + slope * theta


def population(theta, slope):
    children = []
    for first_bit in (0, 1):
        p = branch_probability(theta, first_bit)
        mean = (1 - p) * leaf(theta, first_bit, 0, slope) + p * leaf(theta, first_bit, 1, slope)
        children.append(transform(mean))
    return transform((1 - theta) * children[0] + theta * children[1])


def one_world(theta, slope, n0, n1, bits):
    probability = Dual(F(1))
    children, scores, offset = [], [], 0
    for i in range(n0):
        first_bit = bits[offset]
        offset += 1
        first_mass = theta if first_bit else 1 - theta
        probability *= first_mass
        scores.append((f"root/{i}", (i,), first_mass.derivative / first_mass.value))
        p = branch_probability(theta, first_bit)
        leaves = []
        for j in range(n1):
            second_bit = bits[offset]
            offset += 1
            second_mass = p if second_bit else 1 - p
            probability *= second_mass
            scores.append((f"root/{i}/{j}", (i, j), second_mass.derivative / second_mass.value))
            leaves.append(Node((i, j), inverse=leaf(theta, first_bit, second_bit, slope)))
        children.append(Node((i,), tuple(leaves), income=F(1, 16), beta=F(1)))
    tree = Node((), tuple(children), income=F(1, 16), beta=F(1))
    root = root_inverse(tree)
    terms, expected = [], {}
    raw_terms = []
    for edge_id, address, score in scores:
        log_factor = Dual(F(0), score)
        baseline = root_inverse(tree, (address, Dual(F(3, 4))))
        family = "core_H" if len(address) == 1 else "text"
        terms.append(ScoreTerm(edge_id, family, address, log_factor, baseline))
        raw_terms.append(ScoreTerm(edge_id, family, address, log_factor, Dual(F(0))))
        expected[edge_id] = family, address
    centered = build_surrogate(tree, terms, expected)
    raw = build_surrogate(tree, raw_terms, expected)
    assert raw.value == centered.value == root.value
    child_values = [root_inverse(child) for child in children]
    root_adjoint = transform_derivative(sum(v.value for v in child_values) / n0)
    wrong = root.derivative
    for _, address, score in scores:
        if len(address) == 1:
            coefficient = root_adjoint * child_values[address[0]].value / n0
        else:
            i, j = address
            child_mean = sum(v.inverse.value for v in children[i].children) / n1
            coefficient = (root_adjoint * transform_derivative(child_mean)
                           * children[i].children[j].inverse.value / (n0 * n1))
        wrong += coefficient * score
    dropped_prefix = root.derivative + root.value * sum(score for _, address, score in scores if len(address) == 2)
    return probability, root, raw.derivative, centered.derivative, wrong, dropped_prefix


def profile(theta_value, slope, n0, n1):
    theta = Dual(theta_value, F(1))
    joint = Dual(F(0))
    mass, raw, centered, wrong, dropped, direct = (F(0),) * 6
    worlds = 0
    for bits in product((0, 1), repeat=n0 * (1 + n1)):
        p, value, g_raw, g_centered, g_wrong, g_dropped = one_world(theta, slope, n0, n1, bits)
        joint += p * value
        mass += p.value
        raw += p.value * g_raw
        centered += p.value * g_centered
        wrong += p.value * g_wrong
        dropped += p.value * g_dropped
        direct += p.value * value.derivative
        worlds += 1
    assert mass == 1
    assert joint.derivative == raw == centered
    assert wrong != joint.derivative
    assert dropped != joint.derivative
    assert direct != joint.derivative
    ideal = population(theta, slope)
    assert ideal.value >= joint.value
    certified_bias = F(value_bias((n0, n1), (F(1, 16),) * 2, (F(1),) * 2,
                                  (F(1, 2), F(1)))["downward_bias_bound"])
    assert ideal.value - joint.value <= certified_bias
    return {
        "theta": str(theta_value), "explicit_leaf_slope": str(slope), "branching": [n0, n1],
        "worlds": worlds, "probability_mass": str(mass),
        "finite_tree_expectation": str(joint.value), "population_recursive_value": str(ideal.value),
        "actual_downward_value_bias": str(ideal.value - joint.value),
        "certified_downward_bias_bound": str(certified_bias),
        "finite_tree_exact_derivative": str(joint.derivative),
        "population_exact_derivative": str(ideal.derivative),
        "actual_derivative_gap": str(joint.derivative - ideal.derivative),
        "raw_whole_tree_score_derivative": str(raw),
        "subtree_baseline_derivative": str(centered),
        "wrong_local_adjoint_score_derivative": str(wrong),
        "wrong_missing_prefix_score_derivative": str(dropped),
        "wrong_pathwise_only_derivative": str(direct),
        "all_exact_identity_checks_passed": True,
        "all_three_negative_controls_detected": True,
    }


def main():
    root = Path(__file__).resolve().parent
    profiles = [profile(theta, slope, 2, 2)
                for theta in (F(1, 4), F(1, 3), F(1, 2), F(2, 3))
                for slope in (F(0), F(1, 32))]
    # Integrating a sampled terminal variable BEFORE nonlinear recursion changes
    # the finite-tree target. It is not Rao--Blackwellization of the root itself.
    sampled = (transform(F(1, 2)) + transform(F(1))) / 2
    prematurely_integrated = transform(F(3, 4))
    assert sampled < prematurely_integrated
    result = {
        "schema": "hepta.recursive-tree-training.components.v1",
        "profiles": profiles,
        "enumerated_worlds": sum(row["worlds"] for row in profiles),
        "text_integration_negative_control": {
            "actual_one_sample_root_expectation": str(sampled),
            "root_of_integrated_leaf": str(prematurely_integrated),
            "different_targets": True,
        },
        "whole_tree_gaussian_proxy": verify_gaussian_proxy(),
        "planning_only_no_neural_runs": planning_table(),
        "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                           for name in ("tree_objective.py", "exact_components.py", "gaussian_component.py", "error_bounds.py")},
        "all_components_passed": True, "neural_paths": 0, "optimizer_updates": 0,
    }
    (root / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"all_components_passed": True, "profiles": len(profiles),
                      "enumerated_worlds": result["enumerated_worlds"],
                      "negative_controls_detected": 3 * len(profiles) + 1,
                      "neural_paths": 0, "optimizer_updates": 0}, indent=2))


if __name__ == "__main__":
    main()
