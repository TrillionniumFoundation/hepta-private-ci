"""Finite controlled recursive utility with a monotone implicit temporal driver.

The finite model is explicit. F64 residuals are diagnostics, not outward-rounded
enclosures. This module does not estimate transitions or mutate preferences.
"""

from dataclasses import dataclass
import math


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name + " must be a finite scalar")
    return float(value)


@dataclass(frozen=True)
class Driver:
    dt: float
    c: float
    rho: float
    gamma: float

    def __post_init__(self):
        for name in ("dt", "c", "rho", "gamma"):
            finite(getattr(self, name), name)
        if self.dt < 0 or self.rho < 0 or self.gamma < 0:
            raise ValueError("dt, rho and gamma must be nonnegative")
        if not all(math.isfinite(number) for number in
                   (1.0 + self.dt * self.rho, self.dt * self.gamma, self.dt * self.c)):
            raise ValueError("Unrepresentable implicit driver coefficients")

    def solve(self, continuation_ce):
        q = finite(continuation_ce, "continuation CE")
        a, b = 1.0 + self.dt * self.rho, self.dt * self.gamma
        d = math.fsum((q, self.dt * self.c))
        if not math.isfinite(d) or not math.isfinite(abs(d) + b):
            raise ValueError("Unrepresentable implicit root bracket")
        low, high = (d - b) / a, (d + b) / a
        value = d / a
        iterations = 0
        for iterations in range(1, 129):
            residual = math.fsum((a * value, b * math.tanh(value), -d))
            if abs(residual) <= 4e-15 * max(1.0, abs(d), b):
                break
            if residual > 0:
                high = value
            else:
                low = value
            derivative = a + b * (1.0 - math.tanh(value) ** 2)
            trial = value - residual / derivative
            if not low < trial < high:
                trial = low / 2.0 + high / 2.0
            if trial == value:
                break
            value = trial
        residual = math.fsum((a * value, b * math.tanh(value), -d))
        if not math.isfinite(value) or abs(residual) > 2e-12 * max(1.0, abs(d), b):
            raise ArithmeticError("Implicit root did not meet the declared F64 residual tolerance")
        derivative = a + b * (1.0 - math.tanh(value) ** 2)
        return {
            "value": value, "iterations": iterations, "equation_residual_f64": residual,
            "minimum_real_equation_slope": a,
            "d_value_d_continuation_ce": 1.0 / derivative,
            "d_value_d_c": self.dt / derivative,
            "d_value_d_rho": -self.dt * value / derivative,
            "d_value_d_gamma": -self.dt * math.tanh(value) / derivative,
            "numerics": "F64 point solution; the reported residual is not a directed-rounding error bound",
        }


@dataclass(frozen=True)
class Outcome:
    count: int
    successor: int
    reward: float


@dataclass(frozen=True)
class Action:
    name: str
    driver: Driver
    outcomes: tuple


def entropic_count_value(values, counts, eta):
    eta = finite(eta, "eta")
    if eta <= 0 or not values or len(values) != len(counts):
        raise ValueError("A positive eta and nonempty aligned joint law are required")
    values = tuple(finite(value, "joint reward plus continuation") for value in values)
    if any(type(count) is not int or count <= 0 for count in counts):
        raise ValueError("Joint law counts must be positive integers")
    total = sum(counts)
    if total > 2**63 - 1:
        raise ValueError("Count total exceeds the bounded count profile")
    minimum = min(values)
    differences = [value - minimum for value in values]
    if not all(math.isfinite(value) for value in differences):
        raise ValueError("Unrepresentable payoff range")
    terms = [count * math.exp(-eta * difference) for count, difference in zip(counts, differences)]
    total_terms = math.fsum(terms)
    if eta * max(differences) <= 0.5:
        deviation = math.fsum(count * math.expm1(-eta * difference)
                              for count, difference in zip(counts, differences)) / total
        result = minimum - math.log1p(deviation) / eta
    else:
        result = minimum - math.log(total_terms / total) / eta
    if not math.isfinite(result):
        raise ArithmeticError("Unrepresentable entropic continuation")
    tilted = [term / total_terms for term in terms]
    probabilities = [count / total for count in counts]
    return {
        "value": result, "d_value_d_payoff": tilted,
        "d_value_d_logit": [(p - w) / eta for p, w in zip(probabilities, tilted)],
        "logit_derivative_convention": "Perturb log(count) then renormalize the finite law; integer observations themselves are not differentiable",
    }


