"""SOURCE_ONLY: signed conditional NDU transport with event-dependent fees.

The caller must establish the common full payoff/root domains, actual law,
local advantage provenance, information and physical budget feasibility.
This module checks local arithmetic conditions; it never establishes them
from labels and never executes H, a model, a provider, or a budget mutation.
"""
from dataclasses import dataclass
from fractions import Fraction

from variance_history_types import (
    Arithmetic, Band, INPUT_BITS, ONE, WORK_BITS, ZERO, band, exact,
    extremum, ident, product, require, wire,
)

MAX_EVENTS = 4


@dataclass(frozen=True)
class FeeEvent:
    label: str
    probability: Band
    discount: Band
    child_gain: Band
    extra_fee: Band


@dataclass(frozen=True)
class Transport:
    beta: Fraction
    payoff: Band
    lower_slope: Fraction
    upper_slope: Fraction
    local_advantage: Band
    events: tuple


def _working_band(value, label):
    require(type(value) is Band, label + ": Band required")
    exact(value.lo, label + ".lo", WORK_BITS)
    exact(value.hi, label + ".hi", WORK_BITS)
    require(value.lo <= value.hi, label + ": reversed band")


def _start(journal, mode):
    require(type(journal) is dict and not journal, "fresh caller-owned journal required")
    journal.update(
        schema="hepta.signed-recursive-fee-transport.v1", status="STARTED",
        mode=mode, calls_entered=1, calls_returned=0, first_error=None,
        inputs=None, events=[], weights=[], increments=[], lp=[], roots=[],
        checked_operations=0, maximum_integer_bits=0,
        isqrt_started=0, isqrt_returned=0, result=None,
        h_calls=0, model_calls=0, provider_calls=0, budget_mutations=0,
        full_domain_or_law_admission_established_here=False,
        actual_physical_fee_calibration_established_here=False,
        global_optimum_claimed=False)
    return Arithmetic(journal)


def _failure(journal, error):
    try:
        journal.update(status="FAILED", first_error=dict(
            type=type(error).__name__, message=str(error)))
    except BaseException as retention_error:
        try:
            error.add_note("signed fee prefix also failed: " + type(retention_error).__name__)
        except BaseException:
            pass


def _validate(transport, arithmetic, journal):
    require(type(transport) is Transport, "Transport required")
    exact(transport.beta, "beta", INPUT_BITS)
    require(transport.beta >= ZERO, "nonnegative beta required")
    band(transport.payoff, "common payoff")
    exact(transport.lower_slope, "lower slope", INPUT_BITS)
    exact(transport.upper_slope, "upper slope", INPUT_BITS)
    require(ZERO < transport.lower_slope <= transport.upper_slope,
            "positive ordered inverse slopes required")
    _working_band(transport.local_advantage, "local advantage")
    require(type(transport.events) is tuple and 1 <= len(transport.events) <= MAX_EVENTS,
            "one to four explicit fee events required")
    span = arithmetic.sub(transport.payoff.hi, transport.payoff.lo)
    density_radius = arithmetic.mul(transport.beta, span)
    require(density_radius <= ONE, "common payoff monotonicity bound exceeded")
    labels = set()
    probabilities = []
    for event in transport.events:
        require(type(event) is FeeEvent, "FeeEvent required")
        ident(event.label, "fee event label")
        require(event.label not in labels, "duplicate fee event label")
        labels.add(event.label)
        band(event.probability, "probability")
        require(ZERO <= event.probability.lo <= event.probability.hi <= ONE,
                "probability outside unit interval")
        band(event.discount, "discount")
        require(event.discount.lo >= ZERO, "negative discount unsupported")
        _working_band(event.child_gain, "child gain")
        band(event.extra_fee, "extra fee")
        require(event.extra_fee.lo >= ZERO, "negative extra fee unsupported")
        probabilities.append(event.probability)
        journal["events"].append(dict(
            label=event.label, probability=wire(event.probability),
            discount=wire(event.discount), child_gain=wire(event.child_gain),
            extra_fee=wire(event.extra_fee)))
    require(arithmetic.total(p.lo for p in probabilities) <= ONE <=
            arithmetic.total(p.hi for p in probabilities),
            "probability box has no unit mass")
    journal["inputs"] = dict(
        beta=wire(transport.beta), payoff=wire(transport.payoff),
        slopes=wire((transport.lower_slope, transport.upper_slope)),
        local_advantage=wire(transport.local_advantage))
    journal["density_radius"] = wire(density_radius)
    return density_radius


