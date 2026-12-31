"""Conditional arithmetic proposal, SOURCE_ONLY.

No MIB1 loading, label collection, calibration, consumer commit, or ordinary
action occurs here. Declared identity strings bind a future protocol only;
they do not authenticate the external assumptions stated in the proof.
"""

from fractions import Fraction

M = 1 << 30
_STATUS = "SOURCE_ONLY_CONDITIONAL_PROPOSAL"
_ID_NAMES = ("history_id", "state_snapshot_id", "calibration_id",
             "baseline_id", "epoch_contract_id")


def _integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(name + ": exact integer outside declared domain")
    return value


def _identity(value, name):
    if type(value) is not str or not 1 <= len(value) <= 160:
        raise ValueError(name + ": bounded identity string required")
    if any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise ValueError(name + ": printable ASCII without spaces required")
    return value


def _cost(value, name):
    if value is None:
        return None
    if type(value) is not tuple or len(value) != 2:
        raise ValueError(name + ": (numerator, denominator) tuple required")
    numerator, denominator = value
    if (type(numerator) is not int or type(denominator) is not int
            or numerator < 0 or denominator <= 0
            or numerator.bit_length() > 256
            or denominator.bit_length() > 256):
        raise ValueError(name + ": nonnegative bounded exact fraction required")
    return Fraction(numerator, denominator)


def _fraction_record(value):
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


def propose_override_source_only(
        *, lower_units, upper_units, baseline,
        screen_cost_upper=None, switch_cost_upper=None,
        history_id, state_snapshot_id, calibration_id, baseline_id,
        epoch_contract_id):
    """Compute conditional one-step bounds from declared Q30 endpoints.

    External proof obligations are not accepted as booleans and are not
    authenticated. In particular, same-information posterior containment,
    truthful independent calibration, full-box state provenance, and complete
    cost accounting remain outside this arithmetic interface.

    screen_cost_upper is charged on both override and keep branches. If either
    cost bound is missing, no cost-accounted proposal is returned.
    """
    lo = _integer(lower_units, 0, M, "lower_units")
    hi = _integer(upper_units, 0, M, "upper_units")
    if lo > hi:
        raise ValueError("ordered posterior interval required")
    b = _integer(baseline, 0, 1, "baseline")
    names = dict(zip(_ID_NAMES, (history_id, state_snapshot_id, calibration_id,
                                baseline_id, epoch_contract_id)))
    bindings = {name: _identity(value, name) for name, value in names.items()}
    screen = _cost(screen_cost_upper, "screen_cost_upper")
    switch = _cost(switch_cost_upper, "switch_cost_upper")

    opposite_gain = Fraction(2 * lo - M if b == 0 else M - 2 * hi, M)
    accuracy_override = opposite_gain > 0
    accuracy_gain = opposite_gain if accuracy_override else Fraction(0)
    accuracy = {
        "proposed_label": 1 - b if accuracy_override else b,
        "override": accuracy_override,
        "conditional_zero_one_gain_lower": _fraction_record(accuracy_gain),
        "tie_keeps_baseline": opposite_gain == 0,
        "net_benefit_claim": False,
    }

    cost_accounted = None
    if screen is not None and switch is not None:
        opposite_net = opposite_gain - screen - switch
        cost_override = opposite_gain > 0 and opposite_net > 0
        chosen_net = opposite_net if cost_override else -screen
        cost_accounted = {
            "proposed_label": 1 - b if cost_override else b,
            "override": cost_override,
            "screen_cost_upper": _fraction_record(screen),
            "switch_cost_upper": _fraction_record(switch),
            "conditional_chosen_net_gain_lower": _fraction_record(chosen_net),
            "conditional_chosen_net_lower_is_nonnegative": chosen_net >= 0,
            "screen_cost_kept_on_fallback": True,
            "actual_costs_authenticated": False,
        }

    return {
        "schema": "a053.conditional-baseline-guard.source-only.v1",
        "status": _STATUS,
        "declared_bindings": bindings,
        "posterior_denominator": str(M),
        "lower_units": str(lo),
        "upper_units": str(hi),
        "baseline": b,
        "opposite_zero_one_gain_lower": _fraction_record(opposite_gain),
        "accuracy_only": accuracy,
        "cost_accounted": cost_accounted,
        "external_premises_authenticated": False,
        "parameter_coverage_authenticated": False,
        "full_box_state_provenance_authenticated": False,
        "same_information_set_authenticated": False,
        "ordinary_action_executed": False,
        "MIB1_or_rebind_calls": 0,
        "new_label_count": 0,
        "model_calls": 0,
    }
