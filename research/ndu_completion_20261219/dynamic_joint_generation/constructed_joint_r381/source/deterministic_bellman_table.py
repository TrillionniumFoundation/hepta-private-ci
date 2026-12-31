"""SOURCE_ONLY: complete finite-state Bellman tables; no model or Torch import.

The float route is a numerical estimate. The interval route is conditional on
an externally reviewed outward H-inverse callback. This file supplies no H
solver and never upgrades a residual diagnostic into a certified interval.
"""
from fractions import Fraction
import math

ROOT = (0, 0, 2, 2)
MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))
TICK = Fraction(-1, 64)


def valid_state(state):
    if (type(state) is not tuple or len(state) != 4
            or any(type(v) is not int or not 0 <= v <= 2 for v in state)):
        return False
    i, j, budget, ticks = state
    return i + j + budget == 2 and max(i, j) <= 2 - ticks


def all_states():
    states = []
    for i in range(3):
        for j in range(3):
            for ticks in range(3):
                state = (i, j, 2 - i - j, ticks)
                if valid_state(state):
                    states.append(state)
    return tuple(sorted(states, key=lambda s: (s[3], s[0], s[1], s[2])))


def action_children(state):
    if not valid_state(state):
        raise ValueError("exact finite composite state")
    i, j, budget, ticks = state
    if budget == 0 or ticks == 0:
        return ()
    result = []
    for mask in MASKS:
        if sum(mask) <= budget and i + mask[0] <= 2 and j + mask[1] <= 2:
            child = (i + mask[0], j + mask[1], budget - sum(mask), ticks - 1)
            if not valid_state(child):
                raise AssertionError("finite transition escaped the declared domain")
            result.append((mask, child))
    return tuple(result)


def _fresh(journal, mode):
    if type(journal) is not dict or journal:
        raise ValueError("caller-owned fresh journal")
    journal.update(
        status="STARTED", mode=mode, state_rows=[], callback_attempts=0,
        callback_returns=0, decisions_completed=0, states_completed=0,
        first_error=None, model_calls=0, stochastic_gate_calls=0,
        STOP_is_direct_terminal=True, mask_00_is_continue=True,
    )


def _float(value):
    if type(value) is not float or not math.isfinite(value):
        raise TypeError("finite explicit Python float; no implicit conversion")
    return value


def _interval(value):
    if (type(value) is not tuple or len(value) != 2
            or any(type(x) is not Fraction for x in value)
            or value[0] > value[1]):
        raise TypeError("closed exact Fraction interval")
    return value


def _keys(terminal, fees):
    states = all_states()
    if (len(states) != 11 or sum(len(action_children(s)) for s in states) != 14
            or type(terminal) is not dict or set(terminal) != set(states)
            or type(fees) is not dict or set(fees) != set(MASKS)):
        raise ValueError("all 11 terminal states and all four same-event fees")
    return states


def solve_float_table(terminal, fees, one_atom_backup, journal):
    """All 14 continue edges and all 11 STOP alternatives.

    callback(payoff, rate, retained_attempt) returns the original scalar kernel
    estimate. It must not sample, change parameters, or invoke a model. No setup
    node is hidden here; the caller applies its explicit common invoice once.
    Tie order STOP,00,10,01,11 uses exact float comparisons with no tolerance.
    The selected policy is numerical, not certified exact argmax.
    """
    _fresh(journal, "BINARY64_NUMERICAL_ESTIMATE_NOT_UPPER_CERTIFICATE")
    try:
        states = _keys(terminal, fees)
        if not callable(one_atom_backup):
            raise TypeError("explicit one-atom scalar callback")
        if any(not -4.0 <= _float(x) <= 0.0 for x in terminal.values()):
            raise ValueError("all terminal values in original [-4,0] profile")
        if any(_float(x) < 0 for x in fees.values()):
            raise ValueError("nonnegative deterministic mask fees")
        values, policy = {}, {}
        for state in states:
            best, choice = terminal[state], "STOP"
            row = dict(state=state, status="STARTED", stop_value=best,
                       stop_value_hex=best.hex(), continue_rows=[])
            journal["state_rows"].append(row)
            for mask, child in action_children(state):
                payoff = values[child] - fees[mask]
                attempt = dict(mask=mask, child=child, status="STARTED",
                               child_value=values[child], child_value_hex=values[child].hex(),
                               fee=fees[mask], fee_hex=fees[mask].hex(),
                               payoff=payoff, payoff_hex=payoff.hex(),
                               tick_rate=float(TICK))
                row["continue_rows"].append(attempt)
                if not -4.0 <= payoff <= 0.0:
                    raise ValueError("continue payoff outside original common box")
                journal["callback_attempts"] += 1
                result = one_atom_backup(payoff, float(TICK), attempt)
                journal["callback_returns"] += 1
                attempt["status"] = "CALL_RETURNED"
                result = _float(result)
                if not -4.0 <= result <= 0.0:
                    raise ValueError("kernel value outside original invariant bracket")
                attempt.update(status="COMPLETE", value=result, value_hex=result.hex())
                journal["decisions_completed"] += 1
                if result > best:
                    best, choice = result, mask
            values[state], policy[state] = best, choice
            row.update(status="COMPLETE", value=best, value_hex=best.hex(), choice=choice)
            journal["states_completed"] += 1
        journal.update(status="COMPLETE", strict_upper_certificate=False,
                       exact_argmax_certificate=False, oracle_uses_empirical_targets=True)
        return values, policy
    except BaseException as error:
        journal.update(status="FAILED",
                       first_error=dict(type=type(error).__name__, message=str(error)))
        raise


