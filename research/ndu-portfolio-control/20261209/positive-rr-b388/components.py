"""Exact finite-state and auxiliary-cost checks of the positive RR candidate."""

from copy import deepcopy
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json

from positive_rr import Profile, capped_mean, draw_shape, evaluate_exact, harmonic, validate_shape
from positive_rr import digest, factor_bindings, retained_tree_value, whole_tree_score_surrogate


@dataclass(frozen=True)
class Dual:
    value: F
    derivative: F = F(0)

    def __add__(self, other):
        other = dual(other)
        return Dual(self.value + other.value, self.derivative + other.derivative)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, -self.derivative)

    def __sub__(self, other):
        return self + -dual(other)

    def __rsub__(self, other):
        return dual(other) - self

    def __mul__(self, other):
        other = dual(other)
        return Dual(self.value * other.value,
                    self.derivative * other.value + self.value * other.derivative)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = dual(other)
        return Dual(self.value / other.value,
                    (self.derivative * other.value - self.value * other.derivative) / other.value ** 2)

    def __rtruediv__(self, other):
        return dual(other) / self

    def __pow__(self, exponent):
        assert type(exponent) is int and exponent >= 0
        result = Dual(F(1))
        for _ in range(exponent):
            result *= self
        return result

    def detach(self):
        return Dual(self.value)


def dual(value):
    return value if isinstance(value, Dual) else Dual(F(value))


def add_mass(destination, key, value):
    destination[key] = destination.get(key, Dual(F(0))) + value


def convolve_complements(left, right):
    # Z/M = 1-2**(-k); None denotes Z/M=1, so its complement is zero.
    result = {}
    for k, a in left.items():
        for l, b in right.items():
            target = None if k is None or l is None else k + l
            add_mass(result, target, a * b)
    return result


def exact_laws(profile, theta_value, prefix_derivative_multiplier=1):
    theta = Dual(theta_value, F(1))
    laws = {(profile.horizon, 0): {1: Dual(F(1))}, (profile.horizon, 1): {None: Dual(F(1))}}
    population = {(profile.horizon, 0): Dual(F(1, 2)), (profile.horizon, 1): Dual(F(1))}
    capped = dict(population)
    upper = profile.constants()[0]
    for depth in range(profile.horizon - 1, -1, -1):
        for state in (0, 1):
            p = theta if state == 0 else (1 + theta) / 2
            if depth == 0:
                p = Dual(p.value, p.derivative * prefix_derivative_multiplier)
            marginal = {}
            for following, mass in ((0, 1 - p), (1, p)):
                for key, child_mass in laws[depth + 1, following].items():
                    add_mass(marginal, key, mass * child_mass)
            result, power = {}, {0: Dual(F(1))}
            for count, shape_mass in profile.child_count_law(depth):
                power = convolve_complements(power, marginal)
                for key, mass in power.items():
                    add_mass(result, key, shape_mass * mass)
            total_mass = sum(result.values(), Dual(F(0)))
            assert total_mass == Dual(F(1))
            laws[depth, state] = result
            z_population = (1 - p) * population[depth + 1, 0] + p * population[depth + 1, 1]
            population[depth, state] = harmonic(z_population, profile.income[depth], profile.beta[depth])
            z_capped = (1 - p) * capped[depth + 1, 0] + p * capped[depth + 1, 1]
            capped[depth, state] = capped_mean(z_capped, profile, depth)
            expected = sum((mass * upper[depth] * (1 if key is None else 1 - F(1, 2 ** key))
                            for key, mass in result.items()), Dual(F(0)))
            assert expected == capped[depth, state]
    return laws, population, capped


def convolution(left, right):
    result = {}
    for i, a in left.items():
        for j, b in right.items():
            result[i + j] = result.get(i + j, F(0)) + a * b
    return result


def exact_cost_law(profile, kind):
    law = {1: F(1)} if kind == "leaves" else {0: F(1)}
    for depth in range(profile.horizon - 1, -1, -1):
        child = law if kind == "leaves" else {k + 1: mass for k, mass in law.items()}
        power, law = {0: F(1)}, {}
        for count, shape_mass in profile.child_count_law(depth):
            power = convolution(power, child)
            for k, mass in power.items():
                law[k] = law.get(k, F(0)) + shape_mass * mass
        assert sum(law.values()) == 1
    return law


