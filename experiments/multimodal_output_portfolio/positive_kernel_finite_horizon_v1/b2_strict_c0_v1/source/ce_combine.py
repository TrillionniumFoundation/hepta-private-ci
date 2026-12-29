"""Pure interval composition of the unchanged strict logsumexp API.

No exp/log implementation and no claim about an absent machine context word.
All values are rational closed intervals. Fees are subtracted after aggregation.
"""
from fractions import Fraction as F


def pair(value):
    if (type(value) is not tuple or len(value) != 2
            or any(type(x) is not F for x in value) or value[0] > value[1]):
        raise ValueError("ordered rational endpoint tuple required")
    return value


def from_actions(actions, logs, mass, *, critic_fee, lse, label):
    if (type(actions) is not tuple or len(actions) != 5 or type(logs) is not tuple
            or len(logs) != 5 or any(type(x) is not F for x in logs)
            or type(critic_fee) is not F or critic_fee < 0):
        raise ValueError("fixed five-action reference with exact post-CE fee")
    bounds = tuple(pair(x) for x in actions)
    lower_terms = tuple(logs[a] - 4 * bounds[a][0] for a in range(5))
    upper_terms = tuple(logs[a] - 4 * bounds[a][1] for a in range(5))
    low = lse(label + ".lower_actions", lower_terms)
    high = lse(label + ".upper_actions", upper_terms)
    m = mass["result"]
    raw = (-low["result"].hi / 4 - critic_fee, -high["result"].lo / 4 - critic_fee)
    normalized = ((m.lo - low["result"].hi) / 4 - critic_fee,
                  (m.hi - high["result"].lo) / 4 - critic_fee)
    return {"action_intervals_precritic": actions, "raw_log_words_as_reals": logs,
            "log_mass_interval": (m.lo, m.hi), "signed_b_interval": (m.lo / 4, m.hi / 4),
            "lower_action_CE_call": label + ".lower_actions", "upper_action_CE_call": label + ".upper_actions",
            "critic_fee_after_CE": critic_fee, "raw_row_interval": pair(raw),
            "normalized_row_interval": pair(normalized), "both_are_real_reference_values": True}


def equal_context(rows, log_two, *, lse, label):
    if type(rows) is not tuple or len(rows) != 2:
        raise ValueError("two contexts with exact equal probability 1/2")
    intervals = tuple(pair(x) for x in rows)
    low = lse(label + ".lower_rows", tuple(-4 * x[0] for x in intervals))
    high = lse(label + ".upper_rows", tuple(-4 * x[1] for x in intervals))
    mass = log_two["result"]
    bound = ((mass.lo - low["result"].hi) / 4, (mass.hi - high["result"].lo) / 4)
    return {"rows": rows, "context_probabilities": (F(1, 2), F(1, 2)),
            "uniform_normalized_context_interval": pair(bound),
            "lower_row_CE_call": label + ".lower_rows", "upper_row_CE_call": label + ".upper_rows",
            "actual_context_log_word": None, "actual_context_log_mass_interval": None,
            "comparison_to_saved_machine_root_includes_unknown_context_mass_shift": True,
            "saved_machine_root_gap_is_not_a_pure_IEEE_error": True}


def point_gap(point, interval):
    if type(point) is not F:
        raise TypeError("exact reencoded historical F64 point required")
    lo, hi = pair(interval)
    difference = (point - hi, point - lo)
    return {"historical_point_minus_reference_interval": difference,
            "absolute_gap_upper": max(abs(difference[0]), abs(difference[1])),
            "pointwise_only_not_a_uniform_operator_error": True}
