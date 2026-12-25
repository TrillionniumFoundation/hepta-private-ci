"""Exact batch aggregation; no differentiation of an argmax is used."""
from dataclasses import dataclass
from fractions import Fraction as F
import step_math as sm


@dataclass(frozen=True)
class ExactInterval:
    lo: F
    hi: F

    def __post_init__(self):
        sm.require(type(self.lo) is F and type(self.hi) is F and self.lo <= self.hi,
                   "exact_ordered_interval")

    def lower(self):
        return self.lo

    def upper(self):
        return self.hi


def weighted_interval(contexts, values):
    sm.require(len(contexts) == len(values), "all_inputs_in_weighted_interval")
    return ExactInterval(
        sum((c.weight * v.lower() for c, v in zip(contexts, values)), F(0)),
        sum((c.weight * v.upper() for c, v in zip(contexts, values)), F(0)))


def aggregate_before(contexts, records):
    sm.require(len(contexts) == len(records) > 0, "complete_fixed_batch")
    sm.require(all(c.name == r["input_id"] for c, r in zip(contexts, records)),
               "same_input_order")
    sm.require(sum((c.weight for c in contexts), F(0)) == 1, "fixed_mean_weights")
    g = tuple(sum((c.weight * r["pullback"]["gradient"][i]
                   for c, r in zip(contexts, records)), F(0)) for i in range(7))
    eps = tuple(sum((c.weight * r["pullback"]["epsilon"][i]
                     for c, r in zip(contexts, records)), F(0)) for i in range(7))
    curvature = sum((c.weight * r["pullback"]["curvature"]
                     for c, r in zip(contexts, records)), F(0))
    delta_rows = tuple(max(F(0), r["optimal"].upper() - r["fixed"].lower())
                       for r in records)
    delta0 = sum((c.weight * d for c, d in zip(contexts, delta_rows)), F(0))
    return dict(gradient=g, epsilon=eps, curvature=curvature, delta0=delta0,
                per_input_delta0=delta_rows,
                fixed=weighted_interval(contexts, [r["fixed"] for r in records]),
                optimal=weighted_interval(contexts, [r["optimal"] for r in records]))


def aggregate_transfer(contexts, old, new, aggregate, proposal):
    sm.require(len(contexts) == len(old) == len(new), "all_inputs_before_transfer")
    for c, before, after in zip(contexts, old, new):
        sm.require(c.name == before["input_id"] == after["input_id"], "input_transfer_binding")
        sm.require(before["fixed"].lower() <= before["optimal"].upper(),
                   "old_feasible_policy_envelope")
        sm.require(after["fixed"].lower() <= after["optimal"].upper() and
                   after["selected"].lower() <= after["optimal"].upper(),
                   "new_feasible_policy_envelopes")
    delta_rows = tuple(max(F(0), r["optimal"].upper() - r["selected"].lower()) for r in new)
    delta1 = sum((c.weight * d for c, d in zip(contexts, delta_rows)), F(0))
    delta0, lower = aggregate["delta0"], proposal["LB"]
    fixed_new = weighted_interval(contexts, [r["fixed"] for r in new])
    selected_new = weighted_interval(contexts, [r["selected"] for r in new])
    optimal_new = weighted_interval(contexts, [r["optimal"] for r in new])
    fixed_gain = sm.difference(fixed_new, aggregate["fixed"])
    selected_gain = sm.difference(selected_new, aggregate["optimal"])
    optimal_gain = sm.difference(optimal_new, aggregate["optimal"])
    selected_vs_pi0 = sm.difference(selected_new, aggregate["fixed"])
    sm.require(lower <= fixed_gain[1], "contradiction_batch_fixed_lower")
    sm.require(lower - delta0 <= optimal_gain[1], "contradiction_batch_optimal_lower")
    sm.require(lower - delta0 - delta1 <= selected_gain[1], "contradiction_batch_actual_lower")
    sm.require(lower - delta1 <= selected_vs_pi0[1], "contradiction_batch_pi0_lower")
    margin = lower - delta0 - delta1
    return dict(delta0=delta0, delta1=delta1, per_input_delta0=aggregate["per_input_delta0"],
                per_input_delta1=delta_rows, LB_minus_delta0=lower-delta0,
                primary_margin=margin, LB_minus_delta1_relative_this_step_pi0=lower-delta1,
                fixed_policy_gain=fixed_gain, new_actual_minus_old_optimal=selected_gain,
                new_optimal_minus_old_optimal=optimal_gain,
                new_actual_minus_this_step_pi0=selected_vs_pi0,
                accepted=bool(proposal["actual_coordinates_changed"] and margin > 0),
                independent_selected_lower_positive=bool(selected_gain[0] > 0))


def aggregate_record(value):
    result = dict(value)
    for key in ("fixed", "optimal"):
        result[key] = sm.interval_record(value[key])
    return result