def finite_profile(theta, cap):
    profile = Profile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), cap)
    laws, population, capped = exact_laws(profile, theta)
    ideal, finite = population[0, 0], capped[0, 0]
    B = F(profile.bounds()["root_bias_bound"])
    assert 0 <= ideal.value - finite.value <= B
    upper = profile.constants()[0][0]
    variance = sum(mass.value * (upper * (1 if k is None else 1 - F(1, 2 ** k))) ** 2
                   for k, mass in laws[0, 0].items()) - finite.value ** 2
    dropped = exact_laws(profile, theta, 0)[2][0, 0]
    doubled = exact_laws(profile, theta, 2)[2][0, 0]
    assert dropped.value == doubled.value == finite.value
    assert dropped.derivative != finite.derivative and doubled.derivative != finite.derivative
    # Aggregated outcome score is the conditional mean of the whole unique-edge
    # score. Its expectation supplies a separate exact first-order check.
    expected_score_gradient = sum(upper * (1 if k is None else 1 - F(1, 2 ** k)) * mass.derivative
                                  for k, mass in laws[0, 0].items())
    assert expected_score_gradient == finite.derivative
    return {"theta": str(theta), "cap_L": cap, "root_distinct_value_atoms": len(laws[0, 0]),
            "population_inverse": str(ideal.value), "capped_estimator_expectation": str(finite.value),
            "actual_downward_bias": str(ideal.value - finite.value), "bias_bound": str(B),
            "actual_downward_bias_float": float(ideal.value - finite.value), "bias_bound_float": float(B),
            "population_derivative": str(ideal.derivative), "capped_objective_derivative": str(finite.derivative),
            "full_unique_edge_score_expectation": str(expected_score_gradient),
            "wrong_omitted_first_prefix_score": str(dropped.derivative),
            "wrong_doubled_first_prefix_score": str(doubled.derivative),
            "exact_estimator_variance": str(variance), "variance_float": float(variance),
            "all_exact_checks_passed": True}


def shape_controls():
    profile = Profile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), 4)
    records = []
    for keep in (False, True):
        shape = draw_shape(profile, lambda address, trial, probability: (keep, {"deterministic_component": True}))
        expected = validate_shape(shape, profile)
        executed = {"transition": 0, "leaf": 0}
        def transition(state, address):
            executed["transition"] += 1
            return {"path": address}
        def leaf(state, address):
            executed["leaf"] += 1
            return F(1, 2) if sum(address) % 2 == 0 else F(1)
        result, values, actual = evaluate_exact(shape, profile, {"path": ()}, deepcopy,
                                                transition, leaf, lambda state: str(state))
        assert executed["transition"] == expected["core_callbacks"]
        assert executed["leaf"] == expected["leaf_callbacks"]
        leaf_product = F(1)
        for address, value in values.items():
            if len(address) == 3:
                leaf_product *= 1 - value
        assert result == F(16, 19) * (1 - leaf_product)
        records.append({"all_auxiliary_continuations": keep, "value": str(result),
                        "actual_mathematical_callback_invocations": executed, "shape_counts": actual})
    assert records[0]["shape_counts"]["core_callbacks"] == 3
    assert records[1]["shape_counts"]["core_callbacks"] == 155
    assert records[1]["shape_counts"]["leaf_callbacks"] == 125
    rejected = 0
    altered = deepcopy(shape)
    altered["children"].pop()
    try:
        validate_shape(altered, profile)
    except ValueError:
        rejected += 1
    for invalid in ("negative_income", "zero_terminal", "negative_cap"):
        try:
            Profile((F(-1, 16) if invalid == "negative_income" else F(1, 16),) * 3,
                    (F(1),) * 3, (F(0) if invalid == "zero_terminal" else F(1, 2), F(1)),
                    -1 if invalid == "negative_cap" else 4)
        except ValueError:
            rejected += 1
    assert rejected == 4
    return {"extreme_shapes": records, "invalid_profiles_or_shapes_rejected": rejected}


