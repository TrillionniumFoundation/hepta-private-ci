"""SOURCE-ONLY arithmetic interface for conditional B2 action-CE bounds.

No policy inference, exponential/logarithm, model, target, native, or producer
imports. Type/shape checks cannot establish analytical/statistical premises.
THEORY_ZH.md fixes the normalized reference semantics. No qualification run.
"""
from fractions import Fraction as F


def _nonnegative(value, name):
    if type(value) is not F or value < 0:
        raise ValueError(name + " must be a nonnegative exact Fraction")
    return value


def _five(values, name):
    if type(values) is not tuple or len(values) != 5:
        raise ValueError(name + " must contain five exact entries")
    for value in values:
        _nonnegative(value, name)
    return values


def _support(allowed, support):
    if (type(allowed) is not tuple or type(support) is not tuple
            or len(allowed) != 5 or len(support) != 5
            or any(type(x) is not bool for x in allowed + support)
            or not allowed[0] or not any(support)
            or any(s and not a for a, s in zip(allowed, support))):
        raise ValueError("Fixed feasible actions and nonempty policy support")


def action_errors(local_errors, lipschitz, child_errors, *, allowed):
    """e_a=local_a+L_a max child error. Stop has no successor.

    Inside-C0 errors ALREADY include their sensitivity; costs outside the
    inverse ALREADY have coefficient one. Never apply those factors twice.
    """
    _five(local_errors, "local errors")
    _five(lipschitz, "Lipschitz constants")
    if (type(allowed) is not tuple or len(allowed) != 5
            or any(type(x) is not bool for x in allowed) or not allowed[0]
            or any(x > 1 for x in lipschitz)
            or type(child_errors) is not tuple or len(child_errors) != 5):
        raise ValueError("Five finite nonexpansive action descriptions")
    if lipschitz[0] != 0 or child_errors[0] != ():
        raise ValueError("Stop has exactly zero continuation sensitivity")
    result = []
    for a, children in enumerate(child_errors):
        if type(children) is not tuple:
            raise TypeError("Explicit finite successor errors")
        for error in children:
            _nonnegative(error, "child error")
        if a and allowed[a] and not children:
            raise ValueError("An allowed continuation needs successor bounds")
        if not allowed[a]:
            result.append(F())
        else:
            result.append(local_errors[a] + lipschitz[a] * max(children, default=F()))
    return tuple(result)


def node_envelope(*, critic_residual, policy_gap_upper,
                  action_error_star, action_error_policy,
                  allowed, support, common_fee_error=F()):
    """Conservative bounds for a fixed normalized policy.

    policy_gap_upper bounds max_allowed(Qhat)-CE_fixed_pi(Qhat), externally.
    The true common fee is IDENTICAL in both reference values: its current
    approximation cancels only in direct_regret_upper. This does not cancel
    a raw-log offset appearing only in the implemented policy value.
    """
    r = _nonnegative(critic_residual, "scalar residual")
    gamma = _nonnegative(policy_gap_upper, "policy gap upper")
    zeta = _nonnegative(common_fee_error, "common post-fee error")
    es = _five(action_error_star, "optimal action errors")
    ep = _five(action_error_policy, "policy action errors")
    _support(allowed, support)
    optimal_error = max(es[a] for a in range(5) if allowed[a])
    policy_error = max(ep[a] for a in range(5) if support[a])
    only_stop_menu = allowed == (True, False, False, False, False)
    if only_stop_menu and gamma != 0:
        raise ValueError("The exact normalized singleton-Stop gap is zero")
    star = r + optimal_error + zeta
    policy = r + gamma + policy_error + zeta
    direct = gamma + optimal_error + policy_error
    if only_stop_menu:
        direct = F()  # Both reference problems execute the same true Stop.
    return {
        "optimal_value_error": star,
        "frozen_policy_value_error": policy,
        "symmetric_regret_upper": star + policy,
        "direct_regret_upper": direct,
        "optimal_action_error": optimal_error,
        "policy_action_error": policy_error,
        "only_stop_policy": support == (True, False, False, False, False),
        "same_true_common_fee_cancels_in_direct_bound": True,
        "current_scalar_residual_used_in_direct_bound": False,
        "reference": "normalized fixed action CE; theoretical full-simplex comparator",
        "analytical_premises_verified_here": False,
        "raw_log_mass_or_IEEE_error_verified_here": False,
    }


def uniform_envelope(*, residuals, policy_gap_uppers, local_errors,
                     common_fee_errors, lipschitz, terminal_error):
    """Finite backward arithmetic, not a new experiment or policy.

    The direct bound eliminates CURRENT residual and CURRENT common-fee
    approximation. Future residuals/fees remain in the child envelopes.
    """
    rows = (residuals, policy_gap_uppers, local_errors, common_fee_errors, lipschitz)
    if any(type(row) is not tuple for row in rows):
        raise TypeError("Finite tuple sequence for every envelope")
    n = len(residuals)
    if any(len(row) != n for row in rows):
        raise ValueError("One consistent finite horizon")
    for row in rows:
        for value in row:
            _nonnegative(value, "uniform operand")
    if any(value > 1 for value in lipschitz):
        raise ValueError("Nonexpansive continuation constants only")
    terminal = _nonnegative(terminal_error, "shared terminal error")
    star = [F()] * (n + 1)
    policy = [F()] * (n + 1)
    star[n] = terminal
    policy[n] = terminal
    for t in range(n - 1, -1, -1):
        delta = local_errors[t] + common_fee_errors[t]
        star[t] = residuals[t] + delta + lipschitz[t] * star[t + 1]
        policy[t] = (residuals[t] + policy_gap_uppers[t] + delta
                     + lipschitz[t] * policy[t + 1])
    if n == 0:
        conservative = direct = F()
    else:
        descendants = lipschitz[0] * (star[1] + policy[1])
        direct = policy_gap_uppers[0] + 2 * local_errors[0] + descendants
        conservative = direct + 2 * common_fee_errors[0]
    return {
        "optimal_value_errors": tuple(star),
        "frozen_policy_value_errors": tuple(policy),
        "direct_regret_upper": direct,
        "direct_with_unneeded_current_fee_allowance": conservative,
        "symmetric_regret_upper": star[0] + policy[0],
        "zero_horizon_true_regret_zero": n == 0,
        "analytical_premises_verified_here": False,
        "new_policy_or_scientific_execution": False,
    }