def solve_interval_table(terminal, fees, inverse_h_enclosure,
                         enclosure_contract_id, journal):
    """Conditional exact propagation, with no transcendental routine here.

    callback((payoff_lower,payoff_upper), Fraction(-1,64), retained_attempt)
    must enclose every H^-1(payoff+rate) for the unchanged profile. A contract id
    is provenance, not proof. Without independent callback validation this is
    CONDITIONAL, never a self-certified numerical upper bound. No default
    callback is supplied. Setup is a separate explicitly charged node.
    """
    _fresh(journal, "CONDITIONAL_ON_EXTERNAL_OUTWARD_H_CONTRACT")
    try:
        states = _keys(terminal, fees)
        if not callable(inverse_h_enclosure) or type(enclosure_contract_id) is not str or not enclosure_contract_id:
            raise ValueError("independently reviewed H-enclosure contract required")
        if any(not Fraction(-4) <= _interval(x)[0] <= x[1] <= 0
               for x in terminal.values()):
            raise ValueError("terminal intervals inside original common box")
        if any(type(x) is not Fraction or x < 0 for x in fees.values()):
            raise ValueError("exact nonnegative deterministic mask fees")
        values, policy = {}, {}
        for state in states:
            candidates = [("STOP", terminal[state])]
            row = dict(state=state, status="STARTED", stop_interval=terminal[state],
                       continue_rows=[])
            journal["state_rows"].append(row)
            for mask, child in action_children(state):
                lower, upper = values[child]
                payoff = lower - fees[mask], upper - fees[mask]
                attempt = dict(mask=mask, child=child, payoff=payoff,
                               fee=fees[mask], rate=TICK, status="STARTED")
                row["continue_rows"].append(attempt)
                if not Fraction(-4) <= payoff[0] <= payoff[1] <= 0:
                    raise ValueError("whole continue interval outside common box")
                journal["callback_attempts"] += 1
                result = inverse_h_enclosure(payoff, TICK, attempt)
                journal["callback_returns"] += 1
                attempt["status"] = "CALL_RETURNED"
                result = _interval(result)
                if not Fraction(-4) <= result[0] <= result[1] <= 0:
                    raise ValueError("whole inverse interval outside invariant bracket")
                attempt.update(status="COMPLETE", value_interval=result)
                journal["decisions_completed"] += 1
                candidates.append((mask, result))
            best_index = max(range(len(candidates)), key=lambda i: candidates[i][1][0])
            choice, selected = candidates[best_index]
            bound = max(v[0] for _, v in candidates), max(v[1] for _, v in candidates)
            possible = tuple(a for a, v in candidates if v[1] >= bound[0])
            certified = all(i == best_index or selected[0] >= v[1]
                            for i, (_, v) in enumerate(candidates))
            values[state], policy[state] = bound, choice
            row.update(status="COMPLETE", value_interval=bound, choice=choice,
                       possible_greedy_actions=possible,
                       selected_action_proven_optimal_if_callback_valid=certified)
            journal["states_completed"] += 1
        journal.update(
            status="COMPLETE_CONDITIONAL", enclosure_contract_id=enclosure_contract_id,
            callback_validation_performed_here=False,
            selected_policy_regret_upper_if_callback_valid=values[ROOT][1]-values[ROOT][0],
            oracle_uses_empirical_targets=True,
        )
        return values, policy
    except BaseException as error:
        journal.update(status="FAILED",
                       first_error=dict(type=type(error).__name__, message=str(error)))
        raise