def expanded_gradient_component():
    profile = Profile((F(1, 16),) * 2, (F(1),) * 2, (F(1, 2), F(1)), 1)
    profile_hash = digest(profile.specification())
    upper, r, _, _, _ = profile.constants()
    def shapes(address):
        depth = len(address)
        base = {"address": list(address), "depth": depth, "profile_sha256": profile_hash}
        if depth == profile.horizon:
            return [({**base, "terminal": True}, F(1))]
        result = []
        for count, mass in profile.child_count_law(depth):
            for children in product(*(shapes(address + (j,)) for j in range(count))):
                node = {**base, "auxiliary_coins": [{"trial": 0, "probability": str(r[depth]),
                        "continue": count == 2, "receipt": {"exact_component": True}}],
                        "children": [row[0] for row in children]}
                joint = mass
                for _, p in children:
                    joint *= p
                result.append((node, joint))
        return result
    theta = Dual(F(1, 3), F(1))
    exact_total = Dual(F(0))
    mass_total = raw_total = centered_total = duplicated_total = F(0)
    worlds = 0
    all_shapes = shapes(())
    for shape, shape_mass in all_shapes:
        counts = validate_shape(shape, profile)
        expected = factor_bindings(shape, profile, ())
        descendants = {}
        def leaf_count(node):
            count = 1 if node["depth"] == profile.horizon else sum(leaf_count(c) for c in node["children"])
            descendants[tuple(node["address"])] = count
            return count
        leaf_count(shape)
        for bits in product((0, 1), repeat=counts["core_callbacks"]):
            stream = iter(bits)
            probability = Dual(shape_mass)
            leaves, scores = {}, {}
            def visit(node, state):
                nonlocal probability
                address = tuple(node["address"])
                if node["depth"] == profile.horizon:
                    leaves[address] = Dual(F(1, 2) if state == 0 else F(1))
                    return
                p = theta if state == 0 else (1 + theta) / 2
                for child in node["children"]:
                    outcome = next(stream)
                    selected = p if outcome else 1 - p
                    probability *= selected
                    child_address = tuple(child["address"])
                    scores[child_address] = selected.derivative / selected.value
                    visit(child, outcome)
            visit(shape, 0)
            value = retained_tree_value(shape, profile, leaves, dual)
            raw, centered, duplicated = [], [], []
            for edge_id, (family, address) in expected.items():
                baseline = retained_tree_value(shape, profile, leaves, dual,
                                               (address, Dual(F(3, 4) * upper[len(address)])))
                row = {"edge_id": edge_id, "family": family, "subtree": address,
                       "log_factor": Dual(F(0), scores[address]), "outside_subtree_baseline": Dual(F(0))}
                raw.append(row)
                centered.append({**row, "outside_subtree_baseline": baseline})
                duplicated.append({**row, "log_factor": Dual(F(0), scores[address] * descendants[address])})
            g0 = whole_tree_score_surrogate(value, raw, expected)
            g1 = whole_tree_score_surrogate(value, centered, expected)
            bad = whole_tree_score_surrogate(value, duplicated, expected)
            assert g0.value == g1.value == bad.value == value.value
            exact_total += probability * value
            mass_total += probability.value
            raw_total += probability.value * g0.derivative
            centered_total += probability.value * g1.derivative
            duplicated_total += probability.value * bad.derivative
            worlds += 1
    assert mass_total == 1
    assert exact_total.derivative == raw_total == centered_total
    assert duplicated_total != raw_total
    assert exact_total == exact_laws(profile, F(1, 3))[2][0, 0]
    return {"auxiliary_shapes": len(all_shapes), "expanded_joint_worlds": worlds,
            "exact_expectation": str(exact_total.value), "exact_derivative": str(exact_total.derivative),
            "whole_tree_raw_score_expectation": str(raw_total),
            "whole_subtree_centered_expectation": str(centered_total),
            "wrong_prefix_score_duplicated_per_descendant_leaf": str(duplicated_total),
            "all_exact_checks_passed": True}


def main():
    root = Path(__file__).resolve().parent
    profiles = [finite_profile(theta, cap) for cap in (0, 1, 2, 4)
                for theta in (F(1, 3), F(1, 2))]
    cost_rows = []
    for cap in (0, 1, 2, 4, 5):
        profile = Profile((F(1, 16),) * 3, (F(1),) * 3, (F(1, 2), F(1)), cap)
        row = {"cap_L": cap, "bounds": profile.bounds(), "cost": profile.expected_cost()}
        row["root_bias_bound_float"] = float(F(row["bounds"]["root_bias_bound"]))
        if cap <= 4:
            for kind in ("leaves", "cores"):
                law = exact_cost_law(profile, kind)
                expectation = sum(k * mass for k, mass in law.items())
                target = row["cost"]["expected_capped_leaves" if kind == "leaves" else "expected_capped_core_callbacks"]
                assert expectation == F(target)
                row[kind + "_cost_distribution"] = {
                    "support_size": len(law), "minimum": min(law), "maximum": max(law),
                    "expectation": str(expectation), "expectation_float": float(expectation),
                    "probability_exceeding_15": str(sum(mass for k, mass in law.items() if k > 15))}
        cost_rows.append(row)
    result = {"schema": "hepta.positive-complement-rr.components.v1", "all_components_passed": True,
              "finite_state_profiles": profiles, "cost_and_bias_planning": cost_rows,
              "deterministic_shape_controls": shape_controls(),
              "expanded_variable_tree_gradient": expanded_gradient_component(),
              "neural_paths": 0, "optimizer_updates": 0,
              "uncapped_population_unbiasedness_claim_is_analytic_not_finite_simulation": True,
              "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                                 for name in ("positive_rr.py", "components.py")}}
    (root / "COMPONENT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"all_components_passed": True, "finite_state_profiles": len(profiles),
                      "cap4_bias_bound": cost_rows[3]["root_bias_bound_float"],
                      "cap4_expected_leaves": float(F(cost_rows[3]["cost"]["expected_capped_leaves"])),
                      "cap4_expected_core": float(F(cost_rows[3]["cost"]["expected_capped_core_callbacks"])),
                      "neural_paths": 0, "optimizer_updates": 0}))


if __name__ == "__main__":
    main()
