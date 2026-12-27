"""Source-only exact error propagation for one fixed finite control problem.

No model, integral, root, target or policy search is evaluated. All input
bounds, positive kernels, full state coverage and source identities require
independent certificates. Fractions are never silently made from floats.
"""
from dataclasses import dataclass
from fractions import Fraction as F


def _fraction(value, name, *, nonnegative=True):
    if type(value) is not F or (nonnegative and value < 0):
        raise TypeError(name + " must be an explicit exact Fraction")
    return value


def action_error(*, h, rho_lower, integral_error, payoff_error,
                 game_error, true_root_residual, post_fee_error):
    """Coefficients kappa>=0 and true root residual are external premises.

    Fees AFTER F inverse have coefficient one. If the goal itself is soft,
    do not count its temperature as hard-vs-soft approximation error.
    """
    values = (h, rho_lower, integral_error, payoff_error,
              game_error, true_root_residual, post_fee_error)
    for value in values:
        _fraction(value, "action error operand")
    lip = F(1) / (1 + h * rho_lower)
    score_error = integral_error + payoff_error + game_error + true_root_residual
    return {"continuation_lipschitz": lip, "score_error": score_error,
            "pre_fee_value_error": lip * score_error,
            "post_fee_error": post_fee_error,
            "total_value_error": lip * score_error + post_fee_error,
            "premises_authenticated_here": False}


@dataclass(frozen=True)
class Action:
    name: str
    epsilon: F
    sensitivity: F
    kernels: tuple
    stop: bool = False


@dataclass(frozen=True)
class State:
    residual: F
    choice_defect: F
    chosen: int
    actions: tuple


def _validate_action(action, next_size):
    if type(action) is not Action or type(action.name) is not str or not action.name:
        raise TypeError("Explicit named Action required")
    _fraction(action.epsilon, "action epsilon")
    _fraction(action.sensitivity, "action sensitivity")
    if action.sensitivity > 1 or type(action.stop) is not bool:
        raise ValueError("Nonexpansive real operator premise")
    if type(action.kernels) is not tuple:
        raise TypeError("Finite explicit kernel tuple")
    if action.stop:
        if action.sensitivity != 0 or action.kernels:
            raise ValueError("Stop has no continuation dependence")
        return
    if action.sensitivity <= 0 or not action.kernels:
        raise ValueError("Continue requires positive sensitivity and kernels")
    for probability in action.kernels:
        if type(probability) is not tuple or len(probability) != next_size:
            raise ValueError("Kernel must cover the entire next state layer")
        for mass in probability:
            _fraction(mass, "kernel probability")
        if sum(probability, F()) != 1:
            raise ValueError("Exact positive normalized kernel required")


def _transport(action, errors):
    if action.stop:
        return F()
    return action.sensitivity * max(
        sum((p * e for p, e in zip(kernel, errors)), F())
        for kernel in action.kernels)


