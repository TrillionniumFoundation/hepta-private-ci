"""Finite controlled recursive utility with a monotone implicit temporal driver.

The finite model is explicit. F64 residuals are diagnostics, not outward-rounded
enclosures. This module does not estimate transitions or mutate preferences.
"""

from dataclasses import dataclass
import math


def finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a finite scalar")
    try:
        value = float(value)
    except OverflowError as error:
        raise ValueError(name + " is outside the finite F64 profile") from error
    if not math.isfinite(value):
        raise ValueError(name + " must be a finite scalar")
    return value


def exprel_minus_one(value):
    """expm1(x)/x - 1 for |x|<=0.5, without subtracting nearly equal values."""
    term, terms = value / 2.0, []
    for order in range(1, 33):
        terms.append(term)
        term *= value / (order + 2)
    return math.fsum(terms)


def log1prel_minus_one(value):
    """log1p(x)/x - 1 for -0.5<=x<=0, including its zero limit."""
    term, terms = -value / 2.0, []
    for order in range(1, 65):
        terms.append(term)
        term *= -value * (order + 1) / (order + 2)
    return math.fsum(terms)


@dataclass(frozen=True)
class Driver:
    dt: float
    c: float
    rho: float
    gamma: float

    def __post_init__(self):
        for name in ("dt", "c", "rho", "gamma"):
            object.__setattr__(self, name, finite(getattr(self, name), name))
        if self.dt < 0 or self.rho < 0 or self.gamma < 0:
            raise ValueError("dt, rho and gamma must be nonnegative")
        if not all(math.isfinite(number) for number in
                   (1.0 + self.dt * self.rho, self.dt * self.gamma, self.dt * self.c)):
            raise ValueError("Unrepresentable implicit driver coefficients")

    def solve(self, continuation_ce):
        q = finite(continuation_ce, "continuation CE")
        a, b = 1.0 + self.dt * self.rho, self.dt * self.gamma
        try:
            d = math.fsum((q, self.dt * self.c))
        except OverflowError as error:
            raise ArithmeticError("Implicit RHS exceeds the supported finite F64 profile") from error
        scale = max(a, b, 1.0)
        an, bn, target = a / scale, b / scale, abs(d) / scale
        magnitude, sign = abs(d), -1.0 if d < 0 else 1.0

        def equation(y):
            tail_exp = math.exp(-2.0 * y)
            sech_squared = (4.0 * tail_exp) / (1.0 + tail_exp) ** 2
            if y <= 1.0:
                residual = math.fsum((an * y, bn * math.tanh(y), -target))
            else:
                tail = 2.0 * tail_exp / (1.0 + tail_exp)
                residual = math.fsum((an * y, -(magnitude - b) / scale, -bn * tail))
            return residual, an + bn * sech_squared

        low, high = max(0.0, (magnitude - b) / a), magnitude / a
        if b:
            tail_radius = max(1.0, 1.0 + (math.log(2.0) + math.log(b) - math.log(a)) / 2.0)
            # Positive-root enclosure: y <= max(0,(|D|-B)/A) + tail_radius.
            # These endpoints are ordinary F64 and are not a rigorous enclosure.
            high = min(high, low + tail_radius)
        value = min(high, max(low, target / (an + bn)))
        iterations, converged = 0, False
        for iterations in range(1, 257):
            residual, derivative = equation(value)
            step = residual / derivative
            if residual == 0.0 or abs(step) <= 8.0 * math.ulp(value):
                converged = True
                break
            if residual > 0:
                high = value
            else:
                low = value
            trial = value - step
            guard = (high - low) / 10.0
            if not math.isfinite(trial) or not low + guard < trial < high - guard:
                trial = low / 2.0 + high / 2.0
            if trial == value or high - low <= 8.0 * math.ulp(value):
                converged = True
                break
            value = trial
        residual, derivative = equation(value)
        if not converged or not math.isfinite(value):
            raise ArithmeticError("Implicit root failed the declared F64 step/bracket termination profile")
        value *= sign
        dc = (self.dt / scale) / derivative
        result = {
            "value": value, "iterations": iterations, "equation_residual_f64": residual * scale * sign,
            "equation_residual_normalized_f64": residual * sign,
            "minimum_real_equation_slope": a,
            "d_value_d_continuation_ce": (1.0 / scale) / derivative,
            "d_value_d_c": dc,
            "d_value_d_rho": -value * dc,
            "d_value_d_gamma": -math.tanh(value) * dc,
            "equation_normalization_scale": scale,
            "residual_definition": "Unscaled A*y+B*tanh(y)-D and its normalized counterpart, from stable tail form for |y|>1",
            "numerics": "F64 point solution with scaled equation and step/bracket stopping; no directed-rounding error enclosure",
        }
        if any(not math.isfinite(result[key]) for key in
               ("value", "equation_residual_f64", "equation_residual_normalized_f64", "d_value_d_continuation_ce", "d_value_d_c", "d_value_d_rho", "d_value_d_gamma")):
            raise ArithmeticError("Implicit value or requested derivative is not representable in F64")
        return result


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
    probabilities = [count / total for count in counts]
    if max(differences) == 0.0:
        return {"value": minimum, "d_value_d_payoff": probabilities,
                "d_value_d_logit": [0.0] * len(values),
                "logit_derivative_convention": "Perturb log(count) then renormalize; integer counts themselves are not differentiable"}
    terms = [count * math.exp(-eta * difference) for count, difference in zip(counts, differences)]
    total_terms = math.fsum(terms)
    if eta * max(differences) <= 0.5:
        corrections = [exprel_minus_one(-eta * difference) for difference in differences]
        positive_h = [difference * (1.0 + correction) for difference, correction in zip(differences, corrections)]
        k = math.fsum(p * h for p, h in zip(probabilities, positive_h))
        deviation = -eta * k
        # Exact identity: min + k*log1prel(-eta*k). Splitting the mean and
        # correction also avoids cancellation between a huge negative minimum
        # and its positive risk-neutral offset.
        mean = math.fsum(p * value for p, value in zip(probabilities, values))
        first_correction = math.fsum(p * difference * correction
                                     for p, difference, correction in zip(probabilities, differences, corrections))
        result = math.fsum((mean, first_correction, k * log1prel_minus_one(deviation)))
        logit_gradient = [(p * (h - k)) / (1.0 + deviation) for p, h in zip(probabilities, positive_h)]
    else:
        normalized_moment = total_terms / total
        if normalized_moment >= 0.5:
            # A large payoff spread may occur only on a very rare atom. Keep
            # its small moment deviation and law derivative instead of
            # rounding a nearly-one ratio or p-tau to exactly one/zero.
            exp_deviations = [math.expm1(-eta * difference) for difference in differences]
            deviation = math.fsum(p * u for p, u in zip(probabilities, exp_deviations))
            result = minimum - math.log1p(deviation) / eta
            positive_h = [difference * (1.0 + exprel_minus_one(-eta * difference))
                          if eta * difference <= 0.5 else -u / eta
                          for difference, u in zip(differences, exp_deviations)]
            k = math.fsum(p * h for p, h in zip(probabilities, positive_h))
            logit_gradient = [(p * (h - k)) / (1.0 + deviation) for p, h in zip(probabilities, positive_h)]
        else:
            result = minimum - math.log(normalized_moment) / eta
            logit_gradient = [(p - term / total_terms) / eta for p, term in zip(probabilities, terms)]
    if not math.isfinite(result):
        raise ArithmeticError("Unrepresentable entropic continuation")
    tilted = [term / total_terms for term in terms]
    if any(not math.isfinite(value) for value in tilted + logit_gradient):
        raise ArithmeticError("Unrepresentable entropic derivative")
    return {
        "value": result, "d_value_d_payoff": tilted,
        "d_value_d_logit": logit_gradient,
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