def validate_model(stages, terminal, eta):
    if not 1 <= len(stages) <= 64 or not 1 <= len(terminal) <= 64:
        raise ValueError("Expected 1..64 stages and terminal states")
    if finite(eta, "eta") <= 0:
        raise ValueError("eta must be positive")
    tuple(finite(value, "terminal") for value in terminal)
    successor_count, total_outcomes = len(terminal), 0
    for layer in reversed(stages):
        if not 1 <= len(layer) <= 64:
            raise ValueError("Expected 1..64 states per layer")
        for actions in layer:
            if not 1 <= len(actions) <= 32 or len({a.name for a in actions}) != len(actions):
                raise ValueError("Expected 1..32 distinctly named feasible actions per state")
            for action in actions:
                if not isinstance(action.driver, Driver) or not isinstance(action.name, str) or not action.name:
                    raise ValueError("Invalid action profile")
                if not 1 <= len(action.outcomes) <= 64:
                    raise ValueError("Expected 1..64 joint outcomes per action")
                for outcome in action.outcomes:
                    if type(outcome.successor) is not int or not 0 <= outcome.successor < successor_count:
                        raise ValueError("Joint outcome must reference a state in the next layer")
                    if type(outcome.count) is not int or outcome.count <= 0:
                        raise ValueError("Positive integer joint outcome count required")
                    finite(outcome.reward, "reward")
                if sum(outcome.count for outcome in action.outcomes) > 2**63 - 1:
                    raise ValueError("Action count total exceeds profile")
                total_outcomes += len(action.outcomes)
        successor_count = len(layer)
    if total_outcomes > 65536:
        raise ValueError("Total declared joint outcomes exceeds bounded work profile")
    return total_outcomes


def plan(stages, terminal, eta=2.0, policy=None):
    """Backward evaluation or maximization of the complete declared finite model.

    policy, when supplied, chooses a deterministic action index at every state.
    Legal actions and true transition/reward/driver profiles are caller inputs.
    """
    work = validate_model(stages, terminal, eta)
    if policy is not None and (len(policy) != len(stages) or
                              any(len(p) != len(layer) for p, layer in zip(policy, stages))):
        raise ValueError("Fixed policy must cover every state in every stage")
    next_values, layers, selections = tuple(map(float, terminal)), [], []
    for stage_index in range(len(stages) - 1, -1, -1):
        current_values, state_records, chosen = [], [], []
        for state_index, actions in enumerate(stages[stage_index]):
            estimates = []
            for action in actions:
                ce = entropic_count_value(
                    [outcome.reward + next_values[outcome.successor] for outcome in action.outcomes],
                    [outcome.count for outcome in action.outcomes], eta)
                solved = action.driver.solve(ce["value"])
                estimates.append({"action": action.name, "continuation": ce, "implicit": solved})
            if policy is None:
                index = max(range(len(actions)), key=lambda k: (estimates[k]["implicit"]["value"], -k))
            else:
                index = policy[stage_index][state_index]
                if type(index) is not int or not 0 <= index < len(actions):
                    raise ValueError("Fixed policy selects an undeclared action")
            current_values.append(estimates[index]["implicit"]["value"])
            state_records.append(estimates)
            chosen.append(index)
        layers.append({"values": current_values, "all_actions": state_records})
        selections.append(chosen)
        next_values = tuple(current_values)
    return {"values": list(reversed(layers)), "policy": list(reversed(selections)),
            "declared_joint_outcomes": work, "eta": eta,
            "scope": "Exact finite-model recursion evaluated in ordinary F64; no estimated-law, population, HIA or continuous-time optimality claim"}