def backward(stages, terminal_errors):
    """Return value-error and policy-regret envelopes for every finite layer.

    Each row records the SAME approximate action table's residual and selected
    action gap. 'policy_regret_direct' omits that row's unused critic residual;
    future residuals still occur inside continuation envelopes.
    """
    if type(stages) is not tuple or type(terminal_errors) is not tuple or not terminal_errors:
        raise TypeError("Explicit finite stages and nonempty terminal layer")
    for value in terminal_errors:
        _fraction(value, "terminal error")
    horizon = len(stages)
    optimal = [None] * (horizon + 1)
    policy = [None] * (horizon + 1)
    symmetric = [None] * (horizon + 1)
    direct = [None] * (horizon + 1)
    optimal[horizon] = terminal_errors
    policy[horizon] = terminal_errors
    symmetric[horizon] = tuple(2 * e for e in terminal_errors)
    direct[horizon] = tuple(F() for _ in terminal_errors)
    for t in range(horizon - 1, -1, -1):
        layer = stages[t]
        if type(layer) is not tuple or not layer:
            raise ValueError("Every state layer is explicit and nonempty")
        oe, pe, se, de = [], [], [], []
        for row in layer:
            if type(row) is not State:
                raise TypeError("Explicit State certificate")
            _fraction(row.residual, "same-table Bellman residual")
            _fraction(row.choice_defect, "same-table choice defect")
            if type(row.actions) is not tuple or not row.actions:
                raise ValueError("At least one explicitly admissible action")
            if type(row.chosen) is not int or not 0 <= row.chosen < len(row.actions):
                raise ValueError("Actual chosen admissible action index")
            for action in row.actions:
                _validate_action(action, len(optimal[t + 1]))
            best_error = max(a.epsilon + _transport(a, optimal[t + 1])
                             for a in row.actions)
            chosen = row.actions[row.chosen]
            selected_error = chosen.epsilon + _transport(chosen, policy[t + 1])
            eo = row.residual + best_error
            ep = row.residual + row.choice_defect + selected_error
            oe.append(eo)
            pe.append(ep)
            se.append(eo + ep)
            de.append(row.choice_defect + best_error + selected_error)
        optimal[t], policy[t] = tuple(oe), tuple(pe)
        symmetric[t], direct[t] = tuple(se), tuple(de)
    return {"schema": "ndu.positive-kernel.finite-bound.source-only.v1",
            "horizon": horizon, "optimal_value_error": tuple(optimal),
            "policy_value_error": tuple(policy),
            "policy_regret_symmetric": tuple(symmetric),
            "policy_regret_direct": tuple(direct),
            "complete_state_coverage_authenticated": False,
            "true_error_certificates_authenticated": False,
            "model_integral_root_target_execution_performed": False}


def same_table_defects(value, action_values, chosen):
    """Exact row arithmetic only; not a coverage or target-access certificate."""
    _fraction(value, "critic value", nonnegative=False)
    if type(action_values) is not tuple or not action_values:
        raise TypeError("Complete finite action value tuple")
    for q in action_values:
        _fraction(q, "action value", nonnegative=False)
    if type(chosen) is not int or not 0 <= chosen < len(action_values):
        raise ValueError("Chosen index belongs to the same table")
    top = max(action_values)
    return {"residual": abs(value - top),
            "choice_defect": top - action_values[chosen],
            "finite_row_only": True}


def uniform_bounds(residuals, choice_defects, operator_errors,
                   sensitivities, terminal_error):
    """Both the general symmetric bound and the initial-r0-free bound."""
    sequences = (residuals, choice_defects, operator_errors, sensitivities)
    if any(type(values) is not tuple for values in sequences):
        raise TypeError("Finite exact tuple per time layer")
    horizon = len(residuals)
    if any(len(values) != horizon for values in sequences):
        raise ValueError("One bound for every time layer")
    _fraction(terminal_error, "terminal uniform error")
    for values in sequences:
        for value in values:
            _fraction(value, "uniform operand")
    if any(value > 1 for value in sensitivities):
        raise ValueError("Contractive or nonexpansive layer sensitivity")
    prefix, total = F(1), F()
    for r, gap, error, lip in zip(*sequences):
        total += prefix * (2 * r + gap + 2 * error)
        prefix *= lip
    total += 2 * prefix * terminal_error
    direct = total - 2 * residuals[0] if horizon else F()
    return {"horizon": horizon, "terminal_sensitivity_product": prefix,
            "symmetric_policy_loss_bound": total,
            "direct_action_table_loss_bound": direct,
            "initial_residual_removed": 2 * residuals[0] if horizon else F(),
            "premises_authenticated_here": False}


def project_exact(value):
    """Explicit JSON projection; Fractions are rational string pairs.

    Tuples/lists project to JSON lists. This is a projection contract, not
    an assertion that the original Python graph had list rather than tuple.
    """
    if type(value) is F:
        return {"numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) in (tuple, list):
        return [project_exact(item) for item in value]
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: project_exact(item) for key, item in value.items()}
    raise TypeError("Unsupported exact certificate projection type")


