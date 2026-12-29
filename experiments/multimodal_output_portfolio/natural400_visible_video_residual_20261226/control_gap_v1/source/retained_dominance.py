"""Finite exact-law comparison helpers; no scoring, exp/log, model or target I/O.

These return conditional mathematical bounds, not claims about an unadmitted
IEEE path law or a different recursive C0 evaluator.
"""
from fractions import Fraction

MAX_CONTEXTS = 16
MAX_PATHS = 21
MAX_BITS = 4096


def _fraction(x, name):
    if (type(x) is not Fraction or x.denominator <= 0
            or max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS):
        raise ValueError(name + " requires a bounded exact Fraction")
    return x


def pointwise_ce_gap(static_net, terminal_net, conditional_mass, context_mass):
    """Bounds for CE(static)-CE(strategy), for every common eta>0.

    Each conditional path law must already be exactly normalized. Fixed common
    context masses may sum to any positive finite number: the common offset
    cancels in the comparison. Zero-mass contexts/paths impose no condition.
    Fees must already be included once in each supplied net value.
    """
    if (type(static_net) is not tuple or not 1 <= len(static_net) <= MAX_CONTEXTS
            or any(type(x) is not tuple or len(x) != len(static_net)
                   for x in (terminal_net, conditional_mass, context_mass))):
        raise ValueError("Matching finite context tuples")
    positive = []
    row_bounds = []
    for i, (s, values, masses, prior) in enumerate(zip(
            static_net, terminal_net, conditional_mass, context_mass)):
        _fraction(s, "Static net"); _fraction(prior, "Context mass")
        if prior < 0:
            raise ValueError("Nonnegative common context masses")
        if (type(values) is not tuple or not 1 <= len(values) <= MAX_PATHS
                or type(masses) is not tuple or len(masses) != len(values)):
            raise ValueError("Complete matching terminal/payoff law tuples")
        for x in values: _fraction(x, "Terminal net")
        for p in masses:
            _fraction(p, "Conditional path mass")
            if p < 0: raise ValueError("Nonnegative conditional path mass")
        if sum(masses, Fraction(0)) != 1:
            raise ValueError("No silent normalization of an IEEE or log-word law")
        gaps = tuple(s - x for x, p in zip(values, masses) if p > 0)
        for gap in gaps: _fraction(gap, "Returned exact gap")
        row_bounds.append({"context": i, "min_static_minus_terminal": min(gaps),
                           "max_static_minus_terminal": max(gaps), "positive_prior": prior > 0})
        if prior > 0: positive.extend(gaps)
    if not positive:
        raise ValueError("The common context measure must have positive total mass")
    low, high = min(positive), max(positive)
    return {"rows": tuple(row_bounds), "CE_static_minus_strategy_lower": low,
            "CE_static_minus_strategy_upper": high, "exact_constant_shift": low == high,
            "eta_scope": "every_common_positive_eta", "new_exp_log_calls": 0,
            "recursive_NDU_claimed": False, "unadmitted_payoffs_verified": False}


def conditional_repair_comparison(moment_stop, moment_repair, repair_fee, eta):
    """Exact inputs for exp(eta*c)*M_repair < M_stop; no transcendental solve.

    Moments must come from a previously fixed conditional model trained only
    on the authorized training split, or an explicitly declared toy law.
    This helper neither estimates them nor sees a hidden online outcome.
    """
    for x, name in ((moment_stop, "Stop moment"), (moment_repair, "Repair moment"),
                    (repair_fee, "Incremental fee"), (eta, "Risk coefficient")):
        _fraction(x, name)
    if min(moment_stop, moment_repair, eta) <= 0 or repair_fee < 0:
        raise ValueError("Positive moments/eta and nonnegative incremental fee")
    exponent = _fraction(eta * repair_fee, "Returned exponent")
    return {"inequality": "exp(exponent)*moment_repair < moment_stop",
            "exponent": exponent, "moment_repair": moment_repair,
            "moment_stop": moment_stop, "ties": "stop",
            "common_sunk_controller_fee_excluded_only_from_local_action_comparison": True,
            "free_static_bypass_still_requires_all_controller_cost": True,
            "decision_computed": False}