def transport_gain(transport, journal):
    """Enclose local advantage plus signed continuation and declared fee effect."""
    arithmetic = _start(journal, "CONTINUE")
    try:
        radius = _validate(transport, arithmetic, journal)
        density_low = arithmetic.sub(ONE, radius)
        density_high = arithmetic.add(ONE, radius)
        weights, increments = [], []
        for event in transport.events:
            discounted = product(event.discount, event.child_gain, arithmetic)
            difference = Band(
                arithmetic.sub(discounted.lo, event.extra_fee.hi),
                arithmetic.sub(discounted.hi, event.extra_fee.lo))
            weight = Band(
                arithmetic.mul(density_low, event.probability.lo),
                min(ONE, arithmetic.mul(density_high, event.probability.hi)))
            increments.append(difference)
            weights.append(weight)
            journal["increments"].append(dict(
                label=event.label, discounted_child_gain=wire(discounted),
                difference=wire(difference)))
            journal["weights"].append(dict(label=event.label, interval=wire(weight)))
        lower_f = extremum(weights, [d.lo for d in increments], False,
                           arithmetic, journal["lp"], "signed-F-difference-lower")
        upper_f = extremum(weights, [d.hi for d in increments], True,
                           arithmetic, journal["lp"], "signed-F-difference-upper")
        require(lower_f <= upper_f, "reversed F difference enclosure")
        lower_denominator = (transport.upper_slope if lower_f >= ZERO
                             else transport.lower_slope)
        upper_denominator = (transport.lower_slope if upper_f >= ZERO
                             else transport.upper_slope)
        inverse_difference = Band(arithmetic.div(lower_f, lower_denominator),
                                  arithmetic.div(upper_f, upper_denominator))
        result = Band(
            arithmetic.add(transport.local_advantage.lo, inverse_difference.lo),
            arithmetic.add(transport.local_advantage.hi, inverse_difference.hi))
        require(result.lo <= result.hi, "reversed total gain enclosure")
        journal.update(
            F_difference=wire(Band(lower_f, upper_f)),
            inverse_denominators=wire((lower_denominator, upper_denominator)),
            inverse_difference=wire(inverse_difference), result=wire(result),
            conditional_positive=result.lo > ZERO,
            conditional_negative=result.hi < ZERO,
            status="COMPLETE", calls_returned=1)
        return result
    except BaseException as error:
        _failure(journal, error)
        raise


def direct_stop_gain(local_advantage, extra_fee, journal):
    """Same direct STOP payoff units; no extra H/time step is inserted."""
    arithmetic = _start(journal, "DIRECT_STOP")
    try:
        _working_band(local_advantage, "local advantage")
        band(extra_fee, "STOP extra fee")
        require(extra_fee.lo >= ZERO, "negative STOP extra fee unsupported")
        journal["inputs"] = dict(local_advantage=wire(local_advantage),
                                 extra_fee=wire(extra_fee))
        result = Band(arithmetic.sub(local_advantage.lo, extra_fee.hi),
                      arithmetic.sub(local_advantage.hi, extra_fee.lo))
        journal.update(result=wire(result), conditional_positive=result.lo > ZERO,
                       conditional_negative=result.hi < ZERO,
                       status="COMPLETE", calls_returned=1)
        return result
    except BaseException as error:
        _failure(journal, error)
        raise
