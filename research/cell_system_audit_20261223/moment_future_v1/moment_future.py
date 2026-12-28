"""Exact conditional-moment planning for the declared finite passive kernel.

Seven unnormalized moments per hidden tag suffice only because the kernel does
not depend on ideal Memory and the loss is separable quadratic/validity loss.
This is a finite research reference; it neither reads traces nor commits MEM.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    Belief, BudgetExceeded, COST, HOLD, MAX_BITS, Memory, Model, RESET, WRITE,
    transition,
)


def _fraction(value):
    if type(value) is not F or max(
        value.numerator.bit_length(), value.denominator.bit_length()
    ) > MAX_BITS:
        raise ValueError("bounded exact Fraction required")


def _probability(value):
    _fraction(value)
    if not 0 <= value <= 1:
        raise ValueError("coefficient in [0,1]")


@dataclass(frozen=True)
class TagMoments:
    tag: int
    # w, first-valid, first-mean, first-second, latest-valid, mean, second.
    # Means/seconds contain zero invalid values and are not conditional means.
    values: tuple

    def __post_init__(self):
        if type(self.tag) is not int or not 0 <= self.tag < 8:
            raise ValueError("finite hidden tag")
        if type(self.values) is not tuple or len(self.values) != 7:
            raise ValueError("seven immutable moment scalars")
        for value in self.values:
            _fraction(value)


@dataclass(frozen=True)
class MomentBelief:
    payload_scale: int
    rows: tuple

    def __post_init__(self):
        scale = self.payload_scale
        if type(scale) is not int or not 1 <= scale <= 2048:
            raise ValueError("payload scale in 1..2048")
        if type(self.rows) is not tuple or not 1 <= len(self.rows) <= 8:
            raise ValueError("one to eight positive hidden-tag rows")
        previous = -1
        for row in self.rows:
            if not isinstance(row, TagMoments) or row.tag <= previous:
                raise ValueError("unique sorted tag rows")
            previous = row.tag
            w, vf, mf, sf, vl, ml, sl = row.values
            if not 0 < w <= 1 or vf != vl:
                raise ValueError("positive tag mass and paired validity")
            for v, mean, second in ((vf, mf, sf), (vl, ml, sl)):
                if not 0 <= v <= w:
                    raise ValueError("valid mass within tag mass")
                if not v:
                    if mean or second:
                        raise ValueError("zero moments for invalid memory")
                    continue
                if abs(mean) > scale * v:
                    raise ValueError("bounded conditional mean")
                # Exact convex hull for integer payloads, stronger than m^2<=vs.
                k = mean // v
                lower = (2 * k + 1) * mean - k * (k + 1) * v
                if not lower <= second <= scale * scale * v:
                    raise ValueError("integer payload moment hull")
        if sum((row.values[0] for row in self.rows), F(0)) != 1:
            raise ValueError("normalized tag masses")


def from_belief(belief, payload_scale):
    """Collapse a validated full finite posterior without retaining its atoms."""
    if not isinstance(belief, Belief):
        raise ValueError("full finite posterior required")
    if type(payload_scale) is not int or not 1 <= payload_scale <= 2048:
        raise ValueError("payload scale in 1..2048")
    rows = {}
    for hidden, probability in belief.mass:
        memory = hidden.ideal
        if max(abs(memory.first), abs(memory.latest)) > payload_scale:
            raise ValueError("ideal memory exceeds payload scale")
        old = rows.setdefault(hidden.tag, [F(0)] * 7)
        sample = (1, int(memory.valid), memory.first, memory.first ** 2,
                  int(memory.valid), memory.latest, memory.latest ** 2)
        for index, value in enumerate(sample):
            old[index] += probability * value
    return MomentBelief(payload_scale, tuple(
        TagMoments(tag, tuple(values)) for tag, values in sorted(rows.items())
    ))


def _event(values, event, payload):
    w, vf, mf, sf, vl, ml, sl = values
    if event == HOLD:
        return values
    if event == WRITE:
        return (w, w, mf + payload * (w - vf),
                sf + payload * payload * (w - vf),
                w, payload * w, payload * payload * w)
    if event == RESET:
        return (w, F(0), F(0), F(0), F(0), F(0), F(0))
    raise ValueError("declared ideal MEM event")


@dataclass(frozen=True)
class MomentPlan:
    action: int
    costs: tuple
    counters: tuple


def plan(model, belief, memory, payload, future_steps=0, discount=F(1),
         cost=COST, max_nodes=100000, max_work=1000000):
    """h-extra-stage exact plan for a kernel independent of ideal Memory.

    The model and belief must use the same integer payload scale. Budget
    failures reject without returning an action. Scalar checks are checkpoints;
    Fraction internals may create wider temporary integers before a check.
    """
    if not isinstance(model, Model) or not isinstance(belief, MomentBelief):
        raise ValueError("declared finite model and conditional moments")
    if not isinstance(memory, Memory) or belief.payload_scale != model.payload_scale:
        raise ValueError("known actual Memory and matching scale contract")
    if (type(future_steps) is not int or future_steps not in (0, 1, 2)
            or type(payload) is not int or abs(payload) > model.payload_scale
            or type(max_nodes) is not int or not 1 <= max_nodes <= 100000
            or type(max_work) is not int or not 1 <= max_work <= 1000000
            or max(abs(memory.first), abs(memory.latest)) > model.payload_scale):
        raise ValueError("bounded horizon, payload, actual Memory and budgets")
    _probability(discount)
    _probability(cost)
    by_tag = {}
    for edge in model.edges:
        by_tag.setdefault(edge.source, []).append(edge)
    if any(row.tag not in by_tag for row in belief.rows):
        raise ValueError("posterior tag absent from model")
    stats = dict(decision_nodes=0, latent_edge_visits=0, loss_tag_terms=0,
                 work_units=0, peak_tag_rows=len(belief.rows),
                 peak_visible_branches=0, peak_live_tag_rows=len(belief.rows),
                 peak_checked_scalar_bits=0)
    live = len(belief.rows)

    def charge(kind, count=1):
        stats[kind] += count
        stats["work_units"] += count
        if stats["decision_nodes"] > max_nodes or stats["work_units"] > max_work:
            raise BudgetExceeded("moment planning budget; no action committed")

    def checked(value):
        size = max(value.numerator.bit_length(), value.denominator.bit_length())
        stats["peak_checked_scalar_bits"] = max(stats["peak_checked_scalar_bits"], size)
        if size > MAX_BITS:
            raise BudgetExceeded("checked scalar bit budget; no approximation")
        return value

    for value in (discount, cost, *(edge.probability for edge in model.edges),
                  *(value for row in belief.rows for value in row.values)):
        checked(value)

    def predict(current):
        branches = {}
        for row in current.rows:
            for edge in by_tag[row.tag]:
                charge("latent_edge_visits")
                moved = _event(row.values, edge.event, edge.payload)
                tags = branches.setdefault((edge.observation, edge.payload), {})
                old = tags.get(edge.target, (F(0),) * 7)
                tags[edge.target] = tuple(
                    checked(left + edge.probability * right)
                    for left, right in zip(old, moved)
                )
        result = []
        for visible, tags in sorted(branches.items()):
            probability = checked(sum((values[0] for values in tags.values()), F(0)))
            posterior = MomentBelief(model.payload_scale, tuple(
                TagMoments(tag, tuple(checked(value / probability) for value in values))
                for tag, values in sorted(tags.items())
            ))
            stats["peak_tag_rows"] = max(stats["peak_tag_rows"], len(posterior.rows))
            result.append((visible, probability, posterior))
        stats["peak_visible_branches"] = max(stats["peak_visible_branches"], len(result))
        return result

    def immediate(current, after, calls):
        total = F(0)
        y = int(after.valid)
        scale_squared = model.payload_scale ** 2
        for row in current.rows:
            charge("loss_tag_terms")
            w, vf, mf, sf, vl, ml, sl = row.values
            for value, v, mean, second in (
                (after.first, vf, mf, sf), (after.latest, vl, ml, sl)
            ):
                # Invalid actual values are zero by the Memory constructor.
                numeric = (value * value * w - 2 * value * mean + second) / scale_squared
                validity = y * w + v - 2 * y * v
                total = checked(total + (numeric + validity) / 10)
        return checked(total + cost * calls / 5)

    def solve(current, actual, visible_payload, remaining):
        nonlocal live
        charge("decision_nodes")
        successors, costs = [], []
        for action in (HOLD, WRITE, RESET):
            after, calls = transition(actual, action, visible_payload)
            successors.append(after)
            costs.append(immediate(current, after, calls))
        if remaining and discount:
            branches = predict(current)
            added = sum(len(posterior.rows) for _, _, posterior in branches)
            live += added
            stats["peak_live_tag_rows"] = max(stats["peak_live_tag_rows"], live)
            for (_, next_payload), probability, posterior in branches:
                for action, after in enumerate(successors):
                    value = min(solve(posterior, after, next_payload, remaining - 1))
                    costs[action] = checked(costs[action] + discount * probability * value)
            live -= added
        return tuple(costs)

    costs = solve(belief, memory, payload, future_steps)
    stats["peak_live_moment_scalars"] = 7 * stats["peak_live_tag_rows"]
    return MomentPlan(min(range(3), key=costs.__getitem__), costs, tuple(sorted(stats.items())))
